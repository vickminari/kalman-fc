from types import SimpleNamespace

import numpy as np

from experiments.segmentation_ablation import VARIANTS, ball_hits


def test_ball_hits_only_for_visible_ball_within_radius():
    xy = np.array([[10., 10.], [25., 10.], [100., 100.]])
    visible = SimpleNamespace(visible=1, gx=12., gy=10.)
    assert ball_hits(xy, visible).tolist() == [True, False, False]
    assert not ball_hits(xy, SimpleNamespace(visible=0, gx=np.nan, gy=np.nan)).any()
    assert not ball_hits(xy, None).any()


def test_variants_change_only_segmentation():
    base = VARIANTS["base"]
    for name, p in VARIANTS.items():
        changed = {k for k in vars(base) if getattr(p, k) != getattr(base, k)}
        assert changed <= {"white_v_offset", "white_grow_delta", "white_grow_px", "white_v_offsets"}, name
