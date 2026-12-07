import cv2
import numpy as np

from experiments.aerial_ablation import AerialDetector, AerialTracker, color_histogram
from src.tracker import TrackerParams


def test_histogram_treats_two_ends_of_hue_as_red_and_white_as_achromatic():
    hsv = np.array([[0, 0, 180], [110, 30, 170], [1, 180, 180], [179, 180, 180],
                    [50, 180, 100], [105, 180, 110], [30, 90, 180]], dtype=np.uint8)
    expected = np.array([2, 2, 1, 1, 1]) / len(hsv)
    np.testing.assert_allclose(color_histogram(hsv), expected)


def test_motion_proposes_ball_over_wall_after_compensating_camera():
    detector = AerialDetector()
    scene = np.full((360, 640, 3), 65, np.uint8)
    scene[180:] = (10, 120, 30)
    cv2.rectangle(scene, (330, 64), (353, 83), (200, 200, 200), -1)
    for i in range(10):
        view = scene.copy()
        if i == 9:
            cv2.circle(view, (100, 90), 8, (220, 220, 220), -1)
        camera = np.array([[1., 0., float(i)], [0., 1., 0.], [0., 0., 1.]])
        frame = cv2.warpPerspective(view, camera, (640, 360), borderMode=cv2.BORDER_REPLICATE)
        proposals, _, _ = detector.detect(frame, np.linalg.inv(camera))
    assert len(proposals.xy) == 1
    np.testing.assert_allclose(proposals.xy[0], [109, 90], atol=0.5)


def test_association_preserves_ground_priority_and_uses_prior_only_inside_gate():
    positions = np.array([[2, 0], [0, 0], [10, 0]], float)
    scores = np.array([0.9, 0.6, 0.99])
    for use_prior, expected in [(False, 0), (True, 1)]:
        tracker = AerialTracker(TrackerParams(), use_prior)
        assert tracker._associate(positions, scores, np.zeros(2), np.eye(2))[0] == expected
        tracker.ground_count = 1
        assert tracker._associate(positions, scores, np.zeros(2), np.eye(2))[0] == 0
        assert tracker._associate(positions[-1:], scores[-1:], np.zeros(2), np.eye(2))[0] is None
