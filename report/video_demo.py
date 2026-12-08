"""Montagem automática do vídeo de demonstração (1–3 min) a partir das saídas do pipeline.

    python -m report.video_demo            # gera outputs/video_demo/kalman_fc_demo.mp4

Antes, gere os clipes usados (todos com os parâmetros padrão, salvo o indicado):

    M=data/models/ball_scorer_campo_lateral.json
    python -m src.main videos/campo_lateral.MOV --scorer $M --save-video --tag rev_campo_lateral
    python -m src.main videos/lateral_c.MOV     --scorer $M --save-video --tag rev_lateral_c
    python -m src.main videos/campo_lateral.MOV --scorer $M --start 100 --end 118 --max-dark 30 --save-video --tag demo_oclusao_d30
    python -m src.main videos/campo_lateral.MOV --scorer $M --start 100 --end 118 --max-dark 20 --save-video --tag demo_oclusao_d20
    python -m src.main videos/campo_lateral.MOV --scorer $M --no-field --start 14 --end 20 --sigma-a 300  --no-maneuver --save-video --tag demo_e2_sa300
    python -m src.main videos/campo_lateral.MOV --scorer $M --no-field --start 14 --end 20 --sigma-a 4000 --no-maneuver --save-video --tag demo_e2_sa4000
    python -m report.figuras passos

Roteiro (os quadros são índices do vídeo original):

    1. título;                                  6. a mesma oclusão com max_dark 30 × 20;
    2. vídeo original (campo_lateral);          7. E2: σa = 300 × 4000 no mesmo lance;
    3. passos do detector (figura);             8. outro vídeo (lateral_c, fora do treino);
    4. rastreamento com minimapa;               9. limitação: a bola no ar;
    5. oclusão proposital (câmera lenta);      10. resultados e créditos.

As legendas são desenhadas com o Pillow (que já vem com o matplotlib), porque o
cv2.putText não tem acentos. Sai em MPEG-4 (mp4v), que o OpenCV grava sem bibliotecas
extras; para subir no YouTube ou no SIGAA isso basta.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator

import cv2
import matplotlib
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720          # quadro do vídeo final
FPS = 30.0
BAR = 112                 # altura da faixa de legenda, embaixo
BG = (24, 24, 24)         # fundo (BGR)
OUT = Path("outputs/video_demo")
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"


# ---------------------------------------------------------------------------- texto
@lru_cache(maxsize=None)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Quebra o texto em linhas que cabem em `max_w` px."""
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            test = (cur + " " + word).strip()
            if font.getlength(test) <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


def draw_text(img: np.ndarray, text: str, box: tuple[int, int, int, int], size: int = 26,
              bold: bool = False, color=(255, 255, 255), align: str = "center") -> np.ndarray:
    """Escreve `text` centralizado verticalmente na caixa (x0, y0, x1, y1). Cor em RGB."""
    x0, y0, x1, y1 = box
    font = _font(size, bold)
    lines = _wrap(text, font, x1 - x0 - 20)
    step = int(size * 1.35)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(pil)
    y = y0 + ((y1 - y0) - step * len(lines)) // 2
    for ln in lines:
        w = font.getlength(ln)
        x = x0 + ((x1 - x0) - w) / 2 if align == "center" else x0 + 10
        d.text((x, y), ln, font=font, fill=color)
        y += step
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


# ---------------------------------------------------------------------------- quadros
def fit(img: np.ndarray, w: int, h: int) -> np.ndarray:
    """Redimensiona mantendo a proporção para caber em w×h."""
    s = min(w / img.shape[1], h / img.shape[0])
    return cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)), interpolation=cv2.INTER_AREA)


def compose(img: np.ndarray | None, caption: str = "", labels: tuple[str, ...] = ()) -> np.ndarray:
    """Quadro final: imagem centrada na área de cima e a legenda na faixa de baixo.

    Com `labels`, `img` é uma lista lado a lado já montada e cada metade ganha um rótulo.
    """
    out = np.full((H, W, 3), BG, np.uint8)
    top = 44 if labels else 0
    if img is not None:
        f = fit(img, W, H - BAR - top)
        y = top + (H - BAR - top - f.shape[0]) // 2
        x = (W - f.shape[1]) // 2
        out[y:y + f.shape[0], x:x + f.shape[1]] = f
    for i, lab in enumerate(labels):
        cw = W // len(labels)
        out = draw_text(out, lab, (i * cw, 0, (i + 1) * cw, top), 24, bold=True, color=(255, 200, 90))
    if caption:
        cv2.rectangle(out, (0, H - BAR), (W, H), (0, 0, 0), -1)
        out = draw_text(out, caption, (40, H - BAR, W - 40, H), 26)
    return out


def card(lines: list[tuple[str, int, bool]], seconds: float) -> Iterator[np.ndarray]:
    """Cartela de texto: lista de (texto, tamanho, negrito)."""
    img = np.full((H, W, 3), BG, np.uint8)
    total = sum(int(s * 1.35) + 18 for _, s, _ in lines)
    y = (H - total) // 2
    for text, size, bold in lines:
        h = int(size * 1.35) + 18
        img = draw_text(img, text, (60, y, W - 60, y + h), size, bold)
        y += h
    for _ in range(int(seconds * FPS)):
        yield img


# ---------------------------------------------------------------------------- clipes
class Clip:
    """Um `tracked.mp4` do pipeline e o seu `track.csv` (para saber o índice de cada quadro)."""

    def __init__(self, tag: str, crop_camera: bool = False):
        self.path = Path("outputs") / tag / "tracked.mp4"
        self.log = pd.read_csv(Path("outputs") / tag / "track.csv").set_index("frame")
        self.first = int(self.log.index[0])
        self.crop_camera = crop_camera       # só a parte da câmera (sem o minimapa)
        if not self.path.exists():
            raise SystemExit(f"falta {self.path}: veja os comandos no topo deste arquivo")

    def frames(self, f0: int, f1: int) -> Iterator[tuple[int, np.ndarray]]:
        """(índice no vídeo original, quadro) de f0 a f1 inclusive."""
        cap = cv2.VideoCapture(str(self.path))
        cap.set(cv2.CAP_PROP_POS_FRAMES, f0 - self.first)
        for idx in range(f0, f1 + 1):
            ok, img = cap.read()
            if not ok:
                break
            yield idx, (img[:, :640] if self.crop_camera else img)
        cap.release()

    def state(self, idx: int) -> tuple[str, int]:
        r = self.log.loc[idx]
        return str(r.state), int(r.dark)


def slow(frames: Iterable[np.ndarray], factor: int) -> Iterator[np.ndarray]:
    """Câmera lenta: repete cada quadro `factor` vezes."""
    for f in frames:
        for _ in range(factor):
            yield f


def hold(frame: np.ndarray, seconds: float) -> Iterator[np.ndarray]:
    for _ in range(int(seconds * FPS)):
        yield frame


def side_by_side(a: Clip, b: Clip, f0: int, f1: int) -> Iterator[tuple[int, np.ndarray]]:
    for (i, fa), (_, fb) in zip(a.frames(f0, f1), b.frames(f0, f1)):
        sep = np.full((fa.shape[0], 8, 3), BG, np.uint8)
        yield i, np.hstack([fa, sep, fb])


def timed(captions: list[tuple[float, str]], frames: Iterable[np.ndarray], **kw) -> Iterator[np.ndarray]:
    """Legenda que muda com o tempo: [(início em s, texto), ...]."""
    for k, f in enumerate(frames):
        t = k / FPS
        text = [c for s, c in captions if s <= t][-1]
        yield compose(f, text, **kw)


# ---------------------------------------------------------------------------- roteiro
def segments() -> Iterator[np.ndarray]:
    # 1. título
    yield from card([("Kalman FC", 54, True),
                     ("rastreamento da bola em um jogo de futebol com filtro de Kalman", 30, False),
                     ("Visão Computacional · UFPI · 2026.2", 24, False),
                     ("Gabriel Lopes Bastos  ·  José Victor Vieira de Oliveira", 24, False)], 4.5)

    # 2. vídeo original
    cap = cv2.VideoCapture("videos/campo_lateral.MOV")
    cap.set(cv2.CAP_PROP_POS_FRAMES, 2760)
    raw = []
    for _ in range(135):
        ok, f = cap.read()
        if ok:
            raw.append(cv2.resize(f, (1067, 600), interpolation=cv2.INTER_AREA))
    yield from timed([(0, "Vídeo gravado pela dupla: iPhone 15 na mão, à noite, sob refletores, "
                          "1080p a 30 quadros/s. A bola é branca e mede de 6 a 20 px.")], raw)

    # 3. passos do detector
    passos = cv2.imread("report/figs/passos.jpg")
    yield from timed([(0, "Detector (o sensor): máscara HSV da grama e borda do campo (a, b), "
                          "pixels brancos dentro do campo (c), morfologia e componentes conectados."),
                      (4.5, "Em (d), as 16 candidatas do HSV: o score (SVM linear) descarta as amarelas "
                            "e deixa duas, em azul. A cruz verde é a marcação manual.")],
                     hold(passos, 9.0))

    # 4. rastreamento com minimapa
    cl = Clip("rev_campo_lateral")
    yield from timed([(0, "Azul: medição aceita.   Vermelho: predição e região de busca.   "
                          "Laranja: estimativa do filtro e trajetória."),
                      (6, "A região de busca é a elipse d² ≤ 9,21 (χ² a 99%), calculada da covariância "
                          "prevista S = M P⁻ Mᵀ + Σm. Candidatas fora dela são descartadas."),
                      (12, "À direita, o campo virtual: a estimativa levada ao plano do campo pela "
                           "homografia, com a velocidade em km/h.")],
                     (f for _, f in cl.frames(2760, 3329)))

    # 5. oclusão proposital, em câmera lenta
    oc = Clip("demo_oclusao_d30")
    yield from timed([(0, "Oclusão proposital: um jogador passa na frente da bola (câmera lenta, 1/2).")],
                     slow((f for _, f in oc.frames(3330, 3369)), 2))
    for idx, f in oc.frames(3370, 3412):
        st, dark = oc.state(idx)
        if st == "NO_ESCURO":
            text = (f"No escuro há {dark} quadros: sem medição, o filtro só prediz, e a região de "
                    "busca cresce com a covariância.")
        elif idx >= 3403:
            text = ("A bola reaparece dentro da região de busca e a mesma trilha retoma a correção "
                    "(28 quadros só com a predição; max_dark = 30).")
        else:
            text = "A bola ainda é medida (azul) enquanto o jogador se aproxima. Câmera lenta (1/4)."
        frame = compose(f, text)
        yield from slow([frame], 4)
        if idx in (3388, 3403):                      # pausas nos momentos-chave
            yield from hold(frame, 1.5)

    # 6. a mesma oclusão com max_dark 30 × 20
    d30, d20 = Clip("demo_oclusao_d30", crop_camera=True), Clip("demo_oclusao_d20", crop_camera=True)
    labels = ("max_dark = 30", "max_dark = 20 (padrão)")
    for idx, f in side_by_side(d30, d20, 3388, 3410):
        if idx < 3395:
            text = "Lado a lado, o mesmo trecho com dois limites de quadros no escuro (câmera lenta, 1/4)."
        elif idx < 3403:
            text = ("Com 20 (à direita), a trilha é perdida no 21º quadro sem medição; "
                    "com 30, a predição continua.")
        else:
            text = ("Com 30, a mesma trilha retoma a correção em 3403; com 20, uma trilha nova "
                    "precisa de 3 medições e só é confirmada em 3405.")
        frame = compose(f, text, labels=labels)
        yield from slow([frame], 4)
        if idx in (3396, 3404):
            yield from hold(frame, 2.0)

    # 7. E2: o mesmo lance com σa = 300 e 4000
    t, n = Clip("demo_e2_sa300"), Clip("demo_e2_sa4000")
    frames = [f for _, f in side_by_side(t, n, 422, 598)]
    yield from timed([(0, "E2: o mesmo lance com dois valores de Σd (câmera lenta, 1/2)."),
                      (4, "Teimoso (elefante): confia no modelo, suaviza, mas a bola muda de direção, "
                          "sai da região de busca e é perdida (44% dos quadros na bola)."),
                      (8.5, "Nervoso (peixinho-dourado): confia na medição e acompanha a bola "
                            "(100% neste trecho), ao custo de mais tremor.")],
                     slow(frames, 2), labels=("σa = 300 px/s² (teimoso)", "σa = 4000 px/s² (nervoso)"))

    # 8. outro vídeo
    lc = Clip("rev_lateral_c")
    yield from timed([(0, "Outro vídeo, gravado em outro dia e não usado no treino do score "
                          "(lateral_c): o mesmo detector e o mesmo filtro, sem ajuste; "
                          "o minimapa usa a calibração deste vídeo.")],
                     (f for _, f in lc.frames(2670, 2969)))

    # 9. limitação
    frames = [f for _, f in lc.frames(3262, 3330)]
    yield from timed([(0, "Limitação: a bola no ar sai de cima da grama e o detector não a vê. "
                          "O filtro prediz por até 20 quadros e desiste (câmera lenta, 1/2).")],
                     slow(frames, 2))

    # 10. resultados e créditos
    yield from card([("Resultados (vídeos inteiros)", 34, True),
                     ("Estimativa na bola: 81,5% e 66,6% dos quadros (medição: 74,9% e 54,8%)", 25, False),
                     ("Cobertura de 95% dos quadros e tremor 22% menor que o da medição", 25, False),
                     ("Filtro implementado pela dupla, igual ao cv2.KalmanFilter a 10⁻⁹", 25, False),
                     ("42 quadros/s de ponta a ponta (640×360) num processador sem GPU", 25, False)], 7.0)
    yield from card([("Código, vídeos, marcações e relatório", 28, False),
                     ("github.com/vickminari/kalman-fc", 32, True)], 3.5)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "kalman_fc_demo.mp4"
    wr = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    n = 0
    for frame in segments():
        wr.write(frame)
        n += 1
    wr.release()
    print(f"{path}: {n} quadros, {n / FPS:.1f} s")


if __name__ == "__main__":
    main()
