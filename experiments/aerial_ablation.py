"""Ablação em F1 de candidatos a bola aérea, aparência e associação.

    python -m experiments.aerial_ablation videos/campo_lateral.MOV videos/campo_centro.MOV

Treina com as primeiras metades dos vídeos em conjunto. Avalia as segundas
metades por vídeo. Escreve em outputs/experiments/aerial_ablation/.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd
from scipy.special import expit

from experiments.candidate_features import logistic_fit
from experiments.replay_tracker import collect, replay
from experiments.track_diagnostics import split_frame
from src.detector import BallDetector
from src.evaluation import evaluate_track, load_annotations
from src.gating import mahalanobis2
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackerParams
from src.video import frames, open_video

RADIUS = 10.0
FALSE_BUDGET = 0.25  # candidatos falsos adicionais por quadro marcado de treino


@dataclass
class Proposals:
    xy: np.ndarray
    motion: np.ndarray
    color: np.ndarray


def color_histogram(hsv: np.ndarray) -> np.ndarray:
    """Branco, vermelho, verde, azul e outros. A estampa pode aparecer em parte."""
    h, s, v = hsv.T
    colored = (s >= 45) & (v >= 55)
    groups = [(s < 45) & (v >= 100), colored & ((h < 12) | (h >= 168)),
              colored & (h >= 35) & (h < 85), colored & (h >= 85) & (h < 135)]
    fractions = np.array([group.mean() for group in groups])
    return np.append(fractions, 1.0 - fractions.sum()).clip(0, 1)


class AerialDetector:
    def __init__(self):
        self.detector = BallDetector()
        self.history = deque(maxlen=10)
        self.kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    def detect(self, frame: np.ndarray, H: np.ndarray) -> tuple[Proposals, np.ndarray, float]:
        """Diferença para a mediana de t−3, t−6 e t−9, na região acima da grama."""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        field, top = self.detector.field_mask(self.detector.grass_mask(hsv), frame.shape[1] / 640)
        self.push(frame, H)
        proposals, elapsed = self.propose(field=field, hsv=hsv)
        return proposals, top, elapsed

    def push(self, frame: np.ndarray, H: np.ndarray) -> None:
        self.history.append((frame, H))

    def propose(self, roi: tuple[int, int, int, int] | None = None,
                field: np.ndarray | None = None, hsv: np.ndarray | None = None) -> tuple[Proposals, float]:
        """Blobs da diferença compensada. A ROI é dada em pixels do quadro atual."""
        if len(self.history) < self.history.maxlen:
            return Proposals(np.empty((0, 2)), np.empty(0), np.empty((0, 5))), 0.0
        frame, H = self.history[-1]
        height, width = frame.shape[:2]
        x0, y0, x1, y1 = (0, 0, width, height) if roi is None else roi
        if x1 <= x0 or y1 <= y0:
            return Proposals(np.empty((0, 2)), np.empty(0), np.empty((0, 5))), 0.0
        current = frame[y0:y1, x0:x1]
        if hsv is None:
            hsv = cv2.cvtColor(current, cv2.COLOR_BGR2HSV)
        crop = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]])
        transform = crop @ np.linalg.inv(H)
        older = [cv2.warpPerspective(self.history[-1-gap][0], transform @ self.history[-1-gap][1],
                                     (x1 - x0, y1 - y0), borderMode=cv2.BORDER_REPLICATE)
                 for gap in (3, 6, 9)]
        a, b, c = older
        median = cv2.max(cv2.min(a, b), cv2.min(cv2.max(a, b), c))
        diff = cv2.absdiff(cv2.GaussianBlur(current, (5, 5), 0), cv2.GaussianBlur(median, (5, 5), 0))
        # max entre canais sem uma redução NumPy sobre toda a imagem
        b, g, r = cv2.split(diff)
        motion = cv2.max(cv2.max(b, g), r)
        mask = cv2.inRange(motion, 30, 255)
        if field is not None:
            mask = cv2.bitwise_and(mask, cv2.bitwise_not(field[y0:y1, x0:x1]))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel)
        _, labels, stats, xy = cv2.connectedComponentsWithStats(mask)
        left, top_box, w, h, area = stats.T
        keep = np.flatnonzero((area >= 6) & (area <= 900) & (np.maximum(w, h) <= 4 * np.minimum(w, h)))
        keep = keep[keep != 0]
        strengths, colors = [], []
        color_time = 0.0
        for i in keep:
            ys = slice(top_box[i], top_box[i] + h[i])
            xs = slice(left[i], left[i] + w[i])
            blob = labels[ys, xs] == i
            strengths.append(motion[ys, xs][blob].mean())
            start = perf_counter()
            colors.append(color_histogram(hsv[ys, xs][blob]))
            color_time += perf_counter() - start
        return Proposals(xy[keep] + [x0, y0], np.asarray(strengths), np.asarray(colors).reshape(-1, 5)), color_time


@dataclass
class Sample:
    stem: str
    base: dict
    ann: pd.DataFrame
    proposals: list[Proposals]
    ms: np.ndarray
    split: int


def load_sample(video: Path, out: Path) -> Sample:
    stem = video.stem
    cache = Path('outputs/experiments') / stem / 'replay_cache.pkl'
    base = collect(str(video), f'data/models/ball_scorer_{stem}.json', cache=cache)
    ann = load_annotations(Path(f'data/annotations/{stem}.csv'), base['size'][0] / base['orig_width'])
    ann['above'] = False
    ann = ann.set_index('frame')
    cap = open_video(str(video))
    proposals, ms = [], []
    try:
        detector = AerialDetector()
        stop = len(base['frame'])
        for i, image in frames(cap, base['width'], stop=stop):
            start = perf_counter()
            proposed, top, color_time = detector.detect(image, base['H'][i])
            ms.append(((perf_counter() - start) * 1000, color_time * 1000))
            proposals.append(proposed)
            if i in ann.index and ann.at[i, 'visible']:
                x = np.clip(round(ann.at[i, 'gx']), 0, len(top) - 1)
                ann.at[i, 'above'] = ann.at[i, 'gy'] < top[x] - RADIUS
            if i % 900 == 0:
                print(f'{stem}: quadro {i}/{stop}', flush=True)
        if len(proposals) != stop:
            raise RuntimeError(f'{stem}: contagem de quadros não bate com o cache de replay')
    finally:
        cap.release()
    ann = ann.reset_index()
    sample = Sample(stem, base, ann, proposals, np.asarray(ms), split_frame(ann))
    ann.to_csv(out / f'{stem}_recortes.csv', index=False)
    return sample


def attributes(proposal: Proposals, color: bool) -> np.ndarray:
    motion = proposal.motion[:, None]
    return np.column_stack((motion, np.sqrt(proposal.color))) if color else motion


def correct_candidates(xy: np.ndarray, annotation) -> np.ndarray:
    return (np.linalg.norm(xy - [annotation.gx, annotation.gy], axis=1) <= RADIUS) & bool(annotation.visible)


@dataclass
class Appearance:
    mean: np.ndarray
    std: np.ndarray
    weight: np.ndarray
    threshold: float
    color: bool

    def score(self, proposal: Proposals) -> np.ndarray:
        X = (attributes(proposal, self.color) - self.mean) / self.std
        return expit(self.weight[0] + X @ self.weight[1:])


def train(samples: list[Sample], color: bool) -> tuple[Appearance, int]:
    rows, labels, frames_count = [], [], 0
    for sample in samples:
        for ann in sample.ann[sample.ann.frame < sample.split].itertuples():
            proposal = sample.proposals[ann.frame]
            rows.append(attributes(proposal, color))
            labels.append(correct_candidates(proposal.xy, ann))
            frames_count += 1
    X, y = np.concatenate(rows), np.concatenate(labels)
    if not y.any() or y.all():
        raise ValueError('Treino precisa de candidatos positivos e negativos')
    mean, std = X.mean(axis=0), X.std(axis=0).clip(1e-6)
    norm = (X - mean) / std
    weight = logistic_fit(norm, y, l2=10.0)
    negative_scores = np.sort(expit(weight[0] + norm[~y] @ weight[1:]))[::-1]
    budget = min(int(FALSE_BUDGET * frames_count), len(negative_scores) - 1)
    threshold = np.nextafter(negative_scores[budget], np.inf)
    return Appearance(mean, std, weight, threshold, color), int(y.sum())


class AerialTracker(BallTracker):
    """Mantém a prioridade do sensor de solo e testa ordenação aérea dentro do gate."""

    def __init__(self, params: TrackerParams, use_prior: bool):
        super().__init__(params)
        self.use_prior = use_prior
        self.ground_count = 0

    def _start(self, cands, scores):
        if self.ground_count:
            return super()._start(cands[:self.ground_count], scores[:self.ground_count])
        return super()._start(cands, scores)

    def _associate(self, cands, scores, z_pred, S):
        d2 = mahalanobis2(cands, z_pred, S)
        inside = d2 <= self.threshold
        ground = np.flatnonzero(inside[:self.ground_count])
        if len(ground):
            cost = d2[ground] - self.p.score_weight * np.log(scores[ground])
            return int(ground[np.argmin(cost)]), d2
        sky = np.flatnonzero(inside[self.ground_count:]) + self.ground_count
        if len(sky):
            cost = -self.p.score_weight * np.log(scores[sky])
            if self.use_prior:
                cost += d2[sky]
            return int(sky[np.argmin(cost)]), d2
        return None, d2


def track(sample: Sample, retained: list[tuple[np.ndarray, np.ndarray]], use_prior: bool) -> pd.DataFrame:
    tracker = AerialTracker(TrackerParams(fps=sample.base['fps']), use_prior)
    rows = []
    for i, (H, ground, score, (air, air_score)) in enumerate(zip(
            sample.base['H'], sample.base['cands'], sample.base['scores'], retained, strict=True)):
        tracker.ground_count = len(ground)
        xy = np.concatenate((ground, air))
        ref = Stabilizer.apply(H, xy) if len(xy) else xy
        r = tracker.step(ref, np.concatenate((score, air_score)))
        z = xy[r.z_index] if r.z_index is not None else (np.nan, np.nan)
        est = Stabilizer.apply(np.linalg.inv(H), r.x[:2].reshape(1, 2))[0] if r.x is not None else (np.nan, np.nan)
        rows.append((i, r.state.value, *z, *est, r.z_index is not None and r.z_index >= len(ground)))
    return pd.DataFrame(rows, columns=['frame', 'state', 'z_x', 'z_y', 'est_x', 'est_y', 'air_measurement'])


def diagnose_above(sample: Sample, annotations: pd.DataFrame, steps: dict,
                   models: tuple[Appearance, Appearance]) -> pd.DataFrame:
    """Localiza onde o candidato some, usando a elipse da trilha de referência."""
    threshold = BallTracker(TrackerParams()).threshold
    rows = []
    for ann in annotations.itertuples():
        proposal = sample.proposals[ann.frame]
        good = correct_candidates(proposal.xy, ann)
        step = steps[ann.frame]
        has_gate = step.z_pred is not None
        best_d2 = np.nan
        if good.any() and has_gate:
            correct = Stabilizer.apply(sample.base['H'][ann.frame], proposal.xy[good])
            best_d2 = float(mahalanobis2(correct, step.z_pred, step.S).min())
        row = dict(frame=ann.frame, test=ann.frame >= sample.split, raw_hit=good.any(),
                   base_gate=has_gate, correct_inside_gate=best_d2 <= threshold, best_d2=best_d2,
                   base_accepted=step.z_index is not None)
        for label, model in zip(('movement', 'color'), models, strict=True):
            scores = model.score(proposal)
            if good.any():
                best = scores[good].max()
                row[f'{label}_rank'] = int((scores > best).sum() + 1)
                row[f'{label}_best'] = best
                row[f'{label}_passes'] = best >= model.threshold
        rows.append(row)
    return pd.DataFrame(rows)


def evaluate(sample: Sample, out: Path, models: tuple[Appearance, Appearance]) -> list[dict]:
    test = sample.ann[sample.ann.frame >= sample.split]
    above = test[test.above]
    steps = {}
    base = replay(sample.base, TrackerParams(fps=sample.base['fps']), None, False, steps_out=steps)
    base['air_measurement'] = False
    diagnose_above(sample, sample.ann[sample.ann.above], steps, models).to_csv(
        out / f'{sample.stem}_funil.csv', index=False)
    candidate_stats = []
    options = [('base', base)]
    for model in models:
        retained = []
        for proposal in sample.proposals:
            p = model.score(proposal)
            keep = p >= model.threshold
            retained.append((proposal.xy[keep], p[keep]))
        label = 'movimento_cor' if model.color else 'movimento'
        options.append((label, track(sample, retained, True)))
        if model.color:
            options.append(('movimento_cor_sem_prior', track(sample, retained, False)))
        for name, proposals in ((label, [xy for xy, _ in retained]), ('brutos', [p.xy for p in sample.proposals])):
            if name == 'brutos' and model.color:
                continue
            is_correct = [correct_candidates(proposals[a.frame], a) for a in test.itertuples()]
            candidate_stats.append(dict(variant=name, threshold=model.threshold if name != 'brutos' else None,
                                        above_hits=sum(correct_candidates(proposals[a.frame], a).any()
                                                       for a in above.itertuples()),
                                        false_per_frame=np.mean([(~hit).sum() for hit in is_correct])))
    pd.DataFrame(candidate_stats).to_csv(out / f'{sample.stem}_candidatos.csv', index=False)
    results, episodes = [], []
    for name, log in options:
        log.to_csv(out / f'{sample.stem}_{name}.csv', index=False)
        airborne = above.merge(log, on='frame')
        joined = test.merge(log, on='frame')
        hit = np.hypot(joined.z_x - joined.gx, joined.z_y - joined.gy) <= RADIUS
        ground = test[(test.visible == 1) & ~test.above]
        est = np.hypot(airborne.est_x - airborne.gx, airborne.est_y - airborne.gy) <= RADIUS
        meas = np.hypot(airborne.z_x - airborne.gx, airborne.z_y - airborne.gy) <= RADIUS
        annotated = airborne.assign(est_hit=est, meas_hit=meas)
        for _, clip in annotated.groupby(annotated.frame.diff().gt(15).cumsum()):
            start, end = int(clip.frame.iloc[0]), int(clip.frame.iloc[-1])
            observed = joined.loc[hit & joined.frame.gt(end) & joined.frame.le(end + 30), 'frame']
            episodes.append(dict(variant=name, first_frame=start, last_frame=end, marked=len(clip),
                                 est_hits=int(clip.est_hit.sum()), meas_hits=int(clip.meas_hit.sum()),
                                 first_correct_measurement_after=observed.min()))
        results.append(dict(video=sample.stem, variant=name, split=sample.split, above_frames=len(above),
                            above_est_hits=int(est.sum()), above_meas_hits=int(meas.sum()),
                            test_on_ball_pct=evaluate_track(log, test)['estimate_on_ball_pct'],
                            outside_slice_on_ball_pct=evaluate_track(log, ground)['estimate_on_ball_pct'],
                            false_air_accepted=int((joined.air_measurement & ~hit).sum()),
                            invisible_accepted=int(((joined.visible == 0) & joined.z_x.notna()).sum())))
    pd.DataFrame(episodes).to_csv(out / f'{sample.stem}_episodios.csv', index=False)
    for mode, ms in (('movimento', sample.ms[:, 0] - sample.ms[:, 1]), ('movimento e cor', sample.ms[:, 0])):
        print(sample.stem, mode, 'ms P50/P95/P99', np.percentile(ms, [50, 95, 99]).round(2), flush=True)
    print(pd.DataFrame(candidate_stats).to_string(index=False), flush=True)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('videos', type=Path, nargs='+')
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/aerial_ablation'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    samples = [load_sample(video, args.out) for video in args.videos]
    motion, count = train(samples, False)
    color, _ = train(samples, True)
    print(f'{count} candidatos positivos no treino. Limiar movimento={motion.threshold:.4f}, cor={color.threshold:.4f}')
    results = pd.DataFrame([row for sample in samples for row in evaluate(sample, args.out, (motion, color))])
    results.to_csv(args.out / 'resumo.csv', index=False)
    print(results.to_string(index=False))


if __name__ == '__main__':
    main()
