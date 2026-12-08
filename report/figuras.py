"""Figuras do relatório que não saem prontas dos experimentos.

    python -m report.figuras passos   --frame 3287     # passos intermediários do detector
    python -m report.figuras recortes                   # recortes dos gráficos do E1 e do E2
    python -m report.figuras oclusao                    # oclusão proposital (precisa do vídeo
                                                        # gerado com --max-dark 30, ver abaixo)

As figuras vão para report/figs/. A figura da oclusão lê o vídeo de saída de

    python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json \
        --no-field --start 100 --end 118 --max-dark 30 --save-video --tag oclusao_real
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from src.detector import BallDetector, DetectorParams
from src.lss import to_lab
from src.motion_cue import MotionCue
from src.scoring import BallScorer
from src.stabilize import Stabilizer, StabilizerParams
from src.video import frames, open_video, video_info

FIGS = Path(__file__).parent / "figs"
VIDEO = "videos/campo_lateral.MOV"
SCORER = "data/models/ball_scorer_campo_lateral.json"


def _label(img: np.ndarray, text: str) -> np.ndarray:
    out = img.copy()
    cv2.rectangle(out, (0, 0), (24 + 11 * len(text), 26), (255, 255, 255), -1)
    cv2.putText(out, text, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1, cv2.LINE_AA)
    return out


def passos(frame_idx: int, width: int = 640) -> None:
    """(a) quadro, (b) campo, (c) branco no campo, (d) candidatas: HSV × score × marcação."""
    cap = open_video(VIDEO)
    info = video_info(cap, VIDEO)
    det = BallDetector(DetectorParams())
    stab = Stabilizer(StabilizerParams())
    motion = MotionCue()
    scorer = BallScorer.load(SCORER)
    start = frame_idx - 6                     # alguns quadros antes, para o movimento compensado
    for idx, frame in frames(cap, width, start, frame_idx + 1):
        H = stab.update(frame).H
        motion.update(frame, H)
    d = det.detect(frame, keep_masks=True)
    cands = d.candidates
    xy = np.array([[c.x, c.y] for c in cands]).reshape(-1, 2)
    mv = motion.scores(xy[:, 0], xy[:, 1], np.array([c.diameter for c in cands]))
    lab = to_lab(frame) if "lss_sim" in scorer.features else None
    z = scorer.z(scorer.feature_matrix(cands, mv, lab, width))
    keep = z >= scorer.threshold

    ann = pd.read_csv("data/annotations/campo_lateral.csv")
    row = ann[ann.frame == frame_idx]
    s = width / info.width

    field_vis = cv2.cvtColor(cv2.bitwise_and(d.masks["grass"], d.masks["field"]), cv2.COLOR_GRAY2BGR)
    white_vis = cv2.cvtColor(cv2.bitwise_and(d.masks["white"], d.masks["field"]), cv2.COLOR_GRAY2BGR)
    cand_vis = frame.copy()
    for c, k in zip(cands, keep):
        r = max(5, int(c.diameter / 2) + 4)
        # amarelo: candidata do HSV descartada pelo score; azul: candidata que segue para a trilha
        cv2.circle(cand_vis, (int(c.x), int(c.y)), r, (255, 0, 0) if k else (0, 220, 255), 2, cv2.LINE_AA)
    if len(row) and row.visible.iloc[0] == 1:
        gx, gy = row.x.iloc[0] * s, row.y.iloc[0] * s
        cv2.drawMarker(cand_vis, (int(gx), int(gy)), (0, 200, 0), cv2.MARKER_CROSS, 22, 1, cv2.LINE_AA)
    top = np.hstack([_label(frame, "(a) quadro"), _label(field_vis, "(b) grama abaixo da borda")])
    bot = np.hstack([_label(white_vis, "(c) branco no campo"), _label(cand_vis, "(d) candidatas")])
    FIGS.mkdir(parents=True, exist_ok=True)
    out = FIGS / "passos.jpg"
    cv2.imwrite(str(out), np.vstack([top, bot]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"{out}: {len(cands)} candidatas do HSV, {int(keep.sum())} passam no score")


def oclusao(tag: str = "oclusao_real", quadros=(3374, 3386, 3398, 3404),
            crop=(300, 40, 620, 260)) -> None:
    """Quatro quadros do vídeo de saída: antes, durante (2) e na retomada da correção."""
    path = Path("outputs") / tag / "tracked.mp4"
    log = pd.read_csv(Path("outputs") / tag / "track.csv")
    cap = cv2.VideoCapture(str(path))
    first = int(log.frame.iloc[0])
    x0, y0, x1, y1 = crop
    tiles = []
    for q in quadros:
        cap.set(cv2.CAP_PROP_POS_FRAMES, q - first)
        ok, img = cap.read()
        if not ok:
            raise SystemExit(f"quadro {q} não encontrado em {path}")
        st = log[log.frame == q].iloc[0]
        tile = img[y0:y1, x0:x1].copy()
        txt = f"{q}: {st.state}" + (f" ({int(st.dark)})" if st.state == "NO_ESCURO" else "")
        tiles.append(_label(tile, txt))
    FIGS.mkdir(parents=True, exist_ok=True)
    out = FIGS / "oclusao.jpg"
    cv2.imwrite(str(out), np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])]),
                [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(out)


def recortes() -> None:
    """Copia/recorta os gráficos gerados pelos experimentos E1 e E2 (rode-os antes)."""
    exp = Path("outputs/experiments/campo_lateral")
    e1 = cv2.imread(str(next(exp.glob("e1_F1_trecho_295.png"))))
    # painel superior esquerdo do E1: x(t) com detector bruto, medição, estimativa e predição
    cv2.imwrite(str(FIGS / "e1_trecho.png"), e1[40:500, 0:770])
    e2 = cv2.imread(str(exp / "e2_F1_chute_sintetico.png"))
    cv2.imwrite(str(FIGS / "e2_chute.png"), e2[40:, :])
    print(FIGS / "e1_trecho.png", FIGS / "e2_chute.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("figura", choices=["passos", "oclusao", "recortes"])
    ap.add_argument("--frame", type=int, default=3287)
    a = ap.parse_args()
    {"passos": lambda: passos(a.frame), "oclusao": oclusao, "recortes": recortes}[a.figura]()
