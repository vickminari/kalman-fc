import cv2
import numpy as np
import pandas as pd

from experiments.aerial_ablation import AerialDetector, Appearance
from experiments.kick_blur import ScoreAfterKick
from experiments.kick_motion import Variant, fallback_gate, protect_reference, region, select_blob


def test_motion_roi_uses_current_image_coordinates_with_camera_motion():
    detector = AerialDetector()
    field = np.full((100, 140, 3), 45, np.uint8)
    for i in range(10):
        image = field.copy()
        cv2.rectangle(image, (60, 30), (68, 60), (190, 190, 190), -1)
        if i == 9:
            cv2.circle(image, (90, 44), 6, (235, 235, 235), -1)
        camera = np.array([[1., 0., i], [0., 1., 0.], [0., 0., 1.]])
        shifted = cv2.warpPerspective(image, camera, (140, 100), borderMode=cv2.BORDER_REPLICATE)
        detector.push(shifted, np.linalg.inv(camera))
    candidates, _ = detector.propose((60, 15, 120, 75))
    assert len(candidates.xy) == 1
    np.testing.assert_allclose(candidates.xy[0], [99, 44], atol=0.5)


def test_blob_ranking_keeps_gate_and_prior_can_change_the_choice():
    points = np.array([[2., 0.], [0., 0.], [4., 0.]])
    score = np.array([0.8, 0.7, 0.99])
    gate = (np.zeros(2), np.eye(2))
    assert select_blob(points, score, gate, 9.21, False) == (0, 2)
    assert select_blob(points, score, gate, 9.21, True) == (1, 2)
    assert select_blob(points, score, gate, 9.21, False, min_score=0.9) == (None, 0)
    assert region(np.eye(3), gate, 9.21, (100, 140, 3)) == (0, 0, 23, 23)


def test_pending_blob_fallback_never_replaces_standard_measurement():
    pipeline = ScoreAfterKick(30)
    tracker = pipeline.kick.tracker
    tracker.step(np.array([[50., 30.]]))
    empty = np.empty((0, 2))
    assert fallback_gate(pipeline, 5, empty, empty) is None
    pipeline.restart_frame = 4
    assert fallback_gate(pipeline, 5, empty, empty) is not None
    assert fallback_gate(pipeline, 5, empty, np.array([[50., 30.]])) is None
    assert fallback_gate(pipeline, 5, np.array([[50., 30.]]), empty) is None
    assert fallback_gate(pipeline, 11, empty, empty) is None


def test_continuous_blob_fallback_stops_after_a_gap():
    model = Appearance(np.zeros(1), np.ones(1), np.zeros(2), threshold=0, color=False)
    variant = Variant(30, model, continuous=True)
    variant.pipeline.kick.tracker.step([[50., 30.]])
    variant.pipeline.restart_frame = 3
    variant.last_measurement = 4
    empty = np.empty((0, 2))
    assert variant.open_gate(5, empty, empty) is not None
    assert variant.open_gate(6, empty, empty) is None


def test_protected_blob_does_not_override_current_measurement_or_following_prediction():
    columns = ['z_x', 'z_y', 'est_x', 'est_y', 'state', 'blob_measurement']
    ref = pd.DataFrame([(1, 1, 1, 1, 'RASTREANDO', False),
                        (np.nan, np.nan, 2, 2, 'NO_ESCURO', False),
                        (np.nan, np.nan, 3, 3, 'NO_ESCURO', False)], columns=columns)
    shadow = pd.DataFrame([(40, 40, 40, 40, 'RASTREANDO', True),
                           (42, 42, 42, 42, 'RASTREANDO', True),
                           (np.nan, np.nan, 44, 44, 'NO_ESCURO', False)], columns=columns)
    result = protect_reference(ref, shadow)
    assert result.est_x.tolist() == [1, 42, 3]
    assert result.blob_measurement.tolist() == [False, True, False]
