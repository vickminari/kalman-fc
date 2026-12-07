from copy import deepcopy

import numpy as np

from experiments.aerial_temporal import predicted_gate
from experiments.on_demand_gate import OnDemandGate
from src.tracker import BallTracker, TrackerParams


def stable_track(*, follow_covariance=False, max_gate=60):
    track = OnDemandGate(TrackerParams(max_gate_px=max_gate), follow_covariance=follow_covariance)
    for _ in range(track.p.confirm_hits):
        track.step(np.array([[100.0, 100.0]]))
    return track


def outside_normal_gate(track, factor):
    center, covariance = predicted_gate(track)
    radius = np.sqrt(covariance[0, 0] * track.threshold)
    return center + [factor * radius, 0]


def test_expanded_candidate_corrects_in_the_same_frame():
    track = stable_track()
    point = outside_normal_gate(track, 1.5)
    frame = track.frame
    result = track.step(point.reshape(1, 2))

    assert track.opened and result.frame == frame + 1 and not result.new_track
    np.testing.assert_allclose(result.z, point)
    assert result.z_pred[0] < result.x[0] < point[0]


def test_existing_normal_candidate_keeps_priority():
    track = stable_track()
    normal = [100.0, 100.0]
    outside = outside_normal_gate(track, 1.5)
    candidates = np.array([normal, outside])
    scores = np.array([.05, .99])
    expected = BallTracker.step(deepcopy(track), candidates, scores)
    result = track.step(candidates, scores)

    assert not track.opened
    np.testing.assert_equal(result.z, normal)
    np.testing.assert_allclose(result.x, expected.x)


def test_does_not_expand_without_candidate_inside_the_larger_gate():
    track = stable_track()
    point = outside_normal_gate(track, 2.1)
    result = track.step(point.reshape(1, 2))
    assert not track.opened and result.z is None


def test_covariance_based_opening_raises_the_cap_only_when_needed():
    uncapped = stable_track(follow_covariance=True)
    point = outside_normal_gate(uncapped, 1.25)
    assert uncapped.step(point.reshape(1, 2)).z is None

    capped = stable_track(follow_covariance=True, max_gate=2)
    point = outside_normal_gate(capped, 1.25)
    result = capped.step(point.reshape(1, 2))
    assert capped.opened and not result.new_track
    np.testing.assert_allclose(result.z, point)
