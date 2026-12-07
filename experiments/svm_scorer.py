"""Score combinado por SVM linear, no lugar da regressão logística (report 046).

    python -m experiments.svm_scorer
    python -m experiments.svm_scorer --C 0.1 1 10 --threshold falsos

Desde 07/12 o SVM (C = 1, limiar "bolas") é o score padrão. Para regravá-lo:
    python -m experiments.svm_scorer && cp outputs/models_svm/ball_scorer_svm_C1_bolas.json data/models/ball_scorer_campo_lateral.json
Atenção: experiments.candidate_features regrava data/models/ball_scorer_campo_lateral.json
com a logística; depois dele, copie o resultado para ..._logistica.json e rode este script.

Usa exatamente os dados de treino do score atual: as candidatas HSV salvas por
experiments.candidate_features em outputs/experiments/<vídeo>/candidates.csv, com o
mesmo corte de treino (1ª metade dos quadros marcados), os mesmos 8 atributos, a
mesma padronização e o mesmo preenchimento de faltantes. Só muda o classificador.

O SVM linear acha w e b que separam bola (y = +1) de não bola (y = −1) com a maior
margem. Aqui usamos o L2-SVM (perda hinge ao quadrado), minimizado por L-BFGS:

    J(w, b) = ½‖w‖² + C · Σ_i c_i · max(0, 1 − y_i (w·x_i + b))²

c_i equilibra as classes (há muito mais falsos que bolas). O OpenCV 5 não traz mais o
cv2.ml, por isso a minimização é feita com scipy.

O SVM dá a distância à fronteira m = w·x + b, não uma probabilidade. A trilha usa a
probabilidade no custo de associação, então a margem é calibrada pelo método de Platt
(1999): p = 1 / (1 + e^(−(A·m + B))), com A e B ajustados no treino. Como A·m + B
continua linear em x, o modelo final cabe no mesmo formato do BallScorer (pesos e viés)
e o pipeline não muda.

Limiar (--threshold):
    - "bolas" (padrão, adotado em 07/12): a regra da logística, manter 95% das bolas do
      treino. No SVM ela dá um corte mais frouxo e deixa passar mais falsos (report 046);
    - "falsos": deixar passar a mesma fração de falsos do treino que a
      logística atual. Compara os dois classificadores no mesmo nível de falsos.

Salva um modelo por C em outputs/models_svm/ e imprime AUC e "melhor candidata é a
bola" na metade de teste, ao lado da logística atual.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from experiments.candidate_features import auc, logistic_fit
from src.scoring import BallScorer


def svm_fit(X: np.ndarray, y01: np.ndarray, C: float = 1.0) -> np.ndarray:
    """L2-SVM linear com classes balanceadas. Devolve [b, w1, ..., wn]. X já padronizado."""
    y = np.where(y01 > 0, 1.0, -1.0)
    n_pos, n_neg = (y > 0).sum(), (y < 0).sum()
    c = np.where(y > 0, len(y) / (2 * n_pos), len(y) / (2 * n_neg))   # peso por classe
    Xb = np.hstack([np.ones((len(X), 1)), X])

    def cost(wb: np.ndarray) -> tuple[float, np.ndarray]:
        slack = np.maximum(0.0, 1.0 - y * (Xb @ wb))      # quanto cada exemplo viola a margem
        reg = wb.copy()
        reg[0] = 0.0                                       # o viés não é regularizado
        J = 0.5 * reg @ reg + C * np.sum(c * slack ** 2)
        grad = reg - 2.0 * C * Xb.T @ (c * slack * y)
        return J, grad

    res = minimize(cost, np.zeros(Xb.shape[1]), jac=True, method="L-BFGS-B")
    return res.x


def platt(margin: np.ndarray, y01: np.ndarray) -> tuple[float, float]:
    """Calibração de Platt: ajusta A, B de p = sigmoide(A·m + B) no treino."""
    w = logistic_fit(margin.reshape(-1, 1), y01.astype(float), l2=0.0)
    return float(w[1]), float(w[0])


def best_is_ball(df: pd.DataFrame, col: str, n_visible: int) -> float:
    best = df.loc[df.groupby("frame")[col].idxmax()]
    return round(100 * int(best.label.sum()) / max(n_visible, 1), 1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidates", default="outputs/experiments/campo_lateral/candidates.csv")
    ap.add_argument("--base", default="data/models/ball_scorer_campo_lateral_logistica.json",
                    help="modelo logístico (dá atributos, padronização, prior e molde)")
    ap.add_argument("--C", type=float, nargs="+", default=[1.0])
    ap.add_argument("--threshold", choices=["falsos", "bolas"], default="bolas")
    ap.add_argument("--out", type=Path, default=Path("outputs/models_svm"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    base = BallScorer.load(args.base)
    df = pd.read_csv(args.candidates)
    g = df[df.detector == "hsv"].copy()
    X = g[base.features].copy()
    X["motion"] = np.log1p(X.motion)
    X = X.fillna(pd.Series(base.fill, index=base.features))
    Z = ((X - np.asarray(base.mean)) / np.asarray(base.std)).values
    tr = g.train.values
    y = g.label.values
    te = ~tr
    n_vis_test = g[te & (g.label == 1)].frame.nunique()   # quadros de teste com a bola entre as candidatas
    print(f"treino: {tr.sum()} candidatas ({y[tr].sum()} bolas); teste: {te.sum()} ({y[te].sum()} bolas)")

    g["logistica"] = base.z(X.values)
    # fração dos falsos do treino que passam no limiar da logística
    false_pass = float((g.logistica[tr & (y == 0)] >= base.threshold).mean())
    rows = [dict(modelo="logistica (atual)", auc_teste=round(auc(g.logistica[te & (y == 1)].values,
                                                                 g.logistica[te & (y == 0)].values), 4),
                 melhor_e_bola_teste=best_is_ball(g[te], "logistica", n_vis_test),
                 limiar=round(base.threshold, 3),
                 bolas_treino_mantidas_pct=round(100 * float((g.logistica[tr & (y == 1)] >= base.threshold).mean()), 1))]
    for C in args.C:
        wb = svm_fit(Z[tr], y[tr], C)
        margin = np.hstack([np.ones((len(Z), 1)), Z]) @ wb
        A, B = platt(margin[tr], y[tr])
        weights = A * wb
        weights[0] += B                                   # z = A·(b + w·x) + B, ainda linear
        g["svm"] = np.hstack([np.ones((len(Z), 1)), Z]) @ weights
        if args.threshold == "bolas":
            thr = float(np.quantile(g.svm[tr & (y == 1)], 0.05))
        else:
            thr = float(np.quantile(g.svm[tr & (y == 0)], 1.0 - false_pass))
        model = replace(base, weights=[float(v) for v in weights], threshold=thr,
                        trained_on=f"{base.trained_on} | L2-SVM linear C={C} + Platt (report 046)")
        path = args.out / f"ball_scorer_svm_C{C:g}_{args.threshold}.json"
        model.save(path)
        rows.append(dict(modelo=f"svm C={C:g}",
                         auc_teste=round(auc(g.svm[te & (y == 1)].values, g.svm[te & (y == 0)].values), 4),
                         melhor_e_bola_teste=best_is_ball(g[te], "svm", n_vis_test),
                         limiar=round(thr, 3),
                         bolas_treino_mantidas_pct=round(100 * float((g.svm[tr & (y == 1)] >= thr).mean()), 1)))
        print(f"C={C:g}: pesos {np.round(weights, 3).tolist()} -> {path}")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
