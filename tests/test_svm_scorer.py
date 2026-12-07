"""SVM linear e calibração de Platt do score combinado (report 046)."""
import numpy as np

from experiments.svm_scorer import platt, svm_fit


def _two_clouds(n_pos=50, n_neg=500, seed=0):
    rng = np.random.default_rng(seed)
    pos = rng.normal([2.0, 0.0], 0.5, (n_pos, 2))
    neg = rng.normal([-2.0, 0.0], 0.5, (n_neg, 2))
    X = np.vstack([pos, neg])
    y = np.r_[np.ones(n_pos), np.zeros(n_neg)]
    return X, y


def test_svm_separa_nuvens_desbalanceadas():
    X, y = _two_clouds()
    wb = svm_fit(X, y, C=1.0)
    m = np.hstack([np.ones((len(X), 1)), X]) @ wb
    assert ((m > 0) == (y > 0)).mean() > 0.99
    # a fronteira separa pelo 1º eixo, que é o que distingue as classes
    assert abs(wb[1]) > 5 * abs(wb[2])


def test_platt_da_probabilidade_crescente_com_a_margem():
    X, y = _two_clouds(seed=1)
    wb = svm_fit(X, y, C=1.0)
    m = np.hstack([np.ones((len(X), 1)), X]) @ wb
    A, B = platt(m, y)
    assert A > 0                       # mais margem -> mais probabilidade de ser a bola
    p = 1 / (1 + np.exp(-(A * m + B)))
    assert p[y == 1].mean() > 0.8 and p[y == 0].mean() < 0.2
