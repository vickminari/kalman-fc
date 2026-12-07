import numpy as np

from experiments.aerial_temporal import Hypothesis, MotionConfirmation, Observation, choose_aerial, predicted_gate
from src.tracker import BallTracker, TrackerParams


def test_confirmation_survives_one_missing_frame_and_rejects_stationary_blob():
    confirmer = MotionConfirmation()
    scores = np.array([0.5, 0.9])
    assert not confirmer.update(0, np.array([[10., 10.], [1., 1.]]), scores)
    assert not confirmer.update(1, np.empty((0, 2)), np.empty(0))
    assert not confirmer.update(2, np.array([[20., 10.], [1., 1.]]), scores)
    proposals = confirmer.update(3, np.array([[25., 10.], [1., 1.]]), scores)
    assert len(proposals) == 1
    np.testing.assert_allclose(proposals[0].last.xy, [25, 10])
    np.testing.assert_allclose(proposals[0].velocity, [5, 0])
    assert not confirmer.update(4, np.empty((0, 2)), np.empty(0))


def test_gate_preview_matches_actual_prediction_without_consuming_maneuver():
    tracker = BallTracker(TrackerParams(dark_damping=0.8))
    tracker.step([[15, 20]])
    tracker.kf.x[2:] = [100, 20]
    tracker.dark = 1
    tracker.boost = 1
    predicted, covariance = predicted_gate(tracker)
    assert tracker.boost == 1
    step = tracker.step([])
    np.testing.assert_allclose(predicted, step.z_pred)
    np.testing.assert_allclose(covariance, step.S)


def test_outside_gate_requires_recovery_and_original_sensor_keeps_priority():
    tracker = BallTracker()
    tracker.step([[10, 10]])
    path = Hypothesis(tuple(Observation(i, np.array([100. + 5 * i, 10.]), 1.) for i in range(3)))
    empty = np.empty((0, 2))
    assert choose_aerial(tracker, empty, [path], 'nenhum') == (None, False, 'ativa')
    tracker.dark = 2
    selected, restart, phase = choose_aerial(tracker, empty, [path], 'nenhum')
    assert selected is path and restart and phase == 'recuperacao'
    assert choose_aerial(tracker, np.array([[10., 10.]]), [path], 'todos') == (None, False, 'recuperacao')


def test_prior_can_change_aerial_ranking_and_is_controlled_separately_during_recovery():
    tracker = BallTracker()
    tracker.step([[10, 10]])
    tracker.kf.P = np.diag([1., 1., 0., 0.])
    near = Hypothesis(tuple(Observation(i, np.array([4. + 3 * i, 10.]), 0.85) for i in range(3)))
    far = Hypothesis(tuple(Observation(i, np.array([8. + 3 * i, 10.]), 1.) for i in range(3)))
    ground, hypotheses = np.empty((0, 2)), [far, near]
    assert choose_aerial(tracker, ground, hypotheses, 'nenhum')[0] is far
    assert choose_aerial(tracker, ground, hypotheses, 'ativa')[0] is near
    tracker.dark = 2
    assert choose_aerial(tracker, ground, hypotheses, 'ativa')[0] is far
    assert choose_aerial(tracker, ground, hypotheses, 'todos')[0] is near
