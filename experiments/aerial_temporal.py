"""Ablação em F1 da confirmação temporal de propostas de bola aérea.

    python -m experiments.aerial_temporal videos/campo_lateral.MOV videos/campo_centro.MOV
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from experiments.aerial_ablation import RADIUS, Sample, load_sample, train
from experiments.replay_tracker import replay
from src.evaluation import evaluate_track
from src.gating import mahalanobis2
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackerParams

TOP_K = 5
WINDOW = 4
SUPPORT = 3
RECOVERY_MISSES = 2


@dataclass
class Observation:
    frame: int
    xy: np.ndarray
    rank_score: float


@dataclass
class Hypothesis:
    observations: tuple[Observation, ...]

    @property
    def last(self) -> Observation:
        return self.observations[-1]

    @property
    def velocity(self) -> np.ndarray:
        first = self.observations[0]
        return (self.last.xy - first.xy) / (self.last.frame - first.frame)

    def reliability(self) -> float:
        # A trajetória de velocidade constante é uma aproximação de poucos quadros.
        first = self.observations[0]
        errors = [np.linalg.norm(row.xy - first.xy - self.velocity * (row.frame - first.frame))
                  for row in self.observations]
        return float(np.mean([row.rank_score for row in self.observations]) - np.mean(errors) / 4)


class MotionConfirmation:
    def __init__(self, min_hits: int = SUPPORT, relative_tolerance: float = 0):
        self.min_hits = min_hits
        self.relative_tolerance = relative_tolerance
        self.paths: list[Hypothesis] = []

    def update(self, frame: int, xy: np.ndarray, scores: np.ndarray) -> list[Hypothesis]:
        """Liga até cinco propostas por quadro em hipóteses causais no referencial estabilizado."""
        usable = [p for p in self.paths if frame - p.last.frame <= 2]
        current, confirmed = [], []
        for rank, i in enumerate(np.argsort(-scores, kind='stable')[:TOP_K]):
            obs = Observation(frame, xy[i], 1 / (rank + 1))
            options = []
            for path in usable:
                dt = frame - path.last.frame
                displacement = obs.xy - path.last.xy
                speed = np.linalg.norm(displacement) / dt
                if not 2 <= speed <= 70:
                    continue
                if len(path.observations) > 1:
                    velocity = path.velocity
                    tolerance = max(8, self.relative_tolerance * np.linalg.norm(velocity))
                    if np.linalg.norm(displacement - velocity * dt) > tolerance * dt:
                        continue
                history = tuple(row for row in path.observations if frame - row.frame < WINDOW)
                options.append(Hypothesis((*history, obs)))
            options.sort(key=lambda p: (len(p.observations), p.reliability()), reverse=True)
            # Uma observação pode continuar duas hipóteses ou começar uma nova.
            current.extend((*options[:2], Hypothesis((obs,))))
            valid = [p for p in options[:2] if len(p.observations) >= self.min_hits
                     and np.linalg.norm(p.velocity) >= 3]
            if valid:
                confirmed.append(valid[0])
        # Preserva os finais do quadro anterior para sobreviver a uma falha de um quadro.
        self.paths = [p for p in usable if frame - p.last.frame == 1] + current
        return confirmed


def predicted_gate(tracker: BallTracker, *, limit: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Mesma predição do BallTracker, consultada antes de decidir se a trilha deve ser reiniciada."""
    kf = tracker.kf
    x = kf.x.copy()
    if tracker.dark:
        x[2:] *= tracker.p.dark_damping
    adaptive = tracker.p.maneuver_d2 > 0 and (tracker.boost > 0 or
                                             (tracker.p.maneuver_in_dark and tracker.dark > 0))
    noise = tracker.model.Sd * (tracker.p.maneuver_factor if adaptive else 1)
    P = kf.D @ kf.P @ kf.D.T + noise
    S = kf.M @ P @ kf.M.T + kf.Sm
    return kf.M @ kf.D @ x, tracker._gate_S(S) if limit else S


def choose_aerial(tracker: BallTracker, ground: np.ndarray, hypotheses: list[Hypothesis],
                  prior: str) -> tuple[Hypothesis | None, bool, str]:
    """Prioridade ao sensor original. Reinício fora da elipse só depois de perdas seguidas."""
    recovering = tracker.kf is None or tracker.dark >= RECOVERY_MISSES
    phase = 'recuperacao' if recovering else 'ativa'
    if not hypotheses:
        return None, False, phase
    cost = -np.array([p.reliability() for p in hypotheses])
    if tracker.kf is None:
        return (None if len(ground) else hypotheses[int(np.argmin(cost))]), False, phase
    predicted, S = predicted_gate(tracker)
    if len(ground) and (mahalanobis2(ground, predicted, S) <= tracker.threshold).any():
        return None, False, phase
    d2 = mahalanobis2([p.last.xy for p in hypotheses], predicted, S)
    inside = d2 <= tracker.threshold
    if not recovering:
        cost[~inside] = np.inf
    if prior == 'todos' or (prior == 'ativa' and not recovering):
        # Peso limitado para uma previsão defasada não vetar um segmento coerente na recuperação.
        cost += np.minimum(d2 / tracker.threshold, 2) / 2
    best = int(np.argmin(cost))
    if not np.isfinite(cost[best]):
        return None, False, phase
    return hypotheses[best], bool(not inside[best]), phase


def replay_temporal(sample: Sample, scores: list[np.ndarray], prior: str) -> tuple[pd.DataFrame, float]:
    tracker = BallTracker(TrackerParams(fps=sample.base['fps']))
    confirmer = MotionConfirmation()
    rows, cost = [], []
    for i, (H, ground, ground_scores, proposal, rank_scores) in enumerate(zip(
            sample.base['H'], sample.base['cands'], sample.base['scores'], sample.proposals, scores, strict=True)):
        start = perf_counter()
        ground_ref = Stabilizer.apply(H, ground) if len(ground) else ground
        xy = Stabilizer.apply(H, proposal.xy) if len(proposal.xy) else proposal.xy
        hypotheses = confirmer.update(i, xy, rank_scores)
        choice, restart, phase = choose_aerial(tracker, ground_ref, hypotheses, prior)
        if choice is None:
            step = tracker.step(ground_ref, ground_scores)
        else:
            if restart:
                tracker._drop()
            step = tracker.step(choice.last.xy.reshape(1, 2))
            if step.new_track:
                tracker.kf.x[2:] = choice.velocity * sample.base['fps']
        cost.append((perf_counter() - start) * 1000)
        inverse = np.linalg.inv(H)
        z = Stabilizer.apply(inverse, step.z.reshape(1, 2))[0] if step.z is not None else (np.nan, np.nan)
        est = Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0] if step.x is not None else (np.nan, np.nan)
        rows.append((i, step.state.value, *z, *est, choice is not None and step.z is not None,
                     phase, restart, len(hypotheses)))
    columns = ['frame', 'state', 'z_x', 'z_y', 'est_x', 'est_y', 'air_measurement', 'phase', 'restart', 'confirmed']
    return pd.DataFrame(rows, columns=columns), float(np.percentile(cost, 99))


def summarize(sample: Sample, log: pd.DataFrame, out: Path, variant: str) -> dict:
    log.to_csv(out / f'{sample.stem}_{variant}.csv', index=False)
    ann = sample.ann.query('frame >= @sample.split')
    merged = ann.merge(log, on='frame')
    good = np.hypot(merged.z_x - merged.gx, merged.z_y - merged.gy) <= RADIUS
    estimate = np.hypot(merged.est_x - merged.gx, merged.est_y - merged.gy) <= RADIUS
    aerial = merged.air_measurement
    result = dict(video=sample.stem, variant=variant, above_frames=int(ann.above.sum()),
                  above_meas=int((good & merged.above).sum()), above_est=int((estimate & merged.above).sum()),
                  global_pct=evaluate_track(log, ann)['estimate_on_ball_pct'],
                  outside_pct=evaluate_track(log, ann[(ann.visible == 1) & ~ann.above])['estimate_on_ball_pct'],
                  invisible_accepted=int(((merged.visible == 0) & merged.z_x.notna()).sum()))
    for phase in ('ativa', 'recuperacao'):
        selected = aerial & (merged.phase == phase)
        result[f'{phase}_correct'] = int((selected & good).sum())
        result[f'{phase}_false'] = int((selected & ~good).sum())
        result[f'{phase}_above'] = int((selected & good & merged.above).sum())
    return result


def summarize_dense(stem: str, scale: float, log: pd.DataFrame, dense: pd.DataFrame, variant: str) -> dict:
    reference = dense.loc[dense.video == stem, ['frame', 'x', 'y']]
    joined = reference.merge(log, on='frame', how='left', validate='one_to_one')
    gx, gy = joined.x * scale, joined.y * scale
    measured = np.hypot(joined.z_x - gx, joined.z_y - gy) <= RADIUS
    estimated = np.hypot(joined.est_x - gx, joined.est_y - gy) <= RADIUS
    first = joined.loc[measured, 'frame']
    return dict(video=stem, variant=variant, marked=len(joined), measurements=int(measured.sum()),
                estimates=int(estimated.sum()), first_measurement=int(first.iloc[0]) if len(first) else None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/aerial_temporal'))
    parser.add_argument('--dense', type=Path, help='CSV suplementar com vídeo, quadro, x e y do original')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    samples = [load_sample(video, args.out) for video in args.videos]
    models = [train(samples, color)[0] for color in (False, True)]
    dense = pd.read_csv(args.dense) if args.dense else None
    rows, dense_rows = [], []
    for sample in samples:
        base = replay(sample.base, TrackerParams(fps=sample.base['fps']), None, False)
        rows.append(summarize(sample, base.assign(air_measurement=False, phase=''), args.out, 'base'))
        scale = sample.base['size'][0] / sample.base['orig_width']
        if dense is not None:
            dense_rows.append(summarize_dense(sample.stem, scale, base, dense, 'base'))
        motion, color = [[model.score(p) for p in sample.proposals] for model in models]
        for variant, scores, prior in (('temporal', motion, 'nenhum'), ('temporal_hsv', color, 'nenhum'),
                                       ('hsv_prior_ativo', color, 'ativa'), ('hsv_prior_todos', color, 'todos')):
            log, ms = replay_temporal(sample, scores, prior)
            row = summarize(sample, log, args.out, variant)
            row['p99_trilha_ms'] = round(ms, 2)
            rows.append(row)
            if dense is not None:
                dense_rows.append(summarize_dense(sample.stem, scale, log, dense, variant))
            print(row, flush=True)
    summary = pd.DataFrame(rows)
    summary.to_csv(args.out / 'resumo.csv', index=False)
    print(summary.to_string(index=False))
    if dense_rows:
        by_frame = pd.DataFrame(dense_rows)
        by_frame.to_csv(args.out / 'resumo_denso.csv', index=False)
        print(by_frame.to_string(index=False))


if __name__ == '__main__':
    main()
