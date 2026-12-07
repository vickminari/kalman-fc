"""Ablação da reserva local de blobs após a retomada em F1.

    python -m experiments.kick_motion videos/campo_lateral.MOV videos/campo_centro.MOV
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from experiments.aerial_ablation import AerialDetector, Appearance, Proposals, attributes, correct_candidates
from experiments.aerial_guard import select_output
from experiments.aerial_temporal import predicted_gate
from experiments.candidate_features import logistic_fit
from experiments.kick_blur import (
    MARGIN, WINDOW, ScoreAfterKick, evaluate_windows, score_candidates, score_frame, select_shape, shape_predictions,
)
from experiments.kick_reacquisition import summarize
from experiments.replay_tracker import collect
from experiments.track_diagnostics import split_frame
from src.detector import BallDetector, DetectorParams
from src.evaluation import load_annotations
from src.gating import ellipse, mahalanobis2
from src.motion_cue import MotionCue
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import TrackStep
from src.video import frames, open_video


@dataclass
class VideoCase:
    path: Path
    replay: dict
    annotations: pd.DataFrame
    split: int


def load_case(video: Path) -> VideoCase:
    scorer = f'data/models/ball_scorer_{video.stem}.json'
    cache = Path('outputs/experiments') / video.stem / 'replay_cache.pkl'
    data = collect(str(video), scorer, cache=cache)
    ann = load_annotations(Path(f'data/annotations/{video.stem}.csv'), data['size'][0] / data['orig_width'])
    return VideoCase(video, data, ann, split_frame(ann))


def training_proposals(cases: list[VideoCase]) -> tuple[list[Proposals], np.ndarray]:
    """Ajusta o ranking com blobs encontrados nas marcações das primeiras metades."""
    proposals, labels = [], []
    for case in cases:
        wanted = {a.frame: a for a in case.annotations.itertuples() if a.frame < case.split}
        detector = AerialDetector()
        cap = open_video(str(case.path))
        try:
            for i, image in frames(cap, case.replay['width'], stop=case.split):
                detector.push(image, case.replay['H'][i])
                if i in wanted:
                    proposed, _ = detector.propose()
                    proposals.append(proposed)
                    labels.append(correct_candidates(proposed.xy, wanted[i]))
        finally:
            cap.release()
    y = np.concatenate(labels)
    if not y.any() or y.all():
        raise ValueError('Treino precisa de blobs positivos e negativos')
    return proposals, y


def fit_ranking(proposals: list[Proposals], y: np.ndarray, color: bool, verify: bool = False) -> Appearance:
    X = np.concatenate([attributes(p, color) for p in proposals])
    mean, std = X.mean(axis=0), X.std(axis=0).clip(1e-6)
    weights = logistic_fit((X - mean) / std, y, l2=10.0)
    model = Appearance(mean, std, weights, threshold=0, color=color)
    if verify:
        scores = np.concatenate([model.score(p) for p in proposals])
        model.threshold = float(np.quantile(scores[y], 0.05))
    return model


def fallback_gate(pipeline: ScoreAfterKick, frame: int, *standard: np.ndarray):
    """Abre a reserva quando já houve retomada recente e não há medição preferencial."""
    tracker = pipeline.kick.tracker
    start = pipeline.restart_frame
    if tracker.kf is None or start is None or not 0 < frame - start <= WINDOW:
        return None
    mean, covariance = predicted_gate(tracker)
    if any(len(xy) and (mahalanobis2(xy, mean, covariance) <= tracker.threshold).any() for xy in standard):
        return None
    return mean, covariance


def select_blob(points: np.ndarray, scores: np.ndarray, prediction, threshold: float, prior: bool,
                min_score: float = 0) -> tuple[int | None, int]:
    """Mantém a mesma elegibilidade e muda apenas a ordenação dentro da elipse."""
    if not len(points):
        return None, 0
    d2 = mahalanobis2(points, *prediction)
    candidates = np.flatnonzero((d2 <= threshold) & (scores >= min_score))
    if not len(candidates):
        return None, 0
    cost = -np.log(np.clip(scores[candidates], 1e-6, 1))
    if prior:
        cost += d2[candidates] / 2
    return int(candidates[np.argmin(cost)]), len(candidates)


def region(H: np.ndarray, prediction, threshold: float, shape: tuple[int, ...]) -> tuple[int, int, int, int]:
    height, width = shape[:2]
    boundary = Stabilizer.apply(np.linalg.inv(H), ellipse(*prediction, threshold))
    lo = np.clip(np.floor(boundary.min(axis=0)).astype(int) - 18, [0, 0], [width, height])
    hi = np.clip(np.ceil(boundary.max(axis=0)).astype(int) + 19, [0, 0], [width, height])
    return int(lo[0]), int(lo[1]), int(hi[0]), int(hi[1])


class Variant:
    def __init__(self, fps: float, model: Appearance | None, prior: bool = False, continuous: bool = False):
        self.pipeline = ScoreAfterKick(fps)
        self.model = model
        self.prior = prior
        self.continuous = continuous
        self.last_measurement: int | None = None
        self.rows = []
        self.decisions = []

    def open_gate(self, frame: int, normal: np.ndarray, reserve: np.ndarray):
        if self.model is None or (self.continuous and self.last_measurement != frame - 1):
            return None
        return fallback_gate(self.pipeline, frame, normal, reserve)

    def update(self, frame: int, H: np.ndarray, image: np.ndarray, regular, weak,
               relaxed_detector, blobs: AerialDetector) -> tuple[TrackStep, bool, bool]:
        normal, scores = regular
        reserve, low_scores = weak
        kick = self.pipeline.kick
        predicted = shape_predictions(kick, frame, normal)
        if len(predicted):
            shapes, shape_scores = relaxed_detector()
            chosen = select_shape(kick.tracker, predicted, shapes)
            if chosen is not None:
                normal = np.vstack((normal, shapes[chosen]))
                scores = np.append(scores, shape_scores[chosen])

        selected = False
        gate = self.open_gate(frame, normal, reserve)
        if gate is not None:
            start = perf_counter()
            bounds = region(H, gate, kick.tracker.threshold, image.shape)
            proposal, _ = blobs.propose(bounds)
            xy = Stabilizer.apply(H, proposal.xy) if len(proposal.xy) else proposal.xy
            scores_blob = self.model.score(proposal)
            index, eligible = select_blob(xy, scores_blob, gate, kick.tracker.threshold, self.prior, self.model.threshold)
            choice = [np.nan, np.nan] if index is None else proposal.xy[index]
            self.decisions.append((frame, len(xy), eligible, *choice, (perf_counter() - start) * 1000))
            if index is not None:
                reserve, low_scores, selected = xy[index:index + 1], scores_blob[index:index + 1], True

        step, restart, weak_used = self.pipeline.step(frame, normal, scores, reserve, low_scores)
        if step.z is not None:
            self.last_measurement = frame
        inverse = np.linalg.inv(H)
        z = Stabilizer.apply(inverse, step.z.reshape(1, 2))[0] if step.z is not None else (np.nan, np.nan)
        estimate = Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0] if step.x is not None else (np.nan, np.nan)
        used_blob = selected and weak_used
        self.rows.append((frame, step.state.value, *z, *estimate, restart, used_blob))
        return step, restart, used_blob

    def log(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=['frame', 'state', 'z_x', 'z_y', 'est_x', 'est_y',
                                                'kick_restart', 'blob_measurement'])


class SharedDetector:
    """Uma passagem de detecção e um histórico compartilhados entre as trilhas."""

    def __init__(self, scorer: BallScorer, keep_blob_history: bool = True, *, reserve_area_max: float | None = None):
        self.scorer = scorer
        self.standard = BallDetector()
        self.elongated = BallDetector(DetectorParams(aspect_max=4, circularity_min=0.20))
        self.motion, self.blobs = MotionCue(), AerialDetector()
        self.keep_blob_history = keep_blob_history
        self.reserve_area_max = reserve_area_max
        self.reserve_candidates = []

    def inputs(self, image: np.ndarray, H: np.ndarray):
        if self.keep_blob_history:
            self.blobs.push(image, H)
        self.motion.update(image, H)
        detection = self.standard.detect(image, reserve_area_max=self.reserve_area_max)
        self.reserve_candidates = detection.reserve_candidates
        xy, logits = score_candidates(detection.candidates, self.motion, self.scorer, image)
        threshold = self.scorer.threshold
        strong = logits >= threshold
        band = (~strong) & (logits >= threshold - MARGIN)
        normal = Stabilizer.apply(H, xy[strong]) if strong.any() else xy[strong]
        reserve = Stabilizer.apply(H, xy[band]) if band.any() else xy[band]
        relaxed = None

        def shapes():
            nonlocal relaxed
            if relaxed is None:
                points, values = score_frame(self.elongated, self.motion, self.scorer, image)
                keep = values >= threshold
                ref = Stabilizer.apply(H, points[keep]) if keep.any() else points[keep]
                relaxed = ref, BallScorer.prob(values[keep])
            return relaxed

        return (normal, BallScorer.prob(logits[strong])), (reserve, BallScorer.prob(logits[band])), shapes, self.blobs


def run(case: VideoCase, motion_rank: Appearance, color_rank: Appearance,
        color_verify: Appearance) -> dict[str, Variant]:
    data = case.replay
    variants = {'retomada_local': Variant(data['fps'], None), 'blob_movimento': Variant(data['fps'], motion_rank),
                'blob_hsv': Variant(data['fps'], color_rank), 'blob_hsv_prior': Variant(data['fps'], color_rank, True),
                'blob_hsv_corte': Variant(data['fps'], color_verify),
                'blob_continuo': Variant(data['fps'], motion_rank, continuous=True)}
    detector = SharedDetector(BallScorer.load(f'data/models/ball_scorer_{case.path.stem}.json'))
    cap = open_video(str(case.path))
    try:
        for i, image in frames(cap, data['width'], stop=len(data['frame'])):
            H = data['H'][i]
            inputs = detector.inputs(image, H)
            for trial in variants.values():
                trial.update(i, H, image, *inputs)
            if i % 1200 == 0:
                print(case.path.stem, i, flush=True)
    finally:
        cap.release()
    if len(variants['retomada_local'].rows) != len(data['frame']):
        raise RuntimeError(f'{case.path}: número de quadros mudou')
    return variants


def protect_reference(reference: pd.DataFrame, with_blobs: pd.DataFrame) -> pd.DataFrame:
    """Publica blobs medidos nas lacunas sem transportar seu estado para a trilha principal."""
    return select_output(reference.drop(columns='blob_measurement'),
                         with_blobs.rename(columns={'blob_measurement': 'air_measurement'}),
                         reference.z_x.isna()).rename(columns={'air_measurement': 'blob_measurement'})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/kick_motion'))
    parser.add_argument('--dense', type=Path, default=Path('data/annotations_aerial/kick_windows.csv'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cases = [load_case(video) for video in args.videos]
    proposals, y = training_proposals(cases)
    print(f'treino: {y.sum()} blobs corretos entre {len(y)}', flush=True)
    ranks = [fit_ranking(proposals, y, color) for color in (False, True)]
    verification = fit_ranking(proposals, y, True, verify=True)
    print(f'corte HSV (percentil 5 dos positivos do treino): {verification.threshold:.6f}', flush=True)
    dense = pd.read_csv(args.dense)
    regular, windows = [], []
    for case in cases:
        stem = case.path.stem
        scale = case.replay['size'][0] / case.replay['orig_width']
        trials = run(case, *ranks, verification)
        test = case.annotations[case.annotations.frame >= case.split]
        baseline = trials['retomada_local'].log()
        reference = Path('outputs/experiments/kick_blur') / f'{stem}_score_e_forma.csv'
        if reference.is_file():
            coords = ['z_x', 'z_y', 'est_x', 'est_y']
            np.testing.assert_allclose(baseline[coords], pd.read_csv(reference)[coords], atol=1e-6, equal_nan=True)
        for name, trial in trials.items():
            log = trial.log()
            log.to_csv(args.out / f'{stem}_{name}.csv', index=False)
            metrics = summarize(stem, name, log[log.frame >= case.split], test)
            metrics['blob_total'] = int(log.blob_measurement.sum())
            metrics['asked_roi'] = len(trial.decisions)
            regular.append(metrics)
            windows.extend(evaluate_windows(stem, name, log, dense, scale))
            csv = pd.DataFrame(trial.decisions, columns=['frame', 'n_blobs', 'eligible', 'x', 'y', 'ms'])
            csv.to_csv(args.out / f'{stem}_{name}_buscas.csv', index=False)
            print(metrics, flush=True)
        protected = protect_reference(baseline, trials['blob_continuo'].log())
        protected.to_csv(args.out / f'{stem}_blob_protegido.csv', index=False)
        metrics = summarize(stem, 'blob_protegido', protected[protected.frame >= case.split], test)
        metrics.update(blob_total=int(protected.blob_measurement.sum()),
                       asked_roi=len(trials['blob_continuo'].decisions))
        regular.append(metrics)
        windows.extend(evaluate_windows(stem, 'blob_protegido', protected, dense, scale))
    for filename, rows in [('resumo', regular), ('janelas', windows)]:
        pd.DataFrame(rows).to_csv(args.out / f'{filename}.csv', index=False)


if __name__ == '__main__':
    main()
