"""Mede a abertura da elipse no quadro atual, com uma única medição."""
from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd

from experiments.aerial_temporal import predicted_gate
from experiments.kick_motion import SharedDetector, fit_ranking, load_case, training_proposals
from experiments.kick_motion_latency import StreamingTrack
from experiments.large_ball_reserve import evaluate, frozen_training_cases, record
from src.gating import mahalanobis2
from src.scoring import BallScorer
from src.tracker import BallTracker
from src.video import frames, open_video

EXPANSION = 2


class OnDemandGate(BallTracker):
    """Abre a elipse somente se uma candidata existente precisar da abertura."""

    def __init__(self, params, *, follow_covariance: bool = True):
        super().__init__(params)
        self.opened = False
        self.follow_covariance = follow_covariance

    def step(self, candidates, scores=None, Sm=None, *, gate_scale=1.0):
        self.opened = False
        if len(candidates) and self.kf is not None and self.hits >= self.p.confirm_hits:
            # O experimento é em F1 e usa o ruído padrão; com Sm explícito, a
            # elipse consultada aqui poderia divergir da associação em step.
            if Sm is None and gate_scale == 1:
                center, innovation = predicted_gate(self, limit=False)
                normal = self._gate_S(innovation)
                scale = (min(EXPANSION, np.sqrt(innovation[0, 0] / normal[0, 0]))
                         if self.follow_covariance else EXPANSION)
                d2 = mahalanobis2(candidates, center, normal)
                closest = d2.min()
                self.opened = self.threshold < closest <= self.threshold * scale**2
                if self.opened:
                    gate_scale = scale
        return super().step(candidates, scores, Sm, gate_scale=gate_scale)


def run(case, model, out: Path) -> dict[str, pd.DataFrame]:
    path, data = case.path, case.replay
    detector = SharedDetector(BallScorer.load(f"data/models/ball_scorer_{path.stem}.json"))
    baseline = StreamingTrack(data["fps"], model, "sob_demanda")
    trackers = {"referencia": baseline}
    for name, follow_covariance in [("abertura_no_quadro", False), ("teto_sob_demanda", True)]:
        adapted = StreamingTrack(data["fps"], model, "sob_demanda")
        kick = adapted.main.pipeline.kick
        kick.tracker = OnDemandGate(kick.tracker.p, follow_covariance=follow_covariance)
        trackers[name] = adapted
    names = tuple(trackers)
    rows = {name: [] for name in trackers}
    timings = []
    cap = open_video(str(path))
    try:
        for frame, image in frames(cap, data["width"], stop=len(data["frame"])):
            H = data["H"][frame]
            inverse = np.linalg.inv(H)
            inputs = detector.inputs(image, H)
            current = {}
            offset = frame % len(names)
            order = names[offset:] + names[:offset]
            for name in order:
                tracking = trackers[name]
                started = perf_counter()
                step, blob = tracking.step(frame, H, image, inputs)
                current[name] = (perf_counter() - started) * 1000
                expanded = name != "referencia" and tracking.main.pipeline.kick.tracker.opened
                reason = "abertura_no_quadro" if expanded else "normal"
                rows[name].append(record(frame, inverse, step, blob, False, reason))
            timings.append((frame, *[current[name] for name in trackers]))
            if frame % 1200 == 0:
                print(path.stem, frame, flush=True)
    finally:
        cap.release()
    assert len(timings) == len(data["frame"]), f"{path}: vídeo incompleto"
    columns = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement", "large_measurement", "reason"]
    logs = {name: pd.DataFrame(values, columns=columns) for name, values in rows.items()}
    frozen = pd.read_csv(Path("outputs/experiments/kick_motion_latency") / f"{path.stem}_sob_demanda.csv")
    cols = ["frame", "z_x", "z_y", "est_x", "est_y", "blob_measurement"]
    pd.testing.assert_frame_equal(logs["referencia"][cols], frozen[cols], rtol=0, atol=1e-6)
    for name, log in logs.items():
        log.drop(columns="large_measurement").to_csv(out / f"{path.stem}_{name}.csv", index=False)
    pd.DataFrame(timings, columns=["frame", *trackers]).to_csv(out / f"{path.stem}_tempo.csv", index=False)
    return logs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("videos", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=Path("outputs/experiments/elipse_no_quadro"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cv2.ocl.setUseOpenCL(False)
    cases = [load_case(path) for path in args.videos]
    training = frozen_training_cases(cases, "d6fb94d")
    proposals, labels = training_proposals(training)
    model = fit_ranking(proposals, labels, color=False)
    rows = []
    for case, old in zip(cases, training, strict=True):
        rows.extend(evaluate(case, run(case, model, args.out), old.split))
        result = pd.DataFrame(rows).drop(columns=["grandes", "grandes_corretas"])
        result.to_csv(args.out / "resumo.csv", index=False)
    print(result.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
