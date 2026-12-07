import numpy as np

from experiments.kick_blur import WINDOW, ScoreAfterKick, shape_index

EMPTY = np.empty((0, 2))


def warm_pipeline():
    pipeline = ScoreAfterKick(30)
    for frame in range(3):
        pipeline.kick.step(frame, np.array([[10., 20.]]), np.array([0.99]))
    for frame, x in [(3, 64.), (4, 86.)]:
        pipeline.kick.step(frame, np.array([[x, 20.]]), np.array([0.99]))
    return pipeline


def test_shape_only_admits_third_candidate_near_fast_hypothesis():
    kick = warm_pipeline().kick
    shapes = np.array([[70., 20.], [108., 20.]])
    assert shape_index(kick, 5, EMPTY, shapes) == 1
    assert shape_index(kick, 5, np.array([[108., 20.]]), shapes) is None
    assert shape_index(kick, 5, np.array([[10., 20.]]), shapes) is None
    assert shape_index(kick, 6, EMPTY, shapes) is None


def test_score_rescue_requires_new_gate_and_keeps_strong_measurement_priority():
    pipeline = warm_pipeline()
    _, restart, weak = pipeline.step(5, np.array([[108., 20.]]), np.array([0.99]), EMPTY, np.empty(0))
    assert restart and not weak
    step, restart, weak = pipeline.step(6, EMPTY, np.empty(0), np.array([[130., 20.], [300., 20.]]), np.array([0.4, 0.45]))
    assert weak and not restart
    np.testing.assert_allclose(step.z, [130., 20.])
    assert pipeline.kick.last_confirmed is None
    step, _, weak = pipeline.step(7, np.array([[152., 20.]]), np.array([0.9]), np.array([[151., 20.]]), np.array([0.4]))
    assert not weak
    np.testing.assert_allclose(step.z, [152., 20.])
    for frame in range(8, 5 + WINDOW + 1):
        pipeline.step(frame, np.array([[108. + 22 * (frame - 5), 20.]]), np.array([0.99]), EMPTY, np.empty(0))
    step, _, weak = pipeline.step(5 + WINDOW + 1, EMPTY, np.empty(0), np.array([[262., 20.]]), np.array([0.4]))
    assert not weak and step.z is None
