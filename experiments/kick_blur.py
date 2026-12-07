"""Ablação do score após retomadas rápidas em F1.

    python -m experiments.kick_blur videos/campo_lateral.MOV videos/campo_centro.MOV
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.aerial_temporal import predicted_gate
from experiments.kick_reacquisition import KickTracker, summarize
from experiments.replay_tracker import collect, replay
from experiments.track_diagnostics import split_frame
from src.detector import BallDetector, Candidate, DetectorParams
from src.evaluation import load_annotations
from src.gating import mahalanobis2
from src.lss import to_lab
from src.motion_cue import MotionCue
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import TrackerParams
from src.video import frames, open_video

WINDOW = 6
MARGIN = 0.35  # na escala linear do score, antes da sigmoide
SHOTS = {'campo_lateral': (1100, 1992, 2740, 3880), 'campo_centro': (3137, 3634)}


def score_frame(detector: BallDetector, motion: MotionCue, scorer: BallScorer, image: np.ndarray):
    return score_candidates(detector.detect(image).candidates, motion, scorer, image)


def score_candidates(candidates: list[Candidate], motion: MotionCue, scorer: BallScorer, image: np.ndarray):
    xy = np.array([[p.x, p.y] for p in candidates]).reshape(-1, 2)
    if not candidates:
        return xy, np.empty(0)
    movement = motion.scores(xy[:, 0], xy[:, 1], np.array([p.diameter for p in candidates]))
    lab = to_lab(image) if 'lss_sim' in scorer.features else None
    return xy, scorer.z(scorer.feature_matrix(candidates, movement, lab, image.shape[1]))


def collect_reserve(video: Path, data: dict, scorer: BallScorer, relaxed: bool = False) -> list[tuple[np.ndarray, np.ndarray]]:
    """Guarda propostas HSV e logits antes do corte, usando a estabilização do replay."""
    cap = open_video(str(video))
    params = DetectorParams(aspect_max=4, circularity_min=0.20) if relaxed else DetectorParams()
    detector, motion = BallDetector(params), MotionCue()
    reserve = []
    try:
        for i, image in frames(cap, data['width'], stop=len(data['frame'])):
            motion.update(image, data['H'][i])
            xy, logits = score_frame(detector, motion, scorer, image)
            if not relaxed:
                np.testing.assert_allclose(xy[logits >= scorer.threshold], data['cands'][i], atol=1e-7)
            reserve.append((xy, logits))
            if i % 1200 == 0:
                print(f'{video.stem}: quadro {i}', flush=True)
    finally:
        cap.release()
    if len(reserve) != len(data['frame']):
        raise RuntimeError(f'{video}: quantidade de quadros diferente do replay')
    return reserve


class ScoreAfterKick:
    def __init__(self, fps: float):
        self.kick = KickTracker(TrackerParams(fps=fps), support=3, min_speed=18, relative_tolerance=0.25)
        self.restart_frame: int | None = None

    def step(self, frame: int, normal: np.ndarray, scores: np.ndarray,
             weak: np.ndarray, weak_scores: np.ndarray):
        tracker = self.kick.tracker
        use_weak = False
        if (self.restart_frame is not None and 0 < frame - self.restart_frame <= WINDOW
                and tracker.kf is not None and len(weak)):
            prediction, covariance = predicted_gate(tracker)
            strong_inside = len(normal) and (mahalanobis2(normal, prediction, covariance) <= tracker.threshold).any()
            if not strong_inside:
                inside = mahalanobis2(weak, prediction, covariance) <= tracker.threshold
                if inside.any():
                    # Apenas propostas fracas que já satisfazem o gate entram nesta correção.
                    normal, scores, use_weak = weak[inside], weak_scores[inside], True
        anchor = self.kick.last_confirmed
        result, restart = self.kick.step(frame, normal, scores)
        if use_weak:
            self.kick.last_confirmed = anchor
        if restart:
            self.restart_frame = frame
        elif result.lost or result.new_track:
            self.restart_frame = None
        return result, restart, use_weak and result.z is not None


def shape_predictions(kick: KickTracker, frame: int, normal: np.ndarray) -> np.ndarray:
    """Só abre a busca quando falta o terceiro ponto de uma hipótese rápida."""
    tracker = kick.tracker
    if tracker.kf is None:
        return np.empty((0, 2))
    paths = [p for p in kick.confirmation.paths if len(p.observations) == 2 and p.last.frame == frame - 1
             and np.linalg.norm(p.velocity) >= kick.min_speed]
    if not paths:
        return np.empty((0, 2))
    center, covariance = predicted_gate(tracker)
    if len(normal) and (mahalanobis2(normal, center, covariance) <= tracker.threshold).any():
        return np.empty((0, 2))
    predictions = np.array([p.last.xy + p.velocity for p in paths])
    near_normal = np.linalg.norm(predictions[:, None] - normal[None, :], axis=2)
    return predictions[~(near_normal <= 10).any(axis=1)]


def select_shape(tracker, predictions: np.ndarray, relaxed: np.ndarray) -> int | None:
    if not len(relaxed) or not len(predictions):
        return None
    center, covariance = predicted_gate(tracker)
    distances = np.linalg.norm(predictions[:, None] - relaxed[None, :], axis=2).min(axis=0)
    distances[mahalanobis2(relaxed, center, covariance) <= tracker.threshold] = np.inf
    best = int(np.argmin(distances))
    return best if distances[best] <= 10 else None


def shape_index(kick: KickTracker, frame: int, normal: np.ndarray, relaxed: np.ndarray) -> int | None:
    return select_shape(kick.tracker, shape_predictions(kick, frame, normal), relaxed)


def run(data: dict, reserve: list[tuple[np.ndarray, np.ndarray]], threshold: float, margin: float,
        relaxed: list[tuple[np.ndarray, np.ndarray]] | None = None) -> pd.DataFrame:
    pipeline = ScoreAfterKick(data['fps'])
    rows = []
    for i, H, xy, scores, (all_xy, logits) in zip(
            data['frame'], data['H'], data['cands'], data['scores'], reserve, strict=True):
        strong = Stabilizer.apply(H, xy) if len(xy) else xy
        band = (logits < threshold) & (logits >= threshold - margin)
        weak = Stabilizer.apply(H, all_xy[band]) if band.any() else all_xy[band]
        added_shape = None
        if relaxed is not None:
            relaxed_xy, relaxed_logits = relaxed[i]
            keep = relaxed_logits >= threshold
            if keep.any():
                points = Stabilizer.apply(H, relaxed_xy[keep])
                extra = shape_index(pipeline.kick, i, strong, points)
                if extra is not None:
                    added_shape = points[extra]
                    strong = np.vstack((strong, added_shape))
                    scores = np.append(scores, BallScorer.prob(relaxed_logits[keep][extra]))
        step, restart, rescued = pipeline.step(i, strong, scores, weak, BallScorer.prob(logits[band]))
        inverse = np.linalg.inv(H)
        z = Stabilizer.apply(inverse, step.z.reshape(1, 2))[0] if step.z is not None else (np.nan, np.nan)
        estimate = Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0] if step.x is not None else (np.nan, np.nan)
        shape_restart = restart and added_shape is not None and np.array_equal(step.z, added_shape)
        rows.append((i, step.state.value, *z, *estimate, restart, rescued, shape_restart))
    return pd.DataFrame(rows, columns=['frame', 'state', 'z_x', 'z_y', 'est_x', 'est_y',
                                      'kick_restart', 'weak_measurement', 'shape_restart'])


def inspect_slice(name: str, reserve: list, scorer: BallScorer, out: Path) -> None:
    rows = [(i, x, y, logit, logit >= scorer.threshold)
            for start in SHOTS[name] for i in range(start, start + 15)
            for (x, y), logit in zip(*reserve[i], strict=True)]
    pd.DataFrame(rows, columns=['frame', 'x', 'y', 'logit', 'strong']).to_csv(
        out / f'{name}_candidatas.csv', index=False)


def evaluate_windows(name: str, label: str, log: pd.DataFrame, dense: pd.DataFrame, scale: float) -> list[dict]:
    rows = []
    for shot, selected in dense[dense.video == name].groupby('shot'):
        m = selected.merge(log, on='frame', validate='one_to_one')
        gx, gy = m.x * scale, m.y * scale
        visible = m.visible.eq(1)
        hit = visible & (np.hypot(m.z_x - gx, m.z_y - gy) <= 10)
        est = visible & (np.hypot(m.est_x - gx, m.est_y - gy) <= 10)
        first = m.loc[hit, 'frame'].min()
        rows.append(dict(video=name, variant=label, shot=shot, visible=int(visible.sum()),
                         first_meas=first, delay_frames=first - shot, correct_meas=int(hit.sum()),
                         correct_est=int(est.sum()), wrong_meas=int((m.z_x.notna() & ~hit).sum())))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', nargs='+', type=Path)
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/kick_blur'))
    parser.add_argument('--dense', type=Path, default=Path('data/annotations_aerial/kick_windows.csv'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    broad, windows = [], []
    dense = pd.read_csv(args.dense)
    for video in args.videos:
        name = video.stem
        cache = Path('outputs/experiments') / name / 'replay_cache.pkl'
        model = f'data/models/ball_scorer_{name}.json'
        data = collect(str(video), model, cache=cache)
        scorer = BallScorer.load(model)
        reserve = collect_reserve(video, data, scorer)
        relaxed = collect_reserve(video, data, scorer, relaxed=True)
        inspect_slice(name, reserve, scorer, args.out)
        ann = load_annotations(Path(f'data/annotations/{name}.csv'), data['size'][0] / data['orig_width'])
        split = split_frame(ann)
        base = replay(data, TrackerParams(fps=data['fps']), None, False).assign(kick_restart=False)
        variants = [('original', base), ('retomada', run(data, reserve, scorer.threshold, 0)),
                    ('score_local', run(data, reserve, scorer.threshold, MARGIN)),
                    ('score_e_forma', run(data, reserve, scorer.threshold, MARGIN, relaxed))]
        for label, log in variants:
            log.to_csv(args.out / f'{name}_{label}.csv', index=False)
            row = summarize(name, label, log[log.frame >= split], ann[ann.frame >= split])
            row['weak_total'] = int(log.weak_measurement.sum()) if 'weak_measurement' in log else 0
            row['shape_total'] = int(log.shape_restart.sum()) if 'shape_restart' in log else 0
            broad.append(row)
            windows.extend(evaluate_windows(name, label, log, dense, data['size'][0] / data['orig_width']))
            print(row, flush=True)
    pd.DataFrame(broad).to_csv(args.out / 'resumo.csv', index=False)
    result = pd.DataFrame(windows)
    result.to_csv(args.out / 'janelas.csv', index=False)
    print(result.to_string(index=False))


if __name__ == '__main__':
    main()
