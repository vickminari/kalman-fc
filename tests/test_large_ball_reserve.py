import numpy as np

from experiments.large_ball_reserve import LargeBallReserve
from src.tracker import BallTracker


EMPTY = np.empty((0, 2))
BALL = np.array([[102.0, 100.0]])


def proposal(points):
    return lambda: (points, np.ones(len(points)))


def tracked_ball():
    tracker = BallTracker()
    for _ in range(tracker.p.confirm_hits):
        tracker.step(np.array([[100.0, 100.0]]))
    return tracker


def test_reserve_confirms_two_consecutive_candidates_and_preserves_reference():
    tracker = tracked_ball()
    reserve = LargeBallReserve(2)
    result, reason = reserve.prepare(tracker, EMPTY, proposal(BALL))
    assert result is None and reason == "aguardando"
    first_miss = tracker.step(EMPTY)
    assert reserve.publish(first_miss, result) is first_miss

    state_before = tracker.kf.x.copy()
    result, reason = reserve.prepare(tracker, EMPTY, proposal(BALL))
    assert reason == "reserva"
    np.testing.assert_equal(result.z, BALL[0])
    np.testing.assert_equal(tracker.kf.x, state_before)
    assert reserve.publish(tracker.step(EMPTY), result) is result

    measurement = tracker.step(BALL)
    assert reserve.publish(measurement, result) is measurement
    assert reserve.shadow is None and reserve.hits == 0


def test_reserve_does_not_search_with_normal_measurement_or_inactive_track():
    reserve = LargeBallReserve(2)

    def unexpected_search():
        raise AssertionError("A busca não deveria ser executada")

    assert reserve.prepare(tracked_ball(), BALL, unexpected_search) == (None, "normal")
    assert reserve.prepare(BallTracker(), EMPTY, unexpected_search) == (None, "sem_trilha_confirmada")


def test_outside_gate_breaks_confirmation():
    tracker = tracked_ball()
    reserve = LargeBallReserve(2)
    assert reserve.prepare(tracker, EMPTY, proposal(BALL)) == (None, "aguardando")
    tracker.step(EMPTY)
    far = np.array([[400.0, 280.0]])
    assert reserve.prepare(tracker, EMPTY, proposal(far)) == (None, "fora_do_gate")
    tracker.step(EMPTY)
    assert reserve.prepare(tracker, EMPTY, proposal(BALL)) == (None, "aguardando")
