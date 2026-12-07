import numpy as np
import pandas as pd

from experiments.aerial_guard import anchored_support, recent_confirmation, select_output


def test_aerial_fills_gap_without_overwriting_estimate_or_mutating_reference():
    base = pd.DataFrame({'z_x': [np.nan] * 3, 'z_y': [np.nan] * 3,
                         'est_x': [5., np.nan, np.nan], 'est_y': [6., np.nan, np.nan],
                         'state': ['NO_ESCURO', 'BUSCANDO', 'BUSCANDO']})
    air = pd.DataFrame({'z_x': [10., 20., 30.], 'z_y': [11., 21., 31.],
                        'state': ['RASTREANDO'] * 3, 'air_measurement': [True, True, False]})
    result = select_output(base, air, base.est_x.isna())
    np.testing.assert_allclose(result.est_x, [5., 20., np.nan], equal_nan=True)
    assert result.air_measurement.tolist() == [False, True, False]
    assert pd.isna(base.est_x.iloc[1])


def test_recent_confirmation_expires_and_ignores_tentative_measurements():
    base = pd.DataFrame({'frame': [0, 1, 2, 3, 4, 5],
                         'state': ['BUSCANDO', 'RASTREANDO', 'NO_ESCURO', 'TENTATIVA', 'BUSCANDO', 'RASTREANDO'],
                         'z_x': [np.nan, 10, np.nan, 20, np.nan, 25]})
    assert recent_confirmation(base, max_age=2).tolist() == [False, True, True, True, False, True]


def test_geometric_anchor_requires_three_consistent_observations():
    base = pd.DataFrame({'state': ['RASTREANDO', 'NO_ESCURO', 'NO_ESCURO', 'NO_ESCURO'],
                         'z_x': [20., np.nan, np.nan, np.nan], 'z_y': [10., np.nan, np.nan, np.nan]})
    for i in range(3):
        for j in range(3):
            base[f'h{i}{j}'] = float(i == j)
    air = pd.DataFrame({'air_measurement': [False, True, True, True],
                        'z_x': [np.nan, 25., 30., 35.], 'z_y': [np.nan, 10., 10., 10.]})
    assert anchored_support(base, air).tolist() == [False, False, False, True]
    air['z_y'] += 100
    assert not anchored_support(base, air).any()
