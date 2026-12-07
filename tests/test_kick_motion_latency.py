import numpy as np

from experiments.aerial_ablation import AerialDetector, Appearance
from experiments.kick_blur import WINDOW
from experiments.kick_motion_latency import StreamingTrack


def test_shadow_starts_from_confirmed_restart_and_expires_without_changing_reference():
    model = Appearance(np.zeros(1), np.ones(1), np.zeros(2), threshold=0, color=False)
    tracking = StreamingTrack(30, model, 'sob_demanda')
    image = np.zeros((80, 300, 3), np.uint8)
    H = np.eye(3)
    empty = (np.empty((0, 2)), np.empty(0))
    blobs = AerialDetector()

    def step(frame, x):
        return tracking.step(frame, H, image, ((np.array([[x, 20.]]), np.array([0.99])), empty,
                                                lambda: empty, blobs))

    for i, point in enumerate([10., 10., 10., 64., 86.]):
        step(i, point)
        assert tracking.shadow is None
    accepted, is_blob = step(5, 108.)
    assert not is_blob and accepted.new_track
    assert tracking.shadow is not None and tracking.fork_frame == 5
    main = tracking.main.pipeline.kick.tracker.kf
    copied = tracking.shadow.pipeline.kick.tracker.kf
    assert not np.shares_memory(main.x, copied.x)
    np.testing.assert_allclose(main.x, copied.x)
    for i in range(6, 5 + WINDOW + 1):
        accepted, is_blob = step(i, 108 + (i - 5) * 22)
        assert not is_blob and accepted.z is not None
    step(5 + WINDOW + 1, 108 + (WINDOW + 1) * 22)
    assert tracking.shadow is None and tracking.fork_frame is None
    assert tracking.shadow_frames == WINDOW
