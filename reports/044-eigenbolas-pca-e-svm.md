# 044 — Eigenbolas (PCA), DFFS e SVM linear para separar a bola dos falsos

**Data:** 06/12/2026

## Contexto

O [043](043-deteccao-guiada-pelo-kalman.md) concluiu que o limite está no detector global: na geração (a bola entre as candidatas em 64–70% dos quadros visíveis) e na separação bola × pé. O score combinado atual é uma regressão logística ([007](007-candidatos-falsos-e-detectores.md)), que não faz parte do conteúdo da disciplina. Entre as técnicas vistas em aula estão PCA, SVM, k-means, eigenfaces e covariância. A pergunta era se um classificador de aparência com essas técnicas separa melhor a bola dos falsos.

## Decisão

**Os classificadores de aparência não melhoram a separação de forma relevante.** Não entram no pipeline nesta rodada.

- **Eigenbolas sozinhas** (DFFS, a distância ao espaço dos componentes principais dos recortes de bola): muito piores que o score atual.
- **SVM linear só com aparência** (projeção no PCA + DFFS): pior que o score atual.
- **SVM linear com aparência + o logit do score atual:** fica no nível do score. Ganha 2–4 pontos no `lateral_c` com 0,025 falsos por quadro e perde até 4 no `campo_lateral`.

Os recortes têm 16×16 px, tirados de bolas que medem 9–15 px a 640. Há pouca informação de aparência além da que os atributos atuais já usam (cor, forma, LSS).

## Método

Scripts no scratchpad da sessão, fora do repositório.

- Recorte 16 × 16 de cada candidata HSV (lado = 2 × diâmetro, mín. 12 px), de 1 em cada 2 quadros marcados, nos dois vídeos (25 mil candidatas). Positivos extras: recortes nas marcações da bola.
- Cada recorte normalizado como em eigenfaces: média 0 e norma 1, para tirar a iluminação. Em cinza (256 valores) ou nos 3 canais (768).
- **Eigenbolas:** PCA (SVD) só dos recortes de bola, com k = 10 ou 25 componentes. DFFS = ‖x − μ‖² − ‖projeção‖².
- **SVM linear:** L2-SVM (hinge ao quadrado + ‖w‖²/2C, C = 1), com as classes balanceadas por peso, minimizado por L-BFGS (`scipy`). O OpenCV 5 não traz mais o módulo `cv2.ml`. Entradas: projeção no PCA de todas as candidatas, DFFS e, numa variante, o logit do score atual.
- **Métrica:** % dos quadros com a bola visível em que a candidata da bola fica acima do limiar, com o limiar escolhido para dar 0,025 / 0,05 / 0,1 falsos por quadro.

## Evidência

Melhor resultado de cada família. A tabela completa (cinza × cor, k = 10 × 25) está no log da sessão.

**Treino só na 1ª metade do `campo_lateral`:**

| Método | CL teste: 0,025 | CL teste: 0,05 | CL teste: 0,1 | LC todo: 0,025 | LC todo: 0,05 | LC todo: 0,1 |
|---|---:|---:|---:|---:|---:|---:|
| **Score atual (logística)** | **60,5** | **62,0** | **62,3** | 53,4 | 54,7 | 56,3 |
| Eigenbolas DFFS (cor, k = 10) | 26,1 | 29,2 | 33,9 | 29,9 | 38,5 | 44,5 |
| SVM: PCA + DFFS (cor, k = 25) | 51,1 | 54,8 | 56,4 | 50,6 | 53,7 | 57,6 |
| SVM: PCA + DFFS + score (cor, k = 25) | 59,2 | 60,3 | 62,1 | **57,4** | **59,5** | **60,8** |

**Treino nas 1ªs metades dos dois vídeos:**

| Método | CL teste: 0,025 | CL teste: 0,05 | LC teste: 0,025 | LC teste: 0,05 |
|---|---:|---:|---:|---:|
| **Score atual (logística, só CL)** | **60,5** | **62,0** | 59,1 | 61,7 |
| SVM: PCA + DFFS (cor, k = 25) | 48,7 | 51,3 | 59,1 | 60,9 |
| SVM: PCA + DFFS + score (cor, k = 25) | 57,9 | 60,2 | **63,5** | **64,4** |

Teto (bola entre as candidatas HSV) na metade de teste: 63,6% no CL e 70,3% no LC.

## Consequências

- **Na separação entre candidatas,** o ganho possível com aparência fica em poucos pontos, e o teto é a geração. O oráculo do [041](041-onde-a-trilha-perde-a-bola.md) dá no máximo 81 / 78% de estimativa na bola mesmo com uma separação perfeita.
- **Eigenbolas por janela deslizante como gerador:** descartadas. A DFFS sozinha separa pior que tudo, e numa janela deslizante pelo quadro inteiro os falsos seriam ainda mais numerosos.
- **SVM linear no lugar da logística:** o desempenho seria equivalente, com a vantagem de ser uma técnica da disciplina. É uma escolha de apresentação, não de resultado.
- A melhora considerável que falta continua dependendo da **geração** das candidatas. Ela já foi testada por máscara ([042](042-segmentacao-do-branco-nos-dois-videos.md)), resolução ([041](041-onde-a-trilha-perde-a-bola.md), revisão) e busca guiada ([043](043-deteccao-guiada-pelo-kalman.md)).

## Revisão (07/12) — troca direta medida

A frase "SVM linear no lugar da logística: o desempenho seria equivalente" era uma expectativa. O [046](046-svm-linear-no-score-combinado.md) mediu a troca sobre os mesmos 8 atributos: o SVM tem AUC um pouco maior (0,9974 × 0,9957), mas no ponto de operação deixa passar 3× mais falsos com a mesma recall. No pipeline, o melhor SVM empata na estimativa (81,2 × 81,7% no CL, 71,2 × 70,6% no LC) e aceita 2× a 4× mais medições com a bola invisível. A logística continua.
