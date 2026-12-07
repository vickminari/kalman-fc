"""Ablação da recuperação por aparência e distância à trajetória em F1."""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from experiments.aerial_ablation import color_histogram
from experiments.aerial_temporal import predicted_gate
from experiments.kick_blur import score_candidates
from experiments.kick_motion import SharedDetector, VideoCase, fit_ranking, load_case, training_proposals
from experiments.kick_motion_latency import StreamingTrack
from experiments.large_ball_reserve import evaluate, frozen_training_cases, record
from src.detector import BallDetector
from src.gating import chi2_threshold, mahalanobis2
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackState, TrackStep, TrackerParams
from src.video import frames, open_video

NORMAL_RADII = (4, 8, 12)
LARGE_RADII = (16, 24, 32)


def patch_histograms(hsv: np.ndarray, xy: np.ndarray, radii: tuple[int, ...]) -> np.ndarray:
    patches = []
    h, w = hsv.shape[:2]
    x, y = map(int, np.rint(xy))
    for r in radii:
        left, right = max(0, x-r), min(w, x+r+1)
        top, bottom = max(0, y-r), min(h, y+r+1)
        yy, xx = np.ogrid[top:bottom, left:right]
        pixels = hsv[top:bottom, left:right][(xx-x)**2 + (yy-y)**2 <= r*r]
        if len(pixels):
            patches.append(color_histogram(pixels))
    return np.array(patches).reshape(-1, 5)


class ColorTemplates:
    """Banco de histogramas em recortes da bola e limiar calibrado no treino."""

    def __init__(self, examples: np.ndarray, validation: np.ndarray):
        self.templates = np.sqrt(examples)
        self.minimum = float(np.quantile(self.similarity(validation), .10))

    def similarity(self, histograms: np.ndarray) -> np.ndarray:
        # Coeficiente de Bhattacharyya. Branco entra em um grupo sem matiz.
        return (np.sqrt(histograms) @ self.templates.T).max(axis=1)

    def matches(self, hsv: np.ndarray, xy: np.ndarray, radii: tuple[int, ...]) -> bool:
        histograms = patch_histograms(hsv, xy, radii)
        return bool((self.similarity(histograms) >= self.minimum).any())


def train_color(cases: list[VideoCase]) -> ColorTemplates:
    blocks = [[], []]
    detector = BallDetector()
    for case in cases:
        train = case.annotations.query("frame < @case.split and visible == 1")
        wanted = {}
        for row in train.itertuples():
            xy = case.replay["cands"][row.frame]
            if len(xy) and (np.linalg.norm(xy - [row.gx, row.gy], axis=1) <= 6).any():
                wanted[row.frame] = np.array([row.gx, row.gy])
        samples = np.array_split(list(wanted), 16)
        picks = {int(block[len(block)//2]): k % 4 == 0 for k, block in enumerate(samples) if len(block)}
        if not picks:
            continue
        cap = open_video(str(case.path))
        try:
            for i, image in frames(cap, case.replay["width"], stop=max(picks)+1):
                if i not in picks:
                    continue
                candidates = detector.detect(image).candidates
                point = wanted[i]
                closest = min(candidates, key=lambda c: np.hypot(c.x-point[0], c.y-point[1]))
                r = max(3, round(closest.diameter * .55))
                hist = patch_histograms(cv2.cvtColor(image, cv2.COLOR_BGR2HSV), point, (r,))
                if len(hist):
                    blocks[int(picks[i])].append(hist[0])
        finally:
            cap.release()
    return ColorTemplates(np.array(blocks[0]), np.array(blocks[1]))


class HierarchicalRecovery:
    """Só usa o gate de reserva quando a referência fica sem medição."""

    def __init__(self, params: TrackerParams, hsv: bool, weak: bool = False, area: bool = True, *,
                 correct_existing: bool = False):
        self.params = params
        self.hsv = hsv
        self.weak = weak
        self.area = area
        self.correct_existing = correct_existing
        self.threshold = chi2_threshold(params.gate_prob)
        self.previous: tuple[int, np.ndarray] | None = None
        self.aux: BallTracker | None = None

    def reset(self) -> None:
        self.previous = self.aux = None

    def choose(self, candidates, prediction, factor: float, matches, radii):
        xy, scores = candidates
        d2 = mahalanobis2(xy, *prediction)
        eligible = np.flatnonzero(d2 <= self.threshold * factor)
        if self.previous is not None:
            # Mesmo limite de deslocamento do experimento de retomada.
            eligible = eligible[np.linalg.norm(xy[eligible] - self.previous[1], axis=1) <= 70]
        cost = d2[eligible] / factor - self.params.score_weight * np.log(scores[eligible])
        for i in eligible[np.argsort(cost)]:
            if not self.hsv or matches(xy[i], radii):
                return xy[i:i+1], scores[i:i+1], d2[i]
        return None

    def step(self, frame: int, reference: TrackStep, inputs, large, matches, *,
             reference_tracker: BallTracker | None = None) -> tuple[TrackStep, str]:
        if reference.z is not None:
            self.reset()
            return reference, "normal"
        if self.aux is not None:
            prediction = predicted_gate(self.aux)
        elif reference.S is not None:
            prediction = reference.z_pred, reference.S
        else:
            self.reset()
            return reference, "sem_elipse"

        # Distância calculada uma vez por lista. A elipse mantém o centro e duplica os semieixos.
        picked = self.choose(inputs[0], prediction, 4, matches, NORMAL_RADII)
        source = "elipse_ampla"
        if picked is None and self.area:
            picked = self.choose(large(), prediction, 4, matches, LARGE_RADII)
            source = "area_maior"
        if picked is None and self.weak:
            # Plausibilidade geométrica alta permite conferir o candidato que quase passou no score.
            picked = self.choose(inputs[1], prediction, .25, matches, NORMAL_RADII)
            source = "forma_perto"
        if picked is None:
            self.reset()
            return reference, "sem_proposta"

        points, scores, d2 = picked
        previous = self.previous
        self.previous = frame, points[0].copy()
        if self.correct_existing:
            if self.aux is None or previous is None or previous[0] != frame - 1:
                if reference_tracker is None or reference_tracker.kf is None:
                    self.reset()
                    return reference, "sem_estado_para_corrigir"
                # A referência já avançou neste quadro sem usar a candidata.
                self.aux = deepcopy(reference_tracker)
                return reference, "aguardando_" + source
            step = self.aux.step(points, scores, gate_scale=2)
            return step, source
        if previous is None or previous[0] != frame - 1:
            return reference, "aguardando_" + source
        if self.aux is not None and d2 <= self.threshold:
            return self.aux.step(points, scores), source
        self.aux = BallTracker(self.params)
        self.aux.frame = frame - 1
        step = self.aux.step(points, scores)
        self.aux.kf.x[2:] = (points[0] - previous[1]) * self.params.fps
        self.aux.hits = 2
        self.aux.state = step.state = TrackState.TENTATIVE
        step.x = self.aux.kf.x.copy()
        return step, source


def run(case, motion_model, colors, out: Path) -> list[dict]:
    path, data = case.path, case.replay
    scorer = BallScorer.load(f"data/models/ball_scorer_{path.stem}.json")
    detector = SharedDetector(scorer, reserve_area_max=3600)
    baseline = StreamingTrack(data["fps"], motion_model, "sob_demanda")
    params = baseline.main.pipeline.kick.tracker.p
    modes = {"so_janela": HierarchicalRecovery(params, hsv=False, area=False),
             "score_janela": HierarchicalRecovery(params, hsv=False),
             "hsv_janela": HierarchicalRecovery(params, hsv=True),
             "hsv_duas_vias": HierarchicalRecovery(params, hsv=True, weak=True),
             "score_janela_correcao": HierarchicalRecovery(params, hsv=False, correct_existing=True)}
    rows = {name: [] for name in ("referencia", *modes)}
    timings = []
    cap = open_video(str(path))
    try:
        for frame, image in frames(cap, data["width"], stop=len(data["frame"])):
            H = data["H"][frame]
            inverse = np.linalg.inv(H)
            inputs = detector.inputs(image, H)
            reference, blob = baseline.step(frame, H, image, inputs)
            additional = hsv = None
            evidence = {}
            started = perf_counter()

            def large():
                nonlocal additional
                if additional is None:
                    xy, scores = score_candidates(detector.reserve_candidates, detector.motion, scorer, image)
                    keep = scores >= scorer.threshold
                    points = xy[keep]
                    additional = (Stabilizer.apply(H, points) if len(points) else points,
                                  BallScorer.prob(scores[keep]))
                return additional

            def matches(point, radii):
                nonlocal hsv
                key = tuple(point), radii
                if key not in evidence:
                    if hsv is None:
                        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
                    xy = Stabilizer.apply(inverse, point.reshape(1, 2))[0]
                    evidence[key] = colors.matches(hsv, xy, radii)
                return evidence[key]

            rows["referencia"].append(record(frame, inverse, reference, blob, False, "referencia"))
            for name, mode in modes.items():
                step, reason = mode.step(frame, reference, inputs, large, matches,
                                         reference_tracker=baseline.main.pipeline.kick.tracker)
                rows[name].append(record(frame, inverse, step, blob, step is not reference, reason))
            if additional is not None or evidence:
                timings.append((frame, len(evidence), additional is not None, (perf_counter()-started)*1000))
            if frame % 1200 == 0:
                print(path.stem, frame, flush=True)
    finally:
        cap.release()
    cols = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement", "large_measurement", "reason"]
    logs = {name: pd.DataFrame(values, columns=cols) for name, values in rows.items()}
    frozen = pd.read_csv(Path("outputs/experiments/kick_motion_latency") / f"{path.stem}_sob_demanda.csv")
    cols = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement"]
    pd.testing.assert_frame_equal(logs["referencia"][cols], frozen[cols], rtol=0, atol=1e-6)
    for name, log in logs.items():
        log.rename(columns={"large_measurement": "medicao_auxiliar"}).to_csv(out / f"{path.stem}_{name}.csv", index=False)
    pd.DataFrame(timings, columns=["frame", "histogramas", "busca_area", "ms"]).to_csv(
        out / f"{path.stem}_custo.csv", index=False)
    summary = evaluate(case, logs, case.split)
    for row in summary:
        row["medicoes_auxiliares"] = row.pop("grandes")
        row["auxiliares_corretas"] = row.pop("grandes_corretas")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("outputs/experiments/recuperacao_hierarquica"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cv2.ocl.setUseOpenCL(False)
    cases = [load_case(video) for video in args.videos]
    frozen = frozen_training_cases(cases, "d6fb94d")
    proposals, labels = training_proposals(frozen)
    motion = fit_ranking(proposals, labels, color=False)
    colors = train_color(frozen)
    print("Moldes HSV", len(colors.templates), "limiar", round(colors.minimum, 4), flush=True)
    rows = []
    for case, old in zip(cases, frozen, strict=True):
        case.split = old.split
        rows.extend(run(case, motion, colors, args.out))
        report = pd.DataFrame(rows)
        report.to_csv(args.out / "resumo.csv", index=False)
    print(report.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
