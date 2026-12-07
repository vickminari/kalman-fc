import numpy as np
import pandas as pd

from experiments.validate_new_video import score, to_current
from src.tracker import TrackState, TrackStep


def test_score_counts_hits_and_invisible_acceptances():
    ann = pd.DataFrame({"frame": [0, 1, 2, 3], "visible": [1, 1, 1, 0],
                        "gx": [10., 10., 10., np.nan], "gy": [5., 5., 5., np.nan]})
    log = pd.DataFrame({"frame": [0, 1, 2, 3],
                        "ref_zx": [12., np.nan, 40., 7.], "ref_zy": [5., np.nan, 5., 7.],
                        "ref_ex": [12., 15., 40., 7.], "ref_ey": [5., 5., 5., 7.]})
    r = score(log, ann, "ref")
    assert r["ball_visible"] == 3
    assert r["estimate_on_ball"] == 2           # 2 px e 5 px acertam; 30 px erra
    assert r["measurement_on_ball_pct"] == round(100 / 3, 1)
    assert r["accepted_while_invisible"] == 1


def test_to_current_applies_inverse_homography():
    H = np.array([[1, 0, 5], [0, 1, -2], [0, 0, 1]], float)  # atual -> referência
    step = TrackStep(frame=0, state=TrackState.TRACKING, n_candidates=1, z=np.array([25., 12.]),
                     z_index=0, x_pred=None, z_pred=None, S=None, x=np.array([15., 8., 0., 0.]),
                     P=np.eye(4), d2=None, dark=0)
    zx, zy, ex, ey = to_current(H, step)
    assert (zx, zy, ex, ey) == (20., 14., 10., 10.)
