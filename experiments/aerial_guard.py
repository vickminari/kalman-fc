"""Ablação da arbitragem entre a trilha original e o replay aéreo independente.

Rode experiments.aerial_temporal antes deste módulo. Os CSVs contêm saídas causais
quadro a quadro. A arbitragem só usa o quadro atual e as saídas anteriores.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.aerial_temporal import summarize_dense
from experiments.track_diagnostics import split_frame
from src.evaluation import evaluate_track
from src.stabilize import Stabilizer

MAX_AGE_FRAMES = 45  # cerca de 1,5 s nos vídeos de 30 fps


def recent_confirmation(base: pd.DataFrame, max_age: int = MAX_AGE_FRAMES) -> pd.Series:
    """Limita a cobertura aérea a um intervalo após a última medição confirmada."""
    confirmed = (base.state == 'RASTREANDO') & base.z_x.notna()
    last_frame = base.frame.where(confirmed).ffill()
    return (base.frame - last_frame) <= max_age


def anchored_support(base: pd.DataFrame, aerial: pd.DataFrame) -> np.ndarray:
    """Confere se o segmento aéreo recente pode remontar a uma medição original confirmada."""
    matrices = base[[f'h{i}{j}' for i in range(3) for j in range(3)]].to_numpy().reshape(-1, 3, 3)
    reference = base[['z_x', 'z_y']].to_numpy()
    proposed = aerial[['z_x', 'z_y']].to_numpy()
    support = np.zeros(len(base), dtype=bool)
    recent = []
    anchor = None
    for i, (H, original, alternative) in enumerate(zip(matrices, reference, proposed, strict=True)):
        if base.state.iat[i] == 'RASTREANDO' and np.isfinite(original).all():
            anchor = i, Stabilizer.apply(H, original)[0]
        recent = [pair for pair in recent if i - pair[0] < 4]
        if not aerial.air_measurement.iat[i]:
            continue
        recent.append((i, Stabilizer.apply(H, alternative)[0]))
        if anchor is None or len(recent) < 3:
            continue
        t0, x0 = anchor
        first, x1 = recent[0]
        last, x2 = recent[-1]
        if not t0 < first or last - t0 > MAX_AGE_FRAMES:
            continue
        velocity = (x2 - x1) / (last - first)
        # Retroprojeção curta com margem crescente para curvatura e ruído de posição.
        residual = np.linalg.norm(x0 - (x1 - velocity * (first - t0)))
        support[i] = residual <= 20 + 2 * (first - t0)
    return support


def select_output(base: pd.DataFrame, aerial: pd.DataFrame, allowed: np.ndarray) -> pd.DataFrame:
    """Copia a medição aérea apenas para a saída selecionada pelo árbitro."""
    allowed = np.asarray(allowed, dtype=bool) & aerial.air_measurement.to_numpy()
    source = {'z_x': 'z_x', 'z_y': 'z_y', 'est_x': 'z_x', 'est_y': 'z_y', 'state': 'state'}
    return base.assign(**{dst: np.where(allowed, aerial[src], base[dst]) for dst, src in source.items()},
                       air_measurement=allowed)


def compare(input_dir: Path, out: Path, dense: pd.DataFrame, stem: str) -> tuple[list[dict], list[dict]]:
    ann = pd.read_csv(input_dir / f'{stem}_recortes.csv')
    split = split_frame(ann)
    test = ann.loc[ann.frame >= split]
    base = pd.read_csv(input_dir / f'{stem}_base.csv')
    aerial = pd.read_csv(input_dir / f'{stem}_temporal_hsv.csv')
    if not base.frame.equals(aerial.frame):
        raise ValueError(f'{stem}: trilhas com quadros diferentes')
    missing = base.est_x.isna()
    persistent = aerial.air_measurement.rolling(4, min_periods=1).sum() >= 3
    options = {
        'base': base.assign(air_measurement=False),
        'aereo_integrado': aerial,
        'proteger_medicao': select_output(base, aerial, base.z_x.isna()),
        'preencher_lacuna': select_output(base, aerial, missing),
        'lacuna_persistente': select_output(base, aerial, missing & persistent),
        'lacuna_recente': select_output(base, aerial, missing & persistent & recent_confirmation(base)),
        'lacuna_ancorada': select_output(base, aerial, missing & anchored_support(base, aerial)),
    }
    broad, narrow = [], []
    for name, log in options.items():
        result = evaluate_track(log, test)
        paired = test.merge(log, on='frame').merge(
            base[['frame', 'est_x', 'est_y']], on='frame', suffixes=('', '_base'))
        original = np.hypot(paired.est_x_base - paired.gx, paired.est_y_base - paired.gy) <= 10
        new = np.hypot(paired.est_x - paired.gx, paired.est_y - paired.gy) <= 10
        visible = paired.visible == 1
        broad.append(dict(video=stem, variant=name, on_ball=result['estimate_on_ball_pct'],
                          lost=int((visible & original & ~new).sum()), new=int((visible & ~original & new).sum()),
                          off_ball=int((visible & paired.est_x.notna() & ~new).sum()),
                          accepted_while_invisible=result['accepted_while_invisible']))
        narrow.append(summarize_dense(stem, 1 / 3, log, dense, name))
        if name not in ('base', 'aereo_integrado'):
            log.to_csv(out / f'{stem}_{name}.csv', index=False)
    return broad, narrow


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=Path('outputs/experiments/aerial_temporal'))
    parser.add_argument('--out', type=Path, default=Path('outputs/experiments/aerial_guard'))
    parser.add_argument('--dense', type=Path, default=Path('data/annotations_aerial/long_flights.csv'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    dense = pd.read_csv(args.dense)
    broad, narrow = [], []
    for stem in dense.video.unique():
        video_broad, video_narrow = compare(args.input, args.out, dense, stem)
        broad.extend(video_broad)
        narrow.extend(video_narrow)
    for name, rows in [('resumo', broad), ('resumo_denso', narrow)]:
        table = pd.DataFrame(rows)
        table.to_csv(args.out / f'{name}.csv', index=False)
        print(table.to_string(index=False))


if __name__ == '__main__':
    main()
