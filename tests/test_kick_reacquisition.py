import numpy as np

from experiments.kick_reacquisition import KickTracker
from src.tracker import TrackerParams, TrackState


def tracker_on_ball(support):
    tracker = KickTracker(TrackerParams(), support)
    for frame in range(3):
        step, restart = tracker.step(frame, np.array([[10., 20.]]), np.array([0.99]))
        assert not restart
    assert step.state == TrackState.TRACKING
    return tracker


def test_kick_requires_repeated_candidates_before_starting_with_new_velocity():
    tracker = tracker_on_ball(3)
    for frame, x in [(3, 72.), (4, 58.)]:
        step, restart = tracker.step(frame, np.array([[x, 20.]]), np.array([0.99]))
        assert not restart
        assert step.z is None
    step, restart = tracker.step(5, np.array([[44., 20.]]), np.array([0.99]))
    assert restart and step.state == TrackState.TRACKING
    np.testing.assert_allclose(step.x, [44., 20., -420., 0.])
    step, restart = tracker.step(6, np.array([[30., 20.]]), np.array([0.99]))
    assert not restart and step.z is not None


def test_inside_gate_has_priority_and_discards_pending_restart():
    tracker = tracker_on_ball(2)
    _, restart = tracker.step(3, np.array([[72., 20.]]), np.array([0.99]))
    assert not restart
    step, restart = tracker.step(4, np.array([[58., 20.], [10., 20.]]), np.array([0.99, 0.5]))
    assert not restart and step.z_index == 1
    step, restart = tracker.step(5, np.array([[44., 20.]]), np.array([0.99]))
    assert not restart and step.z is None


def test_two_candidate_restart_keeps_track_tentative_until_next_acceptance():
    tracker = tracker_on_ball(2)
    tracker.step(3, np.array([[72., 20.]]), np.array([0.99]))
    step, restart = tracker.step(4, np.array([[58., 20.]]), np.array([0.99]))
    assert restart and step.state == TrackState.TENTATIVE
    step, restart = tracker.step(5, np.array([[44., 20.]]), np.array([0.99]))
    assert not restart and step.state == TrackState.TRACKING
