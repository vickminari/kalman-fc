"""Retomada em F1 a partir de uma sequência de candidatas fora da elipse antiga.

    python -m experiments.kick_reacquisition videos/campo_lateral.MOV videos/campo_centro.MOV

Usa as mesmas propostas do detector e score da referência. Nenhuma interpolação
ou anotação entra na decisão. O Kalman original continua prevendo enquanto uma
tentativa em paralelo reúne evidência do novo deslocamento.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.aerial_temporal import MotionConfirmation, predicted_gate
from experiments.replay_tracker import collect, replay
from experiments.track_diagnostics import split_frame
from src.evaluation import evaluate_track, load_annotations
from src.gating import mahalanobis2
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackerParams, TrackState, TrackStep

# Janelas de inspeção a partir dos chutes indicados no vídeo lateral.
LATERAL_KICKS = ((1100, 1114), (1992, 2015), (2740, 2750), (3880, 3892))


class KickTracker:
    def __init__(self, params: TrackerParams, support: int, min_speed: float = 0,
                 relative_tolerance: float = 0):
        self.tracker = BallTracker(params)
        self.confirmation = MotionConfirmation(min_hits=support, relative_tolerance=relative_tolerance)
        self.min_speed = min_speed
        self.last_confirmed: tuple[int, np.ndarray] | None = None

    def step(self, frame: int, candidates: np.ndarray, scores: np.ndarray) -> tuple[TrackStep, bool]:
        tracker = self.tracker
        anchor = self.last_confirmed
        proposals = candidates[:0]
        ranks = scores[:0]
        # Se há medição elegível, a correção normal tem prioridade; sem trilha vale a busca original.
        if tracker.kf is not None and anchor is not None and frame - anchor[0] <= tracker.p.max_dark and len(candidates):
            predicted, S = predicted_gate(tracker)
            if (mahalanobis2(candidates, predicted, S) > tracker.threshold).all():
                proposals, ranks = candidates, scores
        hypotheses = self.confirmation.update(frame, proposals, ranks)
        if hypotheses and anchor is not None:
            t0, origin = anchor
            candidates_to_start = []
            for path in hypotheses:
                first = path.observations[0]
                limit = 10 + 70 * (first.frame - t0)
                if (first.frame > t0 and np.linalg.norm(first.xy - origin) <= limit
                        and np.linalg.norm(path.velocity) >= self.min_speed):
                    candidates_to_start.append(path)
            if candidates_to_start:
                path = max(candidates_to_start, key=lambda h: h.reliability())
                tracker._drop()
                step = tracker.step(path.last.xy.reshape(1, 2))
                tracker.kf.x[2:] = path.velocity * tracker.p.fps
                tracker.hits = len(path.observations)
                if tracker.hits >= tracker.p.confirm_hits:
                    tracker.state = step.state = TrackState.TRACKING
                step.x = tracker.kf.x.copy()
                self.confirmation.paths.clear()
                # A hipótese recém-iniciada não serve de âncora para outro reinício.
                self.last_confirmed = None
                return step, True
        step = tracker.step(candidates, scores)
        if step.z is not None:
            self.confirmation.paths.clear()
            if step.state == TrackState.TRACKING:
                self.last_confirmed = frame, step.z.copy()
        return step, False


def run(data: dict, support: int, min_speed: float = 0, relative_tolerance: float = 0) -> pd.DataFrame:
    kick = KickTracker(TrackerParams(fps=data['fps']), support, min_speed, relative_tolerance)
    rows = []
    for frame, H, xy, scores in zip(data['frame'], data['H'], data['cands'], data['scores'], strict=True):
        ref = Stabilizer.apply(H, xy) if len(xy) else xy
        step, restart = kick.step(frame, ref, scores)
        inverse = np.linalg.inv(H)
        z = Stabilizer.apply(inverse, step.z.reshape(1, 2))[0] if step.z is not None else (np.nan, np.nan)
        est = Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0] if step.x is not None else (np.nan, np.nan)
        speed = np.linalg.norm(step.x[2:]) / data['fps'] if restart else np.nan
        rows.append((frame, step.state.value, *z, *est, restart, speed))
    return pd.DataFrame(rows, columns=['frame', 'state', 'z_x', 'z_y', 'est_x', 'est_y',
                                       'kick_restart', 'kick_speed_px_frame'])


def summarize(name: str, variant: str, log: pd.DataFrame, ann: pd.DataFrame) -> dict:
    m = ann.merge(log, on='frame')
    correct = np.hypot(m.z_x - m.gx, m.z_y - m.gy) <= 10
    measured = m.z_x.notna()
    visible = m.visible == 1
    result = evaluate_track(log, ann)
    return dict(video=name, variant=variant, visible=int(visible.sum()),
                estimate_correct=int((visible & (np.hypot(m.est_x - m.gx, m.est_y - m.gy) <= 10)).sum()),
                measurement_correct=int((visible & correct).sum()),
                measurement_wrong=int((visible & measured & ~correct).sum()),
                invisible_accepted=result['accepted_while_invisible'],
                restarts=int(log.kick_restart.sum()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/kick_reacquisition'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summary, events = [], []
    for video in args.videos:
        name = video.stem
        cache = Path('outputs/experiments') / name / 'replay_cache.pkl'
        data = collect(str(video), f'data/models/ball_scorer_{name}.json', cache=cache)
        ann = load_annotations(Path(f'data/annotations/{name}.csv'), data['size'][0] / data['orig_width'])
        split = split_frame(ann)
        base = replay(data, TrackerParams(fps=data['fps']), None, False).assign(kick_restart=False)
        variants = (('base', base), ('tres', run(data, 3)), ('duas', run(data, 2)),
                    ('duas_rapidas', run(data, 2, min_speed=15)),
                    ('tres_rapidas', run(data, 3, min_speed=18, relative_tolerance=0.25)))
        for label, log in variants:
            log.to_csv(args.out / f'{name}_{label}.csv', index=False)
            summary.append(summarize(name, label, log[log.frame >= split], ann[ann.frame >= split]))
            if name != 'campo_lateral':
                continue
            for first, last in LATERAL_KICKS:
                segment = log[log.frame.between(first, last)]
                marked = ann[ann.frame.between(first, last)]
                row = summarize(name, label, segment, marked)
                restarted = segment[segment.kick_restart].frame
                row.update(first=first, last=last, restart_frame=restarted.min())
                events.append(row)
    for filename, rows in (('resumo', summary), ('chutes', events)):
        result = pd.DataFrame(rows)
        result.to_csv(args.out / f'{filename}.csv', index=False)
        print(result.to_string(index=False))


if __name__ == '__main__':
    main()
