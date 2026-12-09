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
import time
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
    top = np.hstack([_label(frame, "(a) Quadro"), _label(field_vis, "(b) Grama abaixo da borda")])
    bot = np.hstack([_label(white_vis, "(c) Branco no campo"), _label(cand_vis, "(d) Candidatas")])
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


def minimapa(tag: str = "fig_minimapa", video: str = "videos/lateral_c.MOV",
             quadro: int = 961, altura: int = 400) -> None:
    """Campo virtual: (a) calibração sobreposta ao quadro dos marcos, (b) minimapa no `quadro`.

    O minimapa é redesenhado a partir do track.csv de uma rodada com o campo, em `altura` px
    (o do vídeo de saída tem só a altura do quadro, 360 px, e sairia borrado no PDF).
    A mesma rodada gera o vídeo de onde o quadro foi escolhido:

        python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json \\
            --save-video --tag fig_minimapa
    """
    from src.field import Calibration, FieldModel, LandmarkSet
    from src.minimap import Minimap
    from tools.calibrate_field import draw_overlay

    stem = Path(video).stem
    lm = LandmarkSet.load(Path("data/calib") / f"{stem}_landmarks.json")
    calib = Calibration.load(Path("data/calib") / f"{stem}_field.json")

    # (a) malha do campo, linha do gol, laterais, traves e marcos (círculos verdes) no quadro dos marcos
    cap = cv2.VideoCapture(video)
    cap.set(cv2.CAP_PROP_POS_FRAMES, lm.frame)
    ok, img = cap.read()
    assert ok, f"não consegui ler o quadro {lm.frame} de {video}"
    ov = draw_overlay(img, calib, lm, info=False, lw=3)

    # (b) minimapa: repete as chamadas do src.main até o quadro escolhido, para ter o mesmo rastro
    log = pd.read_csv(Path("outputs") / tag / "track.csv")
    pw = 640
    ph = round(pw * img.shape[0] / img.shape[1])
    mm = Minimap(FieldModel(calib, pw), altura, (pw, ph))

    def xy(r, a, b):
        return None if pd.isna(r[a]) else np.array([r[a], r[b]])

    for _, r in log[log.frame <= quadro].iterrows():
        mini = mm.draw(xy(r, "world_X", "world_Y"), xy(r, "meas_X", "meas_Y"),
                       None if pd.isna(r.speed_kmh) else float(r.speed_kmh),
                       new_track=bool(r.new_track), dark=r.state == "NO_ESCURO")

    mini = mini[23:]                     # tira a barra de texto do topo (posição e velocidade)
    h = mini.shape[0]
    ov = cv2.resize(ov, (round(ov.shape[1] * h / ov.shape[0]), h), interpolation=cv2.INTER_AREA)
    FIGS.mkdir(parents=True, exist_ok=True)
    out = FIGS / "minimapa.jpg"
    sep = np.full((h, 12, 3), 255, np.uint8)
    # sem rótulos na imagem: (a) e (b) ficam na legenda do LaTeX, que aceita acentos
    cv2.imwrite(str(out), np.hstack([ov, sep, mini]), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(out)

    # números citados na subseção "Campo virtual" e em "Desempenho e limitações" do relatório
    med = log[log.meas_X.notna()]
    v = med.speed_kmh.dropna()
    dentro = med.world_X.between(-0.5, 13.5) & med.world_Y.between(-0.5, 15)
    print(f"velocidade nos quadros com medição: mediana {v.median():.1f} km/h, "
          f"p95 {v.quantile(0.95):.1f} km/h ({len(v)} quadros); "
          f"medições dentro do campo: {100 * dentro.mean():.1f}%")

    # custo do minimapa por quadro, como no src.main: altura do quadro processado e junção com ele
    mm = Minimap(FieldModel(calib, pw), ph, (pw, ph))
    quadro_vazio = np.zeros((ph, pw, 3), np.uint8)
    linhas = list(log.itertuples(index=False))
    t0 = time.perf_counter()
    for r in linhas:
        e = None if pd.isna(r.world_X) else np.array([r.world_X, r.world_Y])
        m = None if pd.isna(r.meas_X) else np.array([r.meas_X, r.meas_Y])
        np.hstack([quadro_vazio, mm.draw(e, m, None if pd.isna(r.speed_kmh) else float(r.speed_kmh),
                                         new_track=bool(r.new_track), dark=r.state == "NO_ESCURO")])
    print(f"desenho do minimapa: {(time.perf_counter() - t0) / len(linhas) * 1000:.2f} ms por quadro "
          f"({len(linhas)} quadros)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("figura", choices=["passos", "oclusao", "recortes", "minimapa"])
    ap.add_argument("--frame", type=int, default=3287)
    a = ap.parse_args()
    {"passos": lambda: passos(a.frame), "oclusao": oclusao, "recortes": recortes,
     "minimapa": minimapa}[a.figura]()
