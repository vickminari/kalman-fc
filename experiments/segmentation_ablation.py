"""Ablação da segmentação do branco (report 042), medida nos vídeos com marcação.

    python -m experiments.segmentation_ablation videos/campo_lateral.MOV videos/lateral_c.MOV

Para cada vídeo, lê e estabiliza cada quadro uma vez e roda o detector com cada variante
de `DetectorParams` sobre o mesmo quadro (o movimento compensado e o Lab também são
compartilhados). O score combinado (--scorer) é o mesmo para todas as variantes, então
o resultado mede o efeito da máscara com o modelo atual, sem retreino.

Por variante e vídeo, contra data/annotations/<vídeo>.csv (raio de 10 px a 640):
    - hsv_bola_pct: % dos quadros visíveis com alguma candidata na bola (geração);
    - score_bola_pct: % com a candidata da bola acima do limiar do score;
    - falsos_quadro: candidatas fora da bola acima do limiar, por quadro marcado;
    - estimativa/medição na bola e aceitas com a bola invisível da trilha F1 padrão
      (mesmo replay do experiments.replay_tracker, igual ao src.main).
Resultado em outputs/experiments/segmentacao/resultado.csv.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from experiments.replay_tracker import replay
from src.detector import BallDetector, DetectorParams
from src.evaluation import evaluate_track, load_annotations
from src.lss import to_lab
from src.motion_cue import MotionCue
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import TrackerParams
from src.video import frames, open_video, processing_size, video_info

# Linha de base da ablação: um limiar só (o padrão até 06/12). O padrão atual são os
# 4 níveis do report 045, que aqui é a variante "niveis_40_30_20_10".
BASE = DetectorParams(white_v_offsets=())
VARIANTS = {
    "base": BASE,
    "offset_20": replace(BASE, white_v_offset=20),
    "offset_15": replace(BASE, white_v_offset=15),
    "offset_10": replace(BASE, white_v_offset=10),
    "cresce_15_r3": replace(BASE, white_grow_delta=15, white_grow_px=3),
    "cresce_25_r3": replace(BASE, white_grow_delta=25, white_grow_px=3),
    "cresce_25_r5": replace(BASE, white_grow_delta=25, white_grow_px=5),
    "cresce_40_r5": replace(BASE, white_grow_delta=40, white_grow_px=5),
    # vários limiares, fica a mancha mais redonda em cada lugar (report 045)
    "niveis_30_15": replace(BASE, white_v_offsets=(30, 15)),
    "niveis_30_20_10": replace(BASE, white_v_offsets=(30, 20, 10)),
    "niveis_40_30_20_10": replace(BASE, white_v_offsets=(40, 30, 20, 10)),
    "niveis_50_40_30_20_10_0": replace(BASE, white_v_offsets=(50, 40, 30, 20, 10, 0)),
}


def ball_hits(xy: np.ndarray, label) -> np.ndarray:
    """Candidatas a até 10 px da marcação (todas False se a bola não está visível)."""
    if label is None or label.visible != 1 or not len(xy):
        return np.zeros(len(xy), bool)
    return np.hypot(xy[:, 0] - label.gx, xy[:, 1] - label.gy) <= 10


def run_video(video: Path, scorer: BallScorer, variants: dict[str, DetectorParams]) -> list[dict]:
    cap = open_video(str(video))
    info = video_info(cap, str(video))
    pw, _ = processing_size(info.width, info.height, 640)
    ann = load_annotations(Path("data/annotations") / f"{video.stem}.csv", pw / info.width)
    labels = {int(a.frame): a for a in ann.itertuples()}
    detectors = {k: BallDetector(p) for k, p in variants.items()}
    stab, motion = Stabilizer(), MotionCue()
    per = {k: dict(fps=info.fps, frame=[], H=[], cands=[], scores=[], hsv=0, above=0, false=0, ms=0.0)
           for k in variants}
    try:
        for i, image in frames(cap, pw, 0, info.n_frames):
            H = stab.update(image).H
            motion.update(image, H)
            lab = to_lab(image)
            label = labels.get(i)
            for k, det in detectors.items():
                t0 = perf_counter()
                cands = det.detect(image).candidates
                xy = np.array([[c.x, c.y] for c in cands]).reshape(-1, 2)
                z = np.zeros(0)
                if len(cands):
                    mv = motion.scores(xy[:, 0], xy[:, 1], np.array([c.diameter for c in cands]))
                    z = scorer.z(scorer.feature_matrix(cands, mv, lab, pw))
                d = per[k]
                d["ms"] += (perf_counter() - t0) * 1000
                keep = z >= scorer.threshold
                hit = ball_hits(xy, label)
                if label is not None and label.visible in (0, 1):
                    d["hsv"] += bool(hit.any())
                    d["above"] += bool((hit & keep).any())
                    d["false"] += int((~hit & keep).sum())
                d["frame"].append(i)
                d["H"].append(H)
                d["cands"].append(xy[keep])
                d["scores"].append(BallScorer.prob(z[keep]))
            if i % 600 == 0:
                print(video.stem, i, flush=True)
    finally:
        cap.release()
    n_vis = int((ann.visible == 1).sum())
    n_lab = int(ann.visible.isin([0, 1]).sum())
    rows = []
    for k, d in per.items():
        r = evaluate_track(replay(d, TrackerParams(fps=info.fps), None, False), ann)
        rows.append(dict(video=video.stem, variante=k,
                         hsv_bola_pct=round(100 * d["hsv"] / n_vis, 1),
                         score_bola_pct=round(100 * d["above"] / n_vis, 1),
                         falsos_quadro=round(d["false"] / n_lab, 3),
                         estimativa_na_bola_pct=r["estimate_on_ball_pct"],
                         medicao_na_bola_pct=r["measurement_on_ball_pct"],
                         aceitas_bola_invisivel=r["accepted_while_invisible"],
                         ms_detector_score=round(d["ms"] / len(d["frame"]), 2)))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("videos", type=Path, nargs="+")
    ap.add_argument("--scorer", default="data/models/ball_scorer_campo_lateral.json")
    ap.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=list(VARIANTS))
    ap.add_argument("--out", type=Path, default=Path("outputs/experiments/segmentacao"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    scorer = BallScorer.load(args.scorer)
    chosen = {k: VARIANTS[k] for k in args.variants}
    rows = [row for v in args.videos for row in run_video(v, scorer, chosen)]
    table = pd.DataFrame(rows)
    name = "resultado.csv" if len(args.videos) > 1 else f"resultado_{args.videos[0].stem}.csv"
    table.to_csv(args.out / name, index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
