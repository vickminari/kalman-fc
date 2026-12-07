"""Compara a reserva para bolas grandes contra o F1 com blobs sob demanda."""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from subprocess import check_output
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from experiments.aerial_temporal import predicted_gate
from experiments.kick_motion import SharedDetector, VideoCase, fit_ranking, load_case, training_proposals
from experiments.kick_motion_latency import StreamingTrack
from src.detector import BallDetector, DetectorParams
from src.evaluation import load_annotations
from src.gating import mahalanobis2
from src.lss import to_lab
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackStep
from src.video import frames, open_video


class LargeBallReserve:
    """Corrige uma cópia da trilha com componentes grandes já aprovados no score."""

    def __init__(self, consecutive: int):
        self.consecutive = consecutive
        self.previous: np.ndarray | None = None
        self.shadow: BallTracker | None = None
        self.hits = 0

    def reset(self) -> None:
        self.previous = self.shadow = None
        self.hits = 0

    def prepare(self, reference: BallTracker, normal, proposals) -> tuple[TrackStep | None, str]:
        # As medições normais têm prioridade mesmo quando há uma trilha auxiliar.
        if reference.kf is not None and len(normal):
            if (mahalanobis2(normal, *predicted_gate(reference)) <= reference.threshold).any():
                self.reset()
                return None, "normal"
        guide = self.shadow if self.shadow is not None else reference
        if guide.kf is None or guide.hits < guide.p.confirm_hits:
            self.reset()
            return None, "sem_trilha_confirmada"

        points, scores = proposals()
        d2 = mahalanobis2(points, *predicted_gate(guide))
        inside = np.flatnonzero(d2 <= guide.threshold)
        if not len(inside):
            self.reset()
            return None, "fora_do_gate" if len(points) else "sem_candidata"
        # O mesmo limite de deslocamento usado para ligar propostas de chute.
        if self.previous is not None:
            inside = inside[np.linalg.norm(points[inside] - self.previous, axis=1) <= 70]
            if not len(inside):
                self.reset()
                return None, "incoerente"
        cost = d2[inside] - guide.p.score_weight * np.log(scores[inside])
        chosen = inside[np.argmin(cost)]
        self.previous = points[chosen].copy()
        self.hits += 1
        if self.hits < self.consecutive:
            return None, "aguardando"
        if self.shadow is None:
            self.shadow = deepcopy(guide)
        result = self.shadow.step(points[chosen:chosen + 1], scores[chosen:chosen + 1])
        return result, "reserva"

    def publish(self, baseline: TrackStep, alternative: TrackStep | None) -> TrackStep:
        if baseline.z is not None:
            self.reset()
            return baseline
        return alternative if alternative is not None else baseline


class LargeComponents:
    def __init__(self, detector: SharedDetector):
        params = detector.standard.p
        self.detector = BallDetector(replace(params, area_max=3600))
        self.minimum_area = params.area_max
        self.scorer = detector.scorer
        self.motion = detector.motion

    def find(self, image: np.ndarray, H: np.ndarray):
        candidates = [p for p in self.detector.detect(image).candidates if p.area > self.minimum_area]
        if not candidates:
            return np.empty((0, 2)), np.empty(0)
        xy = np.array([(p.x, p.y) for p in candidates])
        motion = self.motion.scores(xy[:, 0], xy[:, 1], np.array([p.diameter for p in candidates]))
        lab = to_lab(image) if "lss_sim" in self.scorer.features else None
        logits = self.scorer.z(self.scorer.feature_matrix(candidates, motion, lab, image.shape[1]))
        keep = logits >= self.scorer.threshold
        points = xy[keep]
        return (Stabilizer.apply(H, points) if len(points) else points), BallScorer.prob(logits[keep])


def record(frame: int, inverse: np.ndarray, step: TrackStep, blob: bool, reserve: bool, reason: str):
    z = (np.nan, np.nan) if step.z is None else Stabilizer.apply(inverse, step.z.reshape(1, 2))[0]
    x = (np.nan, np.nan) if step.x is None else Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0]
    return frame, *z, *x, blob, reserve, reason


def run(case, model, out: Path) -> dict[str, pd.DataFrame]:
    path, data = case.path, case.replay
    scorer = BallScorer.load(f"data/models/ball_scorer_{path.stem}.json")
    detector = SharedDetector(scorer)
    large = LargeComponents(detector)
    baseline = StreamingTrack(data["fps"], model, "sob_demanda")
    trials = {"uma_medicao": LargeBallReserve(1), "duas_consecutivas": LargeBallReserve(2)}
    rows = {name: [] for name in ("referencia", *trials)}
    times = []
    cap = open_video(str(path))
    try:
        for frame, image in frames(cap, data["width"], stop=len(data["frame"])):
            H = data["H"][frame]
            inputs = detector.inputs(image, H)
            pending = None

            def proposals():
                nonlocal pending
                if pending is None:
                    started = perf_counter()
                    pending = large.find(image, H)
                    times.append((frame, len(pending[0]), (perf_counter() - started) * 1000))
                return pending

            reference = baseline.main.pipeline.kick.tracker
            prepared = {name: trial.prepare(reference, inputs[0][0], proposals)
                        for name, trial in trials.items()}
            choice, blob = baseline.step(frame, H, image, inputs)
            inverse = np.linalg.inv(H)
            rows["referencia"].append(record(frame, inverse, choice, blob, False, "referencia"))
            for name, trial in trials.items():
                alternative, reason = prepared[name]
                result = trial.publish(choice, alternative)
                used = alternative is not None and result is alternative
                if choice.z is not None:
                    reason = "medicao_preferencial"
                rows[name].append(record(frame, inverse, result, blob and not used, used, reason))
            if frame % 1200 == 0:
                print(path.stem, frame, flush=True)
    finally:
        cap.release()
    if len(rows["referencia"]) != len(data["frame"]):
        raise RuntimeError(f"{path}: processamento incompleto")
    columns = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement", "large_measurement", "reason"]
    logs = {name: pd.DataFrame(recorded, columns=columns) for name, recorded in rows.items()}
    frozen = pd.read_csv(Path("outputs/experiments/kick_motion_latency") / f"{path.stem}_sob_demanda.csv")
    common = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement"]
    pd.testing.assert_frame_equal(logs["referencia"][common], frozen[common], rtol=0, atol=1e-6)
    for name, log in logs.items():
        log.to_csv(out / f"{path.stem}_{name}.csv", index=False)
    timing = pd.DataFrame(times, columns=["frame", "candidatas_grandes_acima_limiar", "ms"])
    timing.to_csv(out / f"{path.stem}_buscas.csv", index=False)
    print(path.stem, "buscas", len(timing), "P95 isolado (ms)", round(timing.ms.quantile(.95), 3), flush=True)
    return logs


def evaluate(case, logs: dict[str, pd.DataFrame], split: int) -> list[dict]:
    ann = case.annotations
    rows = []
    for sample, labels in [("todo", ann), ("teste", ann[ann.frame >= split])]:
        if case.path.stem == "campo_lateral" and sample == "todo":
            # A faixa do piloto começa no quadro em que se iniciou a revisão manual.
            sections = [("fim_lateral", ann[ann.frame >= 3599]), (sample, labels)]
        else:
            sections = [(sample, labels)]
        for window, section in sections:
            for name, log in logs.items():
                m = section.merge(log, on="frame", validate="one_to_one")
                vis, inv = m[m.visible.eq(1)], m[m.visible.eq(0)]
                measurement = np.hypot(vis.z_x - vis.gx, vis.z_y - vis.gy) <= 10
                estimate = np.hypot(vis.est_x - vis.gx, vis.est_y - vis.gy) <= 10
                if name == "referencia":
                    correct_reference = estimate
                rows.append(dict(video=case.path.stem, recorte=window, variante=name,
                                 visiveis=len(vis), invisiveis=len(inv), medida=int(measurement.sum()),
                                 estimativa=int(estimate.sum()), ganhos=int((estimate & ~correct_reference).sum()),
                                 perdas=int((~estimate & correct_reference).sum()),
                                 medidas_erradas=int((vis.z_x.notna() & ~measurement).sum()),
                                 medidas_invisiveis=int(inv.z_x.notna().sum()), grandes=int(m.large_measurement.sum()),
                                 grandes_corretas=int((vis.large_measurement & measurement).sum())))
    return rows


def frozen_training_cases(cases: list[VideoCase], revision: str) -> list[VideoCase]:
    frozen = []
    for case in cases:
        stem = case.path.stem
        csv = check_output(["git", "show", f"{revision}:data/annotations/{stem}.csv"])
        old = pd.read_csv(BytesIO(csv))
        scale = case.replay["width"] / case.replay["orig_width"]
        split = int(np.median(old.frame))
        frozen.append(replace(case, annotations=old.assign(gx=old.x * scale, gy=old.y * scale), split=split))
    return frozen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument("--training-ref", default="d6fb94d",
                        help="revisão dos rótulos usada para recriar a referência congelada")
    parser.add_argument("--out", type=Path, default=Path("outputs/experiments/bola_grande"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cv2.ocl.setUseOpenCL(False)
    cases = [load_case(path) for path in args.videos]
    frozen_training = frozen_training_cases(cases, args.training_ref)
    proposals, labels = training_proposals(frozen_training)
    model = fit_ranking(proposals, labels, color=False)
    rows = []
    for case, old in zip(cases, frozen_training, strict=True):
        rows.extend(evaluate(case, run(case, model, args.out), old.split))
        summary = pd.DataFrame(rows)
        summary.to_csv(args.out / "resumo.csv", index=False)
    print(summary.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
