import numpy as np

from experiments.guided_search import GuidedParams, GuidedTrack, ncc_peak, predicted_gate
from src.tracker import BallTracker, TrackerParams


def _scene(cx, cy):
    """Grama com textura e uma bola branca com estampa escura em (cx, cy)."""
    rng = np.random.default_rng(0)
    img = np.clip(rng.normal((40, 130, 60), 8, (120, 160, 3)), 0, 255).astype(np.uint8)
    yy, xx = np.mgrid[:120, :160]
    ball = np.hypot(xx - cx, yy - cy) <= 6
    img[ball] = (220, 220, 220)
    img[ball & (xx < cx) & (yy < cy)] = (40, 40, 160)
    return img


def test_ncc_peak_finds_ball_inside_window():
    tmpl = _scene(50, 50)[43:58, 43:58].copy()
    img = _scene(90, 70)
    pos, score = ncc_peak(img, tmpl, np.array([85., 66.]), radius=12)
    assert np.hypot(*(pos - (90, 70))) <= 1 and score > 0.8
    # fora da janela a bola não é encontrada
    _, far = ncc_peak(img, tmpl, np.array([30., 30.]), radius=8)
    assert far < 0.8


def test_predicted_gate_does_not_change_track():
    tr = BallTracker(TrackerParams())
    for k in range(5):
        tr.step(np.array([[10. + 3 * k, 20.]]))
    x_before, P_before = tr.kf.x.copy(), tr.kf.P.copy()
    z_pred, S = predicted_gate(tr)
    assert np.allclose(tr.kf.x, x_before) and np.allclose(tr.kf.P, P_before)
    assert np.allclose(z_pred, [25., 20.], atol=1.0)
    assert np.sqrt(np.linalg.eigvalsh(S).max() * tr.threshold) <= tr.p.max_gate_px + 1e-6


def test_guided_track_keeps_ball_when_detector_misses():
    """Detector acha a bola 4 quadros; depois some. A NCC continua medindo a bola."""
    g = GuidedTrack(30.0, GuidedParams(ncc_min=0.7))
    H = np.eye(3)
    empty = (np.zeros((0, 2)), np.zeros(0), np.zeros(0), np.zeros(0))
    for k in range(10):
        x = 40. + 2 * k
        img = _scene(x, 60)
        strong = (np.array([[x, 60.]]), np.array([0.9]), np.array([2.]), np.array([12.])) if k < 4 else empty
        row = g.step(img, H, strong, empty)
    assert row["source"] == "ncc" and abs(row["z_x"] - 58) <= 1.5


def test_local_run_limit_stops_sustaining_track():
    """Com max_local_run = 2, só duas medições locais seguidas; depois a trilha fica no escuro."""
    g = GuidedTrack(30.0, GuidedParams(ncc_min=0.7, max_local_run=2))
    H = np.eye(3)
    empty = (np.zeros((0, 2)), np.zeros(0), np.zeros(0), np.zeros(0))
    sources = []
    for k in range(9):
        x = 40. + 2 * k
        strong = (np.array([[x, 60.]]), np.array([0.9]), np.array([2.]), np.array([12.])) if k < 4 else empty
        sources.append(g.step(_scene(x, 60), H, strong, empty)["source"])
    assert sources[4:6] == ["ncc", "ncc"] and sources[6:] == ["", "", ""]
