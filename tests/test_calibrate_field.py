"""Opções da sobreposição do campo usadas na figura do relatório (report.figuras minimapa)."""
import numpy as np

from src.field import Calibration, LandmarkSet
from tools.calibrate_field import draw_overlay


def _dados():
    calib = Calibration.load("data/calib/lateral_c_field.json")
    lm = LandmarkSet.load("data/calib/lateral_c_landmarks.json")
    img = np.zeros((calib.image_size[1], calib.image_size[0], 3), np.uint8)
    return img, calib, lm


def test_sem_info_nao_escreve_a_linha_de_parametros():
    img, calib, lm = _dados()
    com = draw_overlay(img, calib, lm)
    sem = draw_overlay(img, calib, lm, info=False)
    # a linha de texto fica no canto superior esquerdo; o resto do desenho é igual
    assert (com != sem).any()
    assert (com[60:] == sem[60:]).all()


def test_lw_engrossa_as_linhas():
    img, calib, lm = _dados()
    fino = draw_overlay(img, calib, lm, info=False)
    grosso = draw_overlay(img, calib, lm, info=False, lw=3)
    assert (grosso.any(axis=2)).sum() > 2 * (fino.any(axis=2)).sum()
