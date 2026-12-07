from types import SimpleNamespace

import cv2
import numpy as np
import pandas as pd

from src.evaluation import load_annotations
from tools import analyze_video, annotate


def test_missing_only_skips_existing_labels_and_protects_them(tmp_path, monkeypatch):
    path = tmp_path / "labels.csv"
    labels = annotate.Annotations(path, fps=30)
    labels.set(0, 20, 30)
    labels.set_invisible(2)
    labels.set(4, 40, 50)

    cap = SimpleNamespace(release=lambda: None)
    info = SimpleNamespace(path="video.MOV", width=640, height=360, fps=30, n_frames=6)
    visited = []
    callbacks = {}

    def get_frame(_, index):
        visited.append(index)
        return np.zeros((360, 640, 3), dtype=np.uint8)

    def set_callback(_, on_mouse):
        callbacks["mouse"] = on_mouse

    actions = iter([
        (cv2.EVENT_LBUTTONDOWN, -1),
        (None, ord("a")),
        (cv2.EVENT_LBUTTONDOWN, -1),
        (cv2.EVENT_RBUTTONDOWN, -1),
        (None, ord("x")),
        (None, 27),
    ])

    def wait_key(_):
        event, key = next(actions)
        if event is not None:
            callbacks["mouse"](event, 200, 200, 0, None)
        return key

    monkeypatch.setattr("sys.argv", ["annotate", "video.MOV", "--missing-only", "--out", str(path)])
    monkeypatch.setattr(annotate, "open_video", lambda _: cap)
    monkeypatch.setattr(annotate, "video_info", lambda *_: info)
    monkeypatch.setattr(annotate.FrameCache, "get", get_frame)
    monkeypatch.setattr(cv2, "setMouseCallback", set_callback)
    monkeypatch.setattr(cv2, "waitKeyEx", wait_key)
    monkeypatch.setattr(cv2, "getWindowProperty", lambda *_: 1)
    for name in ("namedWindow", "imshow", "destroyAllWindows"):
        monkeypatch.setattr(cv2, name, lambda *args: None)

    annotate.main()

    saved = annotate.Annotations(path, fps=30).data
    assert visited == [1, 3, 2, 3, 5, 5]
    assert sorted(saved) == list(range(6))
    assert saved[0] == (20, 30, 1)
    assert saved[4] == (40, 50, 1)
    assert [saved[i][2] for i in range(6)] == [1, 1, 0, 0, 1, -1]
    assert np.isnan(saved[5][:2]).all()
    assert load_annotations(path, scale=1).frame.tolist() == [0, 1, 2, 3, 4]


def test_next_unmarked_includes_last_frame(tmp_path):
    labels = annotate.Annotations(tmp_path / "labels.csv", fps=30)
    labels.set_invisible(0)
    assert labels.next_unmarked(0, 1) == 1
    labels.set(1, 20, 30)
    assert labels.next_unmarked(0, 1) is None


def test_ambiguous_label_is_not_a_false_detection(tmp_path):
    labels = annotate.Annotations(tmp_path / "labels.csv", fps=30)
    labels.set(0, 20, 30)
    labels.set_invisible(1)
    labels.set_ambiguous(2)
    frames = pd.DataFrame({"frame": [0, 1, 2]})
    candidates = pd.DataFrame({"frame": [0, 2], "x": [10, 10], "y": [15, 15], "score": [1, 1]})

    result = analyze_video.evaluate(candidates, frames, labels.path, scale=0.5, radius=10)

    assert result["annotated_frames"] == 2
    assert result["recall_pct"] == 100.0
    assert result["false_candidates_per_frame"] == 0.0
