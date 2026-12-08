"""Funções de montagem do vídeo de demonstração (report/video_demo.py), sem precisar de vídeo."""
import numpy as np

from report.video_demo import BAR, H, W, _font, _wrap, card, compose, fit, slow


def test_fit_keeps_aspect_and_fits():
    img = np.zeros((360, 1100, 3), np.uint8)
    f = fit(img, W, H - BAR)
    assert f.shape[1] <= W and f.shape[0] <= H - BAR
    assert abs(f.shape[1] / f.shape[0] - 1100 / 360) < 0.02


def test_compose_has_final_size_and_caption_bar():
    out = compose(np.full((360, 640, 3), 200, np.uint8), "Região de busca: d² ≤ 9,21",
                  labels=("σa = 300", "σa = 4000"))
    assert out.shape == (H, W, 3)
    bar = out[H - BAR:]
    assert bar.max() > 200            # o texto branco foi desenhado na faixa preta


def test_wrap_breaks_long_text():
    font = _font(26)
    lines = _wrap("palavra " * 60, font, 600)
    assert len(lines) > 1
    assert all(font.getlength(ln) <= 600 for ln in lines)


def test_slow_and_card_lengths():
    assert len(list(slow([np.zeros((2, 2, 3))] * 3, 4))) == 12
    assert len(list(card([("título", 30, True)], 1.0))) == 30
