from copy import deepcopy

import cv2
import numpy as np

from experiments.aerial_temporal import predicted_gate
from experiments.hierarchical_recovery import ColorTemplates, HierarchicalRecovery
from src.detector import BallDetector
from src.tracker import BallTracker


EMPTY = np.empty((0, 2))
NONE = (EMPTY, np.empty(0))


def pair(xy):
    return np.array([xy]), np.array([.8])


def reference_track():
    tracker = BallTracker()
    for _ in range(3):
        tracker.step(np.array([[100.0, 100.0]]))
    return tracker


def test_expanded_search_confirms_appearance_and_yields_when_reference_measures():
    tracker = reference_track()
    staged = HierarchicalRecovery(tracker.p, hsv=True)
    first = tracker.step(EMPTY)
    radius = np.sqrt(np.linalg.eigvalsh(first.S).max() * tracker.threshold)
    candidate = pair([100 + 1.25 * radius, 100])
    outcome, reason = staged.step(first.frame, first, (candidate, NONE), lambda: NONE, lambda *_: True)
    assert outcome is first and reason == "aguardando_elipse_ampla"
    assert staged.aux is None

    second = tracker.step(EMPTY)
    outcome, reason = staged.step(second.frame, second, (candidate, NONE), lambda: NONE, lambda *_: True)
    assert outcome is not second and reason == "elipse_ampla"
    np.testing.assert_equal(outcome.z, candidate[0][0])

    measured = tracker.step(np.array([[100.0, 100.0]]))

    def forbidden(*_):
        raise AssertionError("A recuperação não deve ser consultada com medição normal")

    assert staged.step(measured.frame, measured, (candidate, NONE), forbidden, forbidden) == (measured, "normal")
    assert staged.aux is None


def test_weak_candidate_needs_a_small_gate_and_color_agreement():
    tracker = reference_track()
    staged = HierarchicalRecovery(tracker.p, hsv=True, weak=True)
    step = tracker.step(EMPTY)
    inside = pair([100, 100])
    assert staged.step(step.frame, step, (NONE, inside), lambda: NONE, lambda *_: False) == (step, "sem_proposta")
    radius = np.sqrt(np.linalg.eigvalsh(step.S).max() * tracker.threshold)
    too_far = pair([100 + .8 * radius, 100])
    assert staged.step(step.frame, step, (NONE, too_far), lambda: NONE, lambda *_: True) == (step, "sem_proposta")
    assert staged.step(step.frame, step, (NONE, inside), lambda: NONE, lambda *_: True) == (step, "aguardando_forma_perto")


def test_color_bank_matches_white_with_blue_but_rejects_green():
    ball = np.array([[.6, 0, 0, .4, 0]])
    templates = ColorTemplates(ball, ball)
    hsv = np.full((9, 9, 3), [50, 160, 140], dtype=np.uint8)
    assert not templates.matches(hsv, np.array([4, 4]), (3,))
    np.testing.assert_allclose(templates.similarity(ball), [1])


def test_shared_segmentation_separates_large_components():
    image = np.full((360, 640, 3), (10, 115, 10), dtype=np.uint8)
    cv2.circle(image, (100, 100), 8, (255, 255, 255), -1)
    cv2.circle(image, (250, 200), 20, (255, 255, 255), -1)
    detector = BallDetector()
    ordinary = detector.detect(image)
    with_reserve = detector.detect(image, reserve_area_max=3600)
    assert ordinary.candidates == with_reserve.candidates
    assert len(with_reserve.candidates) == len(with_reserve.reserve_candidates) == 1
    candidate = with_reserve.reserve_candidates[0]
    assert 900 < candidate.area <= 3600
    assert (candidate.x, candidate.y) == (250, 200)


def test_confirmed_candidate_corrects_existing_kalman_in_auxiliary_track():
    tracker = reference_track()
    staged = HierarchicalRecovery(tracker.p, hsv=False, correct_existing=True)
    first = tracker.step(EMPTY)
    candidate = pair([110.0, 100.0])
    result, _ = staged.step(first.frame, first, (candidate, NONE), lambda: NONE, None,
                            reference_tracker=tracker)
    assert result is first
    assert staged.aux is not tracker and staged.aux.kf is not tracker.kf

    expected = deepcopy(tracker).step(*candidate, gate_scale=2)
    second = tracker.step(EMPTY)
    result, _ = staged.step(second.frame, second, (candidate, NONE), lambda: NONE, None,
                            reference_tracker=tracker)
    np.testing.assert_allclose(result.x, expected.x)
    np.testing.assert_allclose(result.P, expected.P)
    assert 100 < result.x[0] < result.z[0]
    assert tracker.kf.x[0] == 100


def test_scaling_gate_accepts_more_positions_without_changing_a_regular_update():
    tracker = reference_track()
    prediction, covariance = predicted_gate(tracker)
    radius = np.sqrt(np.linalg.eigvalsh(covariance).max() * tracker.threshold)
    outside = pair(prediction + [1.5 * radius, 0])
    assert deepcopy(tracker).step(*outside).z is None
    assert deepcopy(tracker).step(*outside, gate_scale=2).z is not None

    inside = pair(prediction + [1, 0])
    regular = deepcopy(tracker).step(*inside)
    expanded = tracker.step(*inside, gate_scale=2)
    np.testing.assert_allclose(regular.x, expanded.x)
    np.testing.assert_allclose(regular.P, expanded.P)
