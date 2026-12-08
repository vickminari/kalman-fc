"""Arquivo de marcos da ferramenta de marcação (tools/mark_landmarks.py)."""
import json

import numpy as np
import pytest

from src.field import LandmarkSet
from tools.mark_landmarks import load_points, magnifier, parse_world, save_points


def test_parse_world():
    assert parse_world("5 0 h") == [5.0, 0.0, "h"]
    assert parse_world("0, -, 0") == [0.0, None, 0.0]
    with pytest.raises(ValueError):
        parse_world("1 2")


def test_lista_inicial_vem_do_modelo_sem_pixels_e_salva_so_os_marcados(tmp_path):
    template = tmp_path / "modelo_landmarks.json"
    template.write_text(json.dumps({
        "video": "modelo", "frame": 0, "image_size": [1920, 1080], "calibration": {"fit_f": True},
        "points": [{"name": "a", "xy": [1, 2], "world": [8.0, 0.0, 0.0]},
                   {"name": "b", "xy": [3, 4], "world": [0.0, None, 0.0]}]}), encoding="utf-8")
    path = tmp_path / "novo_landmarks.json"
    pts, rest = load_points(path, template, "novo", (1920, 1080))
    assert [p["xy"] for p in pts] == [None, None]          # pixels do modelo não valem no vídeo novo
    assert rest["calibration"] == {"fit_f": True} and rest["video"] == "novo"

    pts[1]["xy"] = [100.0, 200.0]
    save_points(path, pts, rest)
    lm = LandmarkSet.load(path)                            # o formato que tools.calibrate_field lê
    assert [p.name for p in lm.points] == ["b"] and lm.points[0].world == [0.0, None, 0.0]
    d = json.loads(path.read_text(encoding="utf-8"))
    assert d["pending_points"] == [{"name": "a", "world": [8.0, 0.0, 0.0]}]
    assert d["calibration"] == {"fit_f": True}

    pts2, _ = load_points(path, template, "novo", (1920, 1080))   # reabre com o pendente de volta
    assert {p["name"]: p["xy"] for p in pts2} == {"b": [100.0, 200.0], "a": None}


def test_lupa_tem_a_cruz_no_ponto_mesmo_na_borda():
    img = np.zeros((50, 60, 3), np.uint8)
    img[0, 0] = 255
    big = magnifier(img, 0, 0, half=5, zoom=3)
    assert big.shape[:2] == (33, 33)
    assert (big[15, 15] == 255).all()                      # o pixel (0, 0) fica no centro
    assert (big[0, 0] == 0).all()                          # fora da imagem: borda preta
