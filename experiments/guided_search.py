"""Detecção guiada pelo Kalman: busca local da bola dentro da região de busca (report 043).

    python -m experiments.guided_search videos/campo_lateral.MOV
    python -m experiments.guided_search videos/lateral_c.MOV

Ideia: o detector global (HSV + score) acha a bola em ~65–70% dos quadros visíveis e,
quando falha mais de `max_dark` quadros, a trilha morre (report 041). Aqui o Kalman
passa a guiar a detecção. Com uma trilha confirmada, se nenhuma candidata normal cair
na região de busca do quadro (elipse da covariância prevista, com o teto de 60 px), a
bola é procurada SÓ dentro dessa elipse, de dois jeitos (as variantes combinam):

    - "relaxado": candidatas do HSV com score abaixo do limiar, mas acima de
      limiar − `relax_margin`. Dentro da elipse quase não há falsos (report 041),
      então o score pode ser mais tolerante ali;
    - "ncc": correlação normalizada (cv2.matchTemplate, TM_CCOEFF_NORMED) com um modelo
      da própria bola. O modelo é um recorte colorido em volta da última medição da
      trilha que veio do detector NORMAL. Medições da busca local não atualizam o modelo,
      para ele não derivar para um pé.

A medição local entra no Kalman como qualquer outra: correção normal, com o mesmo Σm.
Sem trilha confirmada, nada muda: o detector global continua sendo quem acha a bola.

Lê o vídeo uma vez. Detecção, score e estabilização são compartilhados; cada variante
tem a sua trilha. Resultado (raio de 10 px a 640) em outputs/experiments/busca_guiada/.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from src.detector import BallDetector
from src.evaluation import evaluate_track, load_annotations
from src.gating import mahalanobis2
from src.lss import to_lab
from src.motion_cue import MotionCue
from src.scoring import BallScorer
from src.stabilize import Stabilizer
from src.tracker import BallTracker, TrackerParams, TrackState
from src.video import frames, open_video, processing_size, video_info


@dataclass
class GuidedParams:
    ncc_min: float | None = None     # None desliga a correlação
    relax_margin: float = 0.0        # 0 desliga as candidatas abaixo do limiar
    template_scale: float = 1.3      # lado do modelo = escala × diâmetro da bola
    template_min: int = 7            # px
    template_max_age: int = 90       # quadros desde a última atualização do modelo
    # Salvaguarda: no máximo `max_local_run` medições locais seguidas sem uma medição do
    # detector normal. Uma trilha que já está num pé não fica viva só pela busca local:
    # ela volta a ficar no escuro e morre no tempo normal (`max_dark`), e o detector
    # global pode reencontrar a bola. None = sem limite.
    max_local_run: int | None = None
    # Retomada tolerante: sem trilha confirmada (buscando ou tentativa), candidatas até
    # `reacq_margin` abaixo do limiar do score também podem iniciar/confirmar uma trilha.
    # A confirmação continua exigindo `confirm_hits` medições coerentes com o Kalman.
    # 0 desliga.
    reacq_margin: float = 0.0


VARIANTS = {
    "base": GuidedParams(),
    "ncc_0.8_seq5": GuidedParams(ncc_min=0.8, max_local_run=5),
    "retomada_1": GuidedParams(reacq_margin=1.0),
    "retomada_2": GuidedParams(reacq_margin=2.0),
    "retomada_3": GuidedParams(reacq_margin=3.0),
    "retomada_2+ncc_0.8_seq5": GuidedParams(reacq_margin=2.0, ncc_min=0.8, max_local_run=5),
    "ncc_0.8_seq10": GuidedParams(ncc_min=0.8, max_local_run=10),
    "ncc_0.7_seq5": GuidedParams(ncc_min=0.7, max_local_run=5),
    "ncc_0.7_seq10": GuidedParams(ncc_min=0.7, max_local_run=10),
    "relaxado_3": GuidedParams(relax_margin=3.0),
    "ncc_0.8": GuidedParams(ncc_min=0.8),
    "ncc_0.7": GuidedParams(ncc_min=0.7),
    "ncc_0.6": GuidedParams(ncc_min=0.6),
    "relaxado_3+ncc_0.7": GuidedParams(relax_margin=3.0, ncc_min=0.7),
}


def predicted_gate(tracker: BallTracker) -> tuple[np.ndarray, np.ndarray] | None:
    """Medição prevista e região de busca (S já com o teto) do próximo passo, sem mexer na trilha.

    Repete o que `BallTracker.step` fará: predição com o Σd da manobra, se houver, e o teto
    `max_gate_px`. Usa uma cópia do filtro, então o estado da trilha não muda.
    """
    if tracker.kf is None:
        return None
    kf = deepcopy(tracker.kf)
    p = tracker.p
    if tracker.dark > 0:
        kf.x[2:] *= p.dark_damping
    boosted = p.maneuver_d2 > 0 and (tracker.boost > 0 or (p.maneuver_in_dark and tracker.dark > 0))
    kf.Sd = tracker.model.Sd * p.maneuver_factor if boosted else tracker.model.Sd
    kf.predict()
    z_pred, S = kf.predicted_measurement()
    return z_pred, tracker._gate_S(S)


def crop(image: np.ndarray, x: float, y: float, half: int) -> np.ndarray | None:
    """Recorte (2·half+1)² centrado em (x, y); None se sair da imagem."""
    xi, yi = int(round(x)), int(round(y))
    h, w = image.shape[:2]
    if xi - half < 0 or yi - half < 0 or xi + half >= w or yi + half >= h:
        return None
    return image[yi - half:yi + half + 1, xi - half:xi + half + 1]


def ncc_peak(image: np.ndarray, template: np.ndarray, center: np.ndarray,
             radius: float) -> tuple[np.ndarray, float] | None:
    """Melhor posição do modelo numa janela quadrada de raio `radius` em volta de `center`.

    Retorna (posição do centro do modelo, NCC) em px da imagem, ou None se a janela não cabe.
    """
    th, tw = template.shape[:2]
    r = int(np.ceil(radius))
    x0 = int(round(center[0])) - r - tw // 2
    y0 = int(round(center[1])) - r - th // 2
    x1, y1 = x0 + 2 * r + tw, y0 + 2 * r + th
    h, w = image.shape[:2]
    x0c, y0c, x1c, y1c = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
    if x1c - x0c < tw + 1 or y1c - y0c < th + 1:
        return None
    res = cv2.matchTemplate(image[y0c:y1c, x0c:x1c], template, cv2.TM_CCOEFF_NORMED)
    _, best, _, loc = cv2.minMaxLoc(res)
    return np.array([x0c + loc[0] + tw // 2, y0c + loc[1] + th // 2], float), float(best)


class GuidedTrack:
    """Trilha F1 com busca local guiada pela região de busca do Kalman."""

    def __init__(self, fps: float, params: GuidedParams):
        self.tracker = BallTracker(TrackerParams(fps=fps))
        self.p = params
        self.template: np.ndarray | None = None
        self.template_frame = -10**9
        self.frame = -1
        self.local_run = 0               # medições locais seguidas desde a última normal

    def step(self, image: np.ndarray, H: np.ndarray, strong: tuple, weak: tuple) -> dict:
        """`strong`/`weak`: (xy atual, prob, logit, diâmetro) das candidatas acima / abaixo do limiar."""
        self.frame += 1
        Hinv = np.linalg.inv(H)
        xy, prob, _, diam = strong
        tr = self.tracker
        if self.p.reacq_margin > 0 and tr.state in (TrackState.SEARCHING, TrackState.TENTATIVE):
            wxy, wprob, wlogit, wdiam = weak
            ok = wlogit >= -self.p.reacq_margin
            xy, prob = np.vstack([xy, wxy[ok]]), np.concatenate([prob, wprob[ok]])
            diam = np.concatenate([diam, wdiam[ok]])
        ref = Stabilizer.apply(H, xy) if len(xy) else xy
        source = "detector"
        allowed = self.p.max_local_run is None or self.local_run < self.p.max_local_run
        gate = predicted_gate(tr) if allowed and tr.state in (TrackState.TRACKING, TrackState.DARK) else None
        if gate is not None:
            z_pred, S = gate
            inside = len(ref) and (mahalanobis2(ref, z_pred, S) <= tr.threshold).any()
            if not inside:
                local = self._local(image, H, Hinv, z_pred, S, weak)
                if local is not None:
                    ref, prob, xy, source = local[0][None], np.array([local[1]]), local[2][None], local[3]
                    diam = np.array([np.nan])
        step = tr.step(ref, prob)
        z = est = (np.nan, np.nan)
        if step.z_index is not None:
            z = tuple(xy[step.z_index])
            self.local_run = self.local_run + 1 if source != "detector" else 0
            # o modelo só aprende com o detector normal, numa trilha confirmada
            if source == "detector" and step.state == TrackState.TRACKING:
                d = diam[step.z_index]
                half = max(self.p.template_min, int(round(self.p.template_scale * d))) // 2
                patch = crop(image, z[0], z[1], half)
                if patch is not None:
                    self.template, self.template_frame = patch.copy(), self.frame
        if step.x is not None:
            est = tuple(Stabilizer.apply(Hinv, step.x[:2].reshape(1, 2))[0])
        if step.state == TrackState.SEARCHING:
            self.template, self.local_run = None, 0
        return dict(frame=self.frame, state=step.state.value, z_x=z[0], z_y=z[1], est_x=est[0], est_y=est[1],
                    source=source if step.z_index is not None else "")

    def _local(self, image, H, Hinv, z_pred, S, weak):
        """Medição local dentro da elipse: candidata relaxada mais provável, ou pico da NCC."""
        tr = self.tracker
        if self.p.relax_margin > 0:
            wxy, wprob, wlogit, _ = weak
            ok = wlogit >= -self.p.relax_margin  # wlogit já vem como logit − limiar
            if ok.any():
                wref = Stabilizer.apply(H, wxy[ok])
                d2 = mahalanobis2(wref, z_pred, S)
                inside = d2 <= tr.threshold
                if inside.any():
                    k = int(np.argmax(np.where(inside, wlogit[ok], -np.inf)))
                    return wref[k], max(float(wprob[ok][k]), 1e-3), wxy[ok][k], "relaxado"
        if self.p.ncc_min is not None and self.template is not None \
                and self.frame - self.template_frame <= self.p.template_max_age:
            center = Stabilizer.apply(Hinv, z_pred.reshape(1, 2))[0]
            radius = float(np.sqrt(np.linalg.eigvalsh(S).max() * tr.threshold))
            peak = ncc_peak(image, self.template, center, radius)
            if peak is not None and peak[1] >= self.p.ncc_min:
                pref = Stabilizer.apply(H, peak[0].reshape(1, 2))[0]
                if mahalanobis2(pref, z_pred, S)[0] <= tr.threshold:
                    return pref, peak[1], peak[0], "ncc"
        return None


def run_video(video: Path, scorer: BallScorer, variants: dict[str, GuidedParams]) -> list[dict]:
    cap = open_video(str(video))
    info = video_info(cap, str(video))
    pw, _ = processing_size(info.width, info.height, 640)
    ann = load_annotations(Path("data/annotations") / f"{video.stem}.csv", pw / info.width)
    det, stab, motion = BallDetector(), Stabilizer(), MotionCue()
    tracks = {k: GuidedTrack(info.fps, p) for k, p in variants.items()}
    logs = {k: [] for k in variants}
    empty = (np.zeros((0, 2)), np.zeros(0), np.zeros(0), np.zeros(0))
    try:
        for i, image in frames(cap, pw, 0, info.n_frames):
            H = stab.update(image).H
            motion.update(image, H)
            cands = det.detect(image).candidates
            strong = weak = empty
            if cands:
                xy = np.array([[c.x, c.y] for c in cands])
                mv = motion.scores(xy[:, 0], xy[:, 1], np.array([c.diameter for c in cands]))
                z = scorer.z(scorer.feature_matrix(cands, mv, to_lab(image), pw)) - scorer.threshold
                diam = np.array([c.diameter for c in cands])
                k = z >= 0
                strong = (xy[k], BallScorer.prob(z[k] + scorer.threshold), z[k], diam[k])
                weak = (xy[~k], BallScorer.prob(z[~k] + scorer.threshold), z[~k], diam[~k])
            for name, track in tracks.items():
                logs[name].append(track.step(image, H, strong, weak))
            if i % 600 == 0:
                print(video.stem, i, flush=True)
    finally:
        cap.release()
    rows = []
    out = Path("outputs/experiments/busca_guiada")
    out.mkdir(parents=True, exist_ok=True)
    for name, rows_log in logs.items():
        log = pd.DataFrame(rows_log)
        log.to_csv(out / f"{video.stem}_{name}.csv", index=False)
        r = evaluate_track(log, ann)
        m = ann.merge(log, on="frame")
        vis = m[m.visible == 1]
        on = np.hypot(vis.z_x - vis.gx, vis.z_y - vis.gy) <= 10
        local = vis.source.isin(["relaxado", "ncc"])
        inv = m[(m.visible == 0) & m.z_x.notna()]
        rows.append(dict(video=video.stem, variante=name,
                         estimativa_na_bola_pct=r["estimate_on_ball_pct"],
                         medicao_na_bola_pct=r["measurement_on_ball_pct"],
                         aceitas_bola_invisivel=r["accepted_while_invisible"],
                         medicoes_locais=int(log.source.isin(["relaxado", "ncc"]).sum()),
                         locais_na_bola=int((on & local).sum()),
                         locais_fora_da_bola=int((~on & local & vis.z_x.notna()).sum()),
                         locais_bola_invisivel=int(inv.source.isin(["relaxado", "ncc"]).sum())))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--scorer", default="data/models/ball_scorer_campo_lateral.json")
    ap.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=list(VARIANTS))
    args = ap.parse_args()
    rows = run_video(args.video, BallScorer.load(args.scorer), {k: VARIANTS[k] for k in args.variants})
    table = pd.DataFrame(rows)
    table.to_csv(Path("outputs/experiments/busca_guiada") / f"resultado_{args.video.stem}.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
