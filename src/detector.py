"""Detector da bola (o "sensor" do filtro de Kalman).

Versão 0 — só aparência, sem subtração de fundo. A bola é branca com detalhes
coloridos e quase sempre rasteira, então ela aparece como uma mancha branca, compacta
e cercada de grama:

1. máscara da grama no HSV;
2. região do campo: para cada coluna, a primeira linha (de cima para baixo) em que a
   grama domina; uma abertura morfológica 1D tira os jogadores que tampam a borda;
3. máscara "branca" (saturação baixa, valor alto) dentro do campo;
4. fechamento (preenche os detalhes coloridos da bola) e abertura (tira ruído);
5. componentes conectados filtrados por área, circularidade e razão de aspecto;
6. fração de grama no anel em volta da mancha (descarta rodapé, rede do gol e
   manchas grudadas em jogadores).

Limitações conhecidas: pés e canelas claros, folhas/papéis brancos no gramado e a base
da rede do gol também viram candidatos. Quem escolhe a bola entre eles é o gating
do filtro de Kalman.

A subtração de fundo (MOG2) fica desligada por padrão porque os vídeos de teste foram
gravados com a câmera se movendo; ela só faz sentido com a câmera fixa.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class DetectorParams:
    # grama (OpenCV: H em 0..180)
    grass_h: tuple[int, int] = (25, 60)
    grass_s_min: int = 50
    grass_v_min: int = 30
    # borda do campo
    field_density: float = 0.6       # fração de grama na janela vertical para considerar "campo"
    field_window: int = 9            # altura da janela vertical (px na resolução de referência)
    field_smooth: int = 121          # janela da abertura 1D que tira jogadores da borda (colunas)
    field_margin: int = 0            # px acima da borda que ainda contam como campo
    # pixels "brancos" da bola — limiares adaptativos, relativos à grama do quadro:
    #   S < min(white_s_max, white_s_ratio · S_mediana_grama)
    #   V > max(white_v_min, V_mediana_grama + white_v_offset)
    # (a exposição muda entre vídeos e ao longo do vídeo; grama clara não pode virar "branco")
    white_s_max: int = 70
    white_s_ratio: float = 0.5
    white_v_min: int = 120
    white_v_offset: int = 30
    # Crescimento do branco por histerese (report 042). A metade da bola na sombra fica
    # abaixo do limiar de V e a máscara vira um crescente. Pixels com V até
    # `white_grow_delta` abaixo do limiar entram, mas só se estiverem a até `white_grow_px`
    # (px a 640) de um pixel branco "forte". 0 desliga.
    white_grow_delta: int = 0
    white_grow_px: float = 3.0
    # Vários limiares de V (report 045). Com um limiar só, a bola sai cortada (limiar alto:
    # só a parte iluminada) ou fundida com o pé (limiar baixo). Com `white_v_offsets`, a
    # segmentação roda uma vez por offset (V mín. = V da grama + offset). Candidatas de
    # níveis diferentes no mesmo lugar são o mesmo objeto, e fica a MAIS REDONDA (ideia do
    # MSER: a região "boa" é a que tem a forma certa em algum limiar). Vazio = só
    # `white_v_offset`, o comportamento anterior a 06/12.
    # Padrão desde 06/12 (report 045, configuração A): 4 níveis.
    white_v_offsets: tuple[int, ...] = (40, 30, 20, 10)
    # forma (área em px² na resolução de referência de 640 px de largura)
    area_min: float = 8.0
    area_max: float = 900.0
    circularity_min: float = 0.40
    aspect_max: float = 2.0
    close_size: int = 5              # fechamento que preenche os detalhes coloridos da bola
    # aparência
    whiteness_min: float = 0.5       # fração de pixels brancos dentro da mancha
    ring_grass_min: float = 0.50     # fração de grama no anel em volta da mancha
    ring_width: float = 0.6          # largura do anel, em raios da mancha (mín. 2 px)
    reference_width: int = 640
    # cor da bola (report 015): fração de pixels de matiz "fria" no disco do candidato.
    # Sob os refletores o branco da bola puxa para o azul e a estampa é azul; pele, calção,
    # parede e grama ficam em matizes quentes. Não filtra: vira atributo do score combinado.
    cool_h: tuple[int, int] = (85, 150)
    cool_v_min: int = 60
    # Revisão de 06/12 (report 040): o branco da bola tem saturação ~10, então a matiz dele
    # é só o "tom" do branco e muda de uma gravação para outra (azulado num vídeo, amarelado
    # no outro). Antes de medir o `cool`, um balanço de branco por quadro (white_balance_gains)
    # deixa os brancos da cena (parede, rede, linhas) cinza neutro. A máscara de branco e
    # o resto do detector continuam usando o quadro original.
    cool_white_balance: bool = True
    wb_s_max: int = 40               # pixel de referência: quase sem saturação...
    wb_v_min: int = 150              # ...e claro
    # subtração de fundo (só com câmera fixa)
    use_mog2: bool = False


@dataclass
class Candidate:
    x: float
    y: float
    area: float
    w: int
    h: int
    circularity: float
    whiteness: float
    ring_grass: float
    cool: float = 0.0            # fração de matiz fria no disco (cor da bola; report 015)

    @property
    def score(self) -> float:
        return self.circularity * self.whiteness * self.ring_grass

    @property
    def diameter(self) -> float:
        return 2.0 * np.sqrt(self.area / np.pi)


@dataclass
class Detection:
    candidates: list[Candidate]
    masks: dict[str, np.ndarray] = field(default_factory=dict)
    field_top: np.ndarray | None = None  # linha da borda do campo por coluna

    @property
    def best(self) -> Candidate | None:
        return max(self.candidates, key=lambda c: c.score) if self.candidates else None


class BallDetector:
    def __init__(self, params: DetectorParams | None = None):
        self.p = params or DetectorParams()
        self._mog2 = None
        if self.p.use_mog2:
            self._mog2 = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25,
                                                            detectShadows=True)

    # ------------------------------------------------------------------ máscaras
    def grass_mask(self, hsv: np.ndarray) -> np.ndarray:
        p = self.p
        lo = np.array([p.grass_h[0], p.grass_s_min, p.grass_v_min], np.uint8)
        hi = np.array([p.grass_h[1], 255, 255], np.uint8)
        return cv2.inRange(hsv, lo, hi)

    def field_mask(self, grass: np.ndarray, scale: float) -> tuple[np.ndarray, np.ndarray]:
        """Região do campo a partir da borda superior da grama em cada coluna."""
        p = self.p
        h, w = grass.shape
        win = max(3, int(round(p.field_window * scale)))
        dens = cv2.blur((grass > 0).astype(np.float32), (1, win))
        is_field = dens >= p.field_density
        has = is_field.any(axis=0)
        top = np.where(has, is_field.argmax(axis=0), h).astype(np.float32)
        # jogadores na frente da borda "empurram" a borda para baixo (picos em y);
        # a abertura morfológica 1D (mín. seguido de máx.) remove picos mais estreitos que
        # a janela e preserva bordas inclinadas.
        k = max(3, int(round(p.field_smooth * scale)) | 1)
        top = _median_1d(top, 5)
        top = _max_1d(_min_1d(top, k), k)
        top = np.clip(top - p.field_margin * scale, 0, h)
        rows = np.arange(h, dtype=np.float32)[:, None]
        mask = (rows >= top[None, :]).astype(np.uint8) * 255
        return mask, top

    @staticmethod
    def grass_stats(hsv: np.ndarray, grass: np.ndarray) -> tuple[float, float] | None:
        """Medianas de S e V da grama deste quadro (None se houver pouca grama)."""
        g = hsv[::4, ::4][grass[::4, ::4] > 0]  # amostra esparsa basta para a mediana
        if len(g) < 100:
            return None
        return float(np.median(g[:, 1])), float(np.median(g[:, 2]))

    def white_thresholds(self, hsv: np.ndarray, grass: np.ndarray,
                         v_offset: int | None = None,
                         stats: tuple[float, float] | None | bool = False) -> tuple[int, int]:
        """(S máx., V mín.) dos pixels brancos, relativos à grama deste quadro.

        `v_offset` substitui `white_v_offset` (usado pelos vários limiares, report 045).
        `stats`: medianas da grama já calculadas (`grass_stats`). O `detect` calcula uma vez
        por quadro e reusa nos vários limiares, porque a grama é a mesma (desempenho).
        """
        p = self.p
        off = p.white_v_offset if v_offset is None else v_offset
        if stats is False:
            stats = self.grass_stats(hsv, grass)
        if stats is None:
            return p.white_s_max, p.white_v_min
        s_med, v_med = stats
        s_max = int(min(p.white_s_max, p.white_s_ratio * s_med))
        v_min = int(min(250, max(p.white_v_min, v_med + off)))
        return s_max, v_min

    def white_mask(self, hsv: np.ndarray, grass: np.ndarray | None = None,
                   v_offset: int | None = None,
                   stats: tuple[float, float] | None | bool = False) -> np.ndarray:
        p = self.p
        s_max, v_min = (p.white_s_max, p.white_v_min) if grass is None \
            else self.white_thresholds(hsv, grass, v_offset, stats)
        lo = np.array([0, 0, v_min], np.uint8)
        hi = np.array([180, s_max, 255], np.uint8)
        return cv2.inRange(hsv, lo, hi)

    def grow_white(self, hsv: np.ndarray, grass: np.ndarray, white: np.ndarray,
                   scale: float = 1.0) -> np.ndarray:
        """Histerese: completa a máscara forte com pixels um pouco mais escuros vizinhos a ela.

        Limiar fraco = limiar forte de V menos `white_grow_delta` (mesmo S máx.). O pixel
        fraco só entra se estiver a até `white_grow_px` de um pixel forte, para completar a
        bola sem espalhar o branco pela grama clara.
        """
        p = self.p
        s_max, v_min = self.white_thresholds(hsv, grass)
        weak = cv2.inRange(hsv, np.array([0, 0, max(0, v_min - p.white_grow_delta)], np.uint8),
                           np.array([180, s_max, 255], np.uint8))
        r = max(1, int(round(p.white_grow_px * scale)))
        near = cv2.dilate(white, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
        return cv2.bitwise_or(white, cv2.bitwise_and(weak, near))

    def _components(self, white: np.ndarray, fmask: np.ndarray, grass: np.ndarray,
                    cool_src: tuple, fg: np.ndarray | None, scale: float,
                    max_area: float) -> tuple[list["Candidate"], np.ndarray]:
        """Máscara de branco -> candidatas: campo, morfologia, componentes e filtros de forma.

        Devolve as candidatas e a máscara final de candidatas.
        """
        p = self.p
        h, w = white.shape[:2]
        area_scale = scale * scale
        cand = cv2.bitwise_and(white, fmask)
        if fg is not None:
            cand = cv2.bitwise_and(cand, fg)
        # fechamento preenche os detalhes coloridos da bola; abertura tira ruído da grama
        kc = max(3, int(round(p.close_size * scale)) | 1)
        cand = cv2.morphologyEx(cand, cv2.MORPH_CLOSE,
                                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kc, kc)))
        cand = cv2.morphologyEx(cand, cv2.MORPH_OPEN,
                                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))

        n, labels, stats, cents = cv2.connectedComponentsWithStats(cand, connectivity=8)
        out: list[Candidate] = []
        for i in range(1, n):
            x0, y0, bw, bh, area = stats[i]
            if not (p.area_min * area_scale <= area <= max_area):
                continue
            aspect = max(bw, bh) / max(1, min(bw, bh))
            if aspect > p.aspect_max:
                continue
            r = max(bw, bh) / 2.0
            circ = float(area / (np.pi * r * r)) if r > 0 else 0.0
            if circ < p.circularity_min:
                continue

            blob = labels[y0:y0 + bh, x0:x0 + bw] == i
            whiteness = float(np.count_nonzero(white[y0:y0 + bh, x0:x0 + bw][blob])) / float(area)
            if whiteness < p.whiteness_min:
                continue

            # anel em volta da mancha: precisa ser majoritariamente grama
            m = max(2, int(round(p.ring_width * r)))
            ya, yb = max(0, y0 - m), min(h, y0 + bh + m)
            xa, xb = max(0, x0 - m), min(w, x0 + bw + m)
            ring = labels[ya:yb, xa:xb] != i
            ring_grass = float(np.count_nonzero(grass[ya:yb, xa:xb][ring])) / max(1, np.count_nonzero(ring))
            if ring_grass < p.ring_grass_min:
                continue

            cx, cy = cents[i]
            cool = self._cool(cool_src, cx, cy, np.sqrt(area / np.pi))
            candidate = Candidate(float(cx), float(cy), float(area), int(bw), int(bh),
                                  min(circ, 1.0), whiteness, ring_grass, cool)
            out.append(candidate)
        return out, cand

    def _cool(self, cool_src: tuple, x: float, y: float, r: float) -> float:
        """`cool` da candidata, com o balanço de branco aplicado só no recorte em volta dela.

        Recorta a mesma janela que `cool_fraction` usaria no quadro inteiro, aplica os
        ganhos e converte para HSV só ali. Como o balanço e a conversão são pixel a pixel,
        o resultado é idêntico ao de balancear o quadro inteiro.
        """
        p = self.p
        frame_bgr, hsv, gains = cool_src
        if gains is None:
            return cool_fraction(hsv, x, y, r, p.cool_h, p.cool_v_min)
        R = int(np.ceil(max(float(r), 2.0))) + 1
        xi, yi = int(round(x)), int(round(y))
        H, W = hsv.shape[:2]
        x0, x1, y0, y1 = max(xi - R, 0), min(xi + R + 1, W), max(yi - R, 0), min(yi + R + 1, H)
        if x1 <= x0 or y1 <= y0:
            return 0.0
        crop = np.clip(frame_bgr[y0:y1, x0:x1] * gains, 0, 255).astype(np.uint8)
        return cool_fraction(cv2.cvtColor(crop, cv2.COLOR_BGR2HSV), x - x0, y - y0, r,
                             p.cool_h, p.cool_v_min)

    # ------------------------------------------------------------------ detecção
    def detect(self, frame_bgr: np.ndarray, keep_masks: bool = False) -> Detection:
        p = self.p
        h, w = frame_bgr.shape[:2]
        scale = w / p.reference_width
        max_area = p.area_max * scale * scale

        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        grass = self.grass_mask(hsv)
        fmask, top = self.field_mask(grass, scale)
        # Atributo de cor com o branco da cena neutralizado (report 040). Os ganhos são do
        # quadro inteiro, mas o balanço só é aplicado no recorte de cada candidata (_cool):
        # dá o mesmo resultado e evita converter o quadro todo (desempenho, report 048).
        gains = None
        if p.cool_white_balance:
            gains = white_balance_gains(frame_bgr, hsv, p.wb_s_max, p.wb_v_min)
        cool_src = (frame_bgr, hsv, gains)
        stats = self.grass_stats(hsv, grass)         # uma vez por quadro, para todos os níveis
        fg = None
        if self._mog2 is not None:
            fg = self._mog2.apply(frame_bgr)
            fg = np.where(fg == 255, 255, 0).astype(np.uint8)  # descarta sombras (127)

        levels = p.white_v_offsets or (p.white_v_offset,)
        pool: list[Candidate] = []
        white = cand = None
        for off in levels:
            w_k = self.white_mask(hsv, grass, off, stats)
            if p.white_grow_delta > 0:
                w_k = self.grow_white(hsv, grass, w_k, scale)
            c_k, m_k = self._components(w_k, fmask, grass, cool_src, fg, scale, max_area)
            pool += c_k
            if white is None:                        # máscaras guardadas: as do 1º nível
                white, cand = w_k, m_k
        if len(levels) > 1:
            pool = merge_levels(pool)

        masks = {}
        if keep_masks:
            masks = {"grass": grass, "field": fmask, "white": white, "candidates": cand}
        return Detection(pool, masks, top)


def merge_levels(pool: list["Candidate"]) -> list["Candidate"]:
    """Junta as candidatas dos vários limiares: no mesmo lugar, fica a mais redonda.

    Duas candidatas são o mesmo objeto se o centro de uma cai dentro do raio da outra.
    Ordem de preferência: circularidade (desempate: maior área, a bola mais inteira).
    """
    order = sorted(pool, key=lambda c: (c.circularity, c.area), reverse=True)
    kept: list[Candidate] = []
    for c in order:
        r = np.sqrt(c.area / np.pi)
        if all(np.hypot(c.x - k.x, c.y - k.y) > max(r, np.sqrt(k.area / np.pi)) for k in kept):
            kept.append(c)
    return kept


def white_balance_gains(bgr: np.ndarray, hsv: np.ndarray, s_max: int = 40,
                        v_min: int = 150) -> np.ndarray | None:
    """Ganho por canal (B, G, R) que deixa cinza a mediana dos brancos da cena.

    Referência: pixels com S < s_max e V >= v_min (parede, rede, linhas, a própria bola).
    Ganho = média dos três canais / canal, então o brilho médio não muda.
    Devolve None se houver poucos pixels de referência (< 0,5% do quadro).
    """
    ref = (hsv[..., 1] < s_max) & (hsv[..., 2] >= v_min)
    if ref.sum() < 0.005 * ref.size:
        return None
    med = np.median(bgr[ref].astype(np.float32), axis=0)
    return (med.mean() / np.maximum(med, 1.0)).astype(np.float32)


def cool_fraction(hsv: np.ndarray, x: float, y: float, r: float,
                  h_range: tuple[int, int] = (85, 150), v_min: int = 60) -> float:
    """Fração dos pixels do disco (centro x, y; raio r, mín. 2 px) com matiz entre
    h_range (ciano/azul/violeta no OpenCV, H em 0..180) e brilho ≥ v_min, com qualquer
    saturação. É o atributo `cool` do candidato (report 015)."""
    r = max(float(r), 2.0)
    R = int(np.ceil(r)) + 1
    xi, yi = int(round(x)), int(round(y))
    H, W = hsv.shape[:2]
    x0, x1, y0, y1 = max(xi - R, 0), min(xi + R + 1, W), max(yi - R, 0), min(yi + R + 1, H)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    yy, xx = np.mgrid[y0:y1, x0:x1]
    disc = np.hypot(xx - x, yy - y) <= r
    if not disc.any():
        return 0.0
    crop = hsv[y0:y1, x0:x1][disc]
    ok = (crop[:, 0] >= h_range[0]) & (crop[:, 0] <= h_range[1]) & (crop[:, 2] >= v_min)
    return float(ok.mean())


def _window(x: np.ndarray, k: int) -> np.ndarray:
    pad = k // 2
    return np.lib.stride_tricks.sliding_window_view(np.pad(x, pad, mode="edge"), k)


def _median_1d(x: np.ndarray, k: int) -> np.ndarray:
    return np.median(_window(x, k), axis=1).astype(np.float32)


def _min_1d(x: np.ndarray, k: int) -> np.ndarray:
    return _window(x, k).min(axis=1).astype(np.float32)


def _max_1d(x: np.ndarray, k: int) -> np.ndarray:
    return _window(x, k).max(axis=1).astype(np.float32)


def draw_candidates(img: np.ndarray, det: Detection, color_best=(255, 0, 0),
                    color_other=(200, 200, 200), field_color=(0, 255, 255)) -> np.ndarray:
    """Sobrepõe borda do campo e candidatos (melhor em azul, como a medição na aula)."""
    out = img.copy()
    if det.field_top is not None:
        pts = np.stack([np.arange(len(det.field_top)), det.field_top], axis=1).astype(np.int32)
        cv2.polylines(out, [pts], False, field_color, 1)
    best = det.best
    for c in det.candidates:
        col = color_best if c is best else color_other
        r = max(4, int(c.diameter / 2) + 3)
        cv2.circle(out, (int(round(c.x)), int(round(c.y))), r, col, 1 if c is not best else 2)
    return out
