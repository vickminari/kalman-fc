"""Testes do detector com uma cena sintética: parede branca em cima, grama embaixo."""
import cv2
import numpy as np

from src.detector import BallDetector


def make_scene(w=640, h=362, field_top=120):
    hsv = np.zeros((h, w, 3), np.uint8)
    hsv[:field_top] = (15, 25, 200)        # parede clara
    hsv[field_top:] = (38, 130, 110)       # grama
    rng = np.random.default_rng(0)
    noise = rng.integers(-8, 9, size=(h - field_top, w), dtype=np.int16)
    hsv[field_top:, :, 2] = np.clip(110 + noise, 0, 255).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def test_detects_white_ball_on_grass():
    img = make_scene()
    cv2.circle(img, (300, 250), 7, (235, 235, 235), -1)
    det = BallDetector().detect(img)
    assert det.best is not None
    assert abs(det.best.x - 300) < 2 and abs(det.best.y - 250) < 2
    assert 11 < det.best.diameter < 17


def test_ball_with_colored_details_is_one_candidate():
    img = make_scene()
    cv2.circle(img, (200, 300), 9, (235, 235, 235), -1)
    cv2.circle(img, (197, 298), 3, (40, 40, 200), -1)   # detalhe vermelho
    det = BallDetector().detect(img)
    near = [c for c in det.candidates if abs(c.x - 200) < 5 and abs(c.y - 300) < 5]
    assert len(near) == 1


def test_rejects_elongated_and_wall_blobs():
    img = make_scene()
    cv2.rectangle(img, (400, 200), (404, 240), (235, 235, 235), -1)  # "canela" alongada
    cv2.circle(img, (100, 60), 7, (250, 250, 250), -1)               # mancha na parede
    det = BallDetector().detect(img)
    assert det.candidates == []


def test_field_border_ignores_player_in_front():
    img = make_scene(field_top=120)
    cv2.rectangle(img, (300, 60), (340, 200), (60, 60, 60), -1)      # jogador escuro sobre a borda
    det = BallDetector().detect(img)
    assert abs(float(det.field_top[320]) - 120) <= 3


# ------------------------------------------------------------------ cor da bola (report 015)
def test_cool_fraction_counts_cool_hue_pixels_in_disc():
    from src.detector import cool_fraction
    hsv = np.zeros((40, 40, 3), np.uint8)
    hsv[..., 0], hsv[..., 2] = 15, 200            # matiz quente (pele)
    assert cool_fraction(hsv, 20, 20, 6) == 0.0
    hsv[..., 0] = 120                             # azul, mesmo com saturação baixa
    assert cool_fraction(hsv, 20, 20, 6) == 1.0
    hsv[:, :20, 0] = 15                           # metade esquerda quente
    assert 0.35 < cool_fraction(hsv, 20, 20, 6) < 0.65
    hsv[..., 2] = 30                              # escuro demais: não conta
    assert cool_fraction(hsv, 20, 20, 6) == 0.0


def test_detector_measures_cool_hue_of_bluish_ball_and_not_of_skin_blob():
    img = make_scene()
    cv2.circle(img, (200, 250), 8, (250, 232, 222), -1)    # branco azulado (BGR), como sob os refletores
    cv2.circle(img, (420, 250), 8, (200, 215, 240), -1)    # "pé": claro e alaranjado
    det = BallDetector().detect(img)
    ball = [c for c in det.candidates if abs(c.x - 200) < 3]
    skin = [c for c in det.candidates if abs(c.x - 420) < 3]
    assert ball and ball[0].cool > 0.8
    assert not skin or skin[0].cool < 0.1


def test_scorer_reads_cool_attribute():
    from src.detector import Candidate
    from src.scoring import BallScorer
    sc = BallScorer(features=["cool"], mean=[0.0], std=[1.0], weights=[0.0, 1.0], fill=[0.0],
                    threshold=0.0, size_prior=[0.0, 0.0], lss_template=[])
    cands = [Candidate(1, 1, 10, 3, 3, 1, 1, 1, cool=0.7), Candidate(1, 1, 10, 3, 3, 1, 1, 1)]
    X = sc.feature_matrix(cands, np.zeros(2), None, 640)
    assert np.allclose(X[:, 0], [0.7, 0.0])


def test_white_balance_gains_neutralize_tinted_white():
    """Um branco amarelado vira cinza: o canal azul ganha, o vermelho perde."""
    import cv2
    from src.detector import white_balance_gains
    img = np.full((40, 40, 3), (200, 215, 225), np.uint8)       # BGR: branco quente
    g = white_balance_gains(img, cv2.cvtColor(img, cv2.COLOR_BGR2HSV))
    assert g is not None and g[0] > 1 > g[2]
    out = img[0, 0] * g
    assert np.ptp(out) < 1.0                                       # canais iguais = cinza
    assert abs(out.mean() - img[0, 0].mean()) < 1.0                # brilho médio mantido


def test_white_balance_gains_need_reference_pixels():
    import cv2
    from src.detector import white_balance_gains
    grass = np.full((40, 40, 3), (40, 140, 60), np.uint8)
    assert white_balance_gains(grass, cv2.cvtColor(grass, cv2.COLOR_BGR2HSV)) is None


def test_grow_white_completes_shaded_half_only_near_strong_white():
    """A metade escura de um disco entra; uma mancha escura isolada, não."""
    from src.detector import DetectorParams
    img = np.zeros((120, 160, 3), np.uint8)
    img[:] = (40, 130, 60)                                   # grama (BGR), V ~130
    cv2.circle(img, (60, 60), 8, (215, 215, 215), -1)         # bola: metade clara...
    img[61:70, 50:71][np.hypot(*np.mgrid[61:70, 50:71] - np.array([[[60]], [[60]]])) <= 8] = (145, 145, 145)  # ...metade na sombra (V 145 < 160)
    cv2.circle(img, (130, 60), 5, (145, 145, 145), -1)        # mancha escura isolada
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    det = BallDetector(DetectorParams(white_grow_delta=25, white_grow_px=3))
    grass = det.grass_mask(hsv)
    strong = det.white_mask(hsv, grass)
    grown = det.grow_white(hsv, grass, strong)
    assert strong[63, 60] == 0 and grown[63, 60] == 255      # sombra a 2-3 px do branco forte entra
    assert grown[68, 60] == 0                                # além de white_grow_px, não
    assert grown[60, 130] == 0                               # mancha isolada continua fora
    assert (grown >= strong).all()                           # só acrescenta pixels


def test_merge_levels_keeps_roundest_per_object():
    from src.detector import Candidate, merge_levels
    crescent = Candidate(50, 50, 40, 10, 5, 0.50, 0.9, 0.9, 0.0)    # limiar alto: meia bola
    full = Candidate(50, 52, 110, 12, 12, 0.85, 0.9, 0.9, 0.0)      # limiar médio: bola inteira
    other = Candidate(120, 40, 60, 9, 9, 0.70, 0.9, 0.9, 0.0)       # outro objeto
    kept = merge_levels([crescent, full, other])
    assert kept == [full, other]


def test_multi_threshold_recovers_shaded_ball():
    """Bola com metade na sombra: com um limiar só, sai um crescente (ou nada); com vários, inteira."""
    from src.detector import DetectorParams
    img = make_scene()                                   # grama com V ~110
    yy, xx = np.mgrid[:img.shape[0], :img.shape[1]]
    disc = np.hypot(xx - 300, yy - 250) <= 7
    img[disc & (yy <= 250)] = (235, 235, 235)            # metade iluminada
    img[disc & (yy > 250)] = (130, 130, 130)             # metade na sombra: V 130 < 110 + 30
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    single = BallDetector(DetectorParams(white_v_offsets=())).detect(img).candidates
    multi = BallDetector(DetectorParams(white_v_offsets=(30, 10))).detect(img).candidates
    big = lambda cs: max((c.area for c in cs), default=0)
    assert big(multi) > 1.5 * big(single)
    near = [c for c in multi if abs(c.x - 300) < 3 and abs(c.y - 250) < 3]
    assert len(near) == 1 and 11 < near[0].diameter < 17


def test_cool_no_recorte_igual_ao_quadro_inteiro_balanceado():
    """O `cool` com balanço só no recorte (report 048) é igual ao do quadro inteiro balanceado."""
    import cv2
    from src.detector import BallDetector, DetectorParams, cool_fraction, white_balance_gains
    rng = np.random.default_rng(3)
    img = rng.integers(0, 256, (120, 160, 3), dtype=np.uint8)
    img[40:80, 40:120] = (235, 225, 215)                     # branco levemente azulado
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    gains = white_balance_gains(img, hsv)
    assert gains is not None
    full = cv2.cvtColor(np.clip(img * gains, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV)
    det = BallDetector(DetectorParams())
    for x, y, r in [(60.3, 55.7, 5.0), (2.0, 3.0, 4.0), (158.6, 118.2, 6.5), (100.0, 60.0, 1.0)]:
        expected = cool_fraction(full, x, y, r, det.p.cool_h, det.p.cool_v_min)
        assert det._cool((img, hsv, gains), x, y, r) == expected
