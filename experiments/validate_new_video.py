"""Valida a configuração estável num vídeo novo, sem treinar nada nele.

    python -m experiments.validate_new_video videos/lateral_c.MOV

A configuração estável (report 027) é a referência F1 com retomada após o chute e
reserva de blobs sob demanda. Tudo o que é aprendido vem dos vídeos antigos:
    - o score combinado vem de --scorer (padrão: modelo do campo_lateral);
    - o ranking dos blobs é ajustado nas primeiras metades de --train, como no
      experiments.kick_motion_latency.
O vídeo novo entra só como teste, inteiro. Assim o resultado mede a generalização.

Salva, por quadro, a saída da trilha principal (referência) e a publicada
(com a reserva), e compara as duas com data/annotations/<vídeo>.csv.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from experiments.kick_motion import SharedDetector, fit_ranking, load_case, training_proposals
from experiments.kick_motion_latency import StreamingTrack
from src.evaluation import load_annotations
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.video import frames, open_video, processing_size, video_info


def to_current(H: np.ndarray, step) -> tuple[float, float, float, float]:
    """Medição e estimativa do quadro de referência (estabilizado) para o quadro atual."""
    inverse = np.linalg.inv(H)
    z = Stabilizer.apply(inverse, step.z.reshape(1, 2))[0] if step.z is not None else (np.nan, np.nan)
    x = Stabilizer.apply(inverse, step.x[:2].reshape(1, 2))[0] if step.x is not None else (np.nan, np.nan)
    return float(z[0]), float(z[1]), float(x[0]), float(x[1])


def score(log: pd.DataFrame, ann: pd.DataFrame, prefix: str, radius: float = 10.0) -> dict:
    """Acerto (estimativa e medição a <= radius px da marcação) e aceitas com a bola invisível.

    `log` tem as colunas <prefix>_zx, <prefix>_zy, <prefix>_ex, <prefix>_ey em px do
    quadro atual, na resolução de processamento, como as marcações convertidas.
    """
    m = ann.merge(log, on="frame", how="inner")
    vis, inv = m[m.visible == 1], m[m.visible == 0]
    d_est = np.hypot(vis[f"{prefix}_ex"] - vis.gx, vis[f"{prefix}_ey"] - vis.gy)
    d_meas = np.hypot(vis[f"{prefix}_zx"] - vis.gx, vis[f"{prefix}_zy"] - vis.gy)
    n = len(vis)
    return {
        "ball_visible": int(n),
        "estimate_on_ball": int((d_est <= radius).sum()),
        "estimate_on_ball_pct": round(100 * float((d_est <= radius).sum()) / n, 1) if n else None,
        "measurement_on_ball_pct": round(100 * float((d_meas <= radius).sum()) / n, 1) if n else None,
        "accepted_while_invisible": int(inv[f"{prefix}_zx"].notna().sum()),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--train", type=Path, nargs="+",
                    default=[Path("videos/campo_lateral.MOV"), Path("videos/campo_centro.MOV")],
                    help="vídeos de onde vem o ranking dos blobs (primeiras metades)")
    ap.add_argument("--scorer", default="data/models/ball_scorer_campo_lateral.json")
    ap.add_argument("--out", type=Path, default=None, help="padrão: outputs/experiments/<vídeo>/validacao")
    args = ap.parse_args()
    out = args.out or Path("outputs/experiments") / args.video.stem / "validacao"
    out.mkdir(parents=True, exist_ok=True)
    cv2.ocl.setUseOpenCL(False)

    # Mesmo ajuste do ranking usado na configuração estável (só vídeos de treino).
    model = fit_ranking(*training_proposals([load_case(v) for v in args.train]), color=False)

    cap = open_video(str(args.video))
    info = video_info(cap, str(args.video))
    width, _ = processing_size(info.width, info.height, 640)
    detector = SharedDetector(BallScorer.load(args.scorer))
    tracking, stabilizer = StreamingTrack(info.fps, model, "sob_demanda"), Stabilizer()
    rows = []
    try:
        for frame, image in frames(cap, width, stop=info.n_frames):
            H = stabilizer.update(image).H
            published, blob = tracking.step(frame, H, image, detector.inputs(image, H))
            rows.append((frame, *to_current(H, tracking.last_original), *to_current(H, published), blob))
            if frame % 600 == 0:
                print(args.video.stem, frame, flush=True)
    finally:
        cap.release()
    log = pd.DataFrame(rows, columns=["frame", "ref_zx", "ref_zy", "ref_ex", "ref_ey",
                                      "est_zx", "est_zy", "est_ex", "est_ey", "blob"])
    log.to_csv(out / "trilha.csv", index=False)

    ann = load_annotations(Path("data/annotations") / f"{args.video.stem}.csv", width / info.width)
    result = {"video": args.video.stem, "fps": round(info.fps, 3), "frames": len(log),
              "scorer": args.scorer, "train": [str(v) for v in args.train],
              "blobs_publicados": int(log.blob.sum()),
              "referencia": score(log, ann, "ref"), "estavel": score(log, ann, "est")}
    (out / "resumo.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
