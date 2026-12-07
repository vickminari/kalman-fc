# 046 — SVM linear no lugar da regressão logística no score combinado

Data: 07/12/2026.

## Contexto

O score combinado das candidatas ([007](007-candidatos-falsos-e-detectores.md)) é uma regressão logística sobre 8 atributos: score do detector, circularidade, brancura, anel de grama, movimento compensado, LSS, encaixe no tamanho e `cool`. A regressão logística não faz parte do conteúdo da disciplina; o SVM faz. O [044](044-eigenbolas-pca-e-svm.md) testou o SVM só sobre a aparência (PCA + DFFS) e concluiu, sem medir, que um SVM linear sobre os mesmos atributos "seria equivalente". Este report mede essa troca direta.

## Decisão

**A logística continuou (revisto em 07/12: a dupla adotou o SVM, ver a revisão no fim).** O SVM linear separa um pouco melhor no geral (AUC), mas é pior na faixa de operação do pipeline: com a mesma fração de bolas mantidas, deixa passar 3× mais falsos. Em nenhum dos três limiares testados ele melhora a trilha nos dois vídeos ao mesmo tempo sem aceitar mais medições erradas.

No relatório, a logística é apresentada como **classificador linear** (mesma família do SVM linear: z = w·x + b), e este experimento justifica a escolha.

## Método

`experiments/svm_scorer.py`. Mesmos dados do modelo atual (`outputs/experiments/campo_lateral/candidates.csv`, as candidatas HSV da 1ª metade dos quadros marcados do `campo_lateral`, as mesmas de 06/12), mesmos atributos, mesma padronização e preenchimento. Só troca o classificador:

- **L2-SVM linear:** J = ½‖w‖² + C·Σ cᵢ·max(0, 1 − yᵢ(w·xᵢ + b))², com classes balanceadas por peso, minimizado por L-BFGS (`scipy`; o OpenCV 5 não tem `cv2.ml`);
- **calibração de Platt:** p = sigmoide(A·m + B) sobre a margem m, porque a trilha usa uma probabilidade na associação. A·m + B continua linear, então o modelo cabe no formato do `BallScorer` e o pipeline não muda;
- **três limiares:**
  - "bolas": a regra do modelo atual (manter 95% das bolas do treino);
  - "falsos": a mesma fração de falsos do treino que passa na logística (0,26%);
  - "recall": a mesma fração de bolas do treino que a logística mantém de fato (90,7%).

## Evidência

Separação na metade de teste do `campo_lateral` (C de 0,01 a 10 dá o mesmo resultado; usado C = 1):

| Modelo | AUC teste | Melhor candidata é a bola (teste) | Bolas do treino mantidas | Falsos do treino que passam |
|---|---:|---:|---:|---:|
| Logística (atual) | 0,9957 | 97,6% | 90,7% | 0,26% |
| SVM, limiar "falsos" | 0,9974 | 97,9% | 70,4% | 0,26% |
| SVM, limiar "recall" | 0,9974 | 97,9% | 90,7% | 0,79% |

Pipeline completo, F1, vídeo todo (`python -m src.main videos/<v>.MOV --scorer outputs/models_svm/ball_scorer_svm_C1_<limiar>.json --no-field --tag svm_<limiar>_<v>`):

| Modelo | CL: estimativa na bola | CL: medição | CL: aceitas c/ bola invisível | LC: estimativa | LC: medição | LC: aceitas c/ bola invisível |
|---|---:|---:|---:|---:|---:|---:|
| **Logística (atual)** | **81,7** | 73,0 | **53** | **70,6** | 56,1 | **16** |
| SVM, limiar "bolas" | 81,2 | 73,9 | 114 | 71,2 | 58,1 | 67 |
| SVM, limiar "recall" | 80,5 | 71,9 | 67 | 69,4 | 52,4 | 39 |
| SVM, limiar "falsos" | 72,2 | 57,6 | 36 | 60,0 | 38,3 | 11 |

Comando do treino: `python -m experiments.svm_scorer --C 0.01 0.1 1 10` (limiar "falsos") e `--threshold bolas`; o modelo "recall" foi gerado no log da sessão com o limiar no quantil de 9,3% das bolas do treino.

## Leitura

- **AUC maior não quer dizer melhor no pipeline.** O AUC resume a ordenação em todos os limiares. O pipeline opera num ponto só, com recall alta (≈ 90% das bolas) e poucos falsos. Nessa faixa a logística é melhor.
- **Por quê:** a perda do SVM (hinge) ignora os exemplos bem classificados e fica com os da fronteira, que são poucos e ruidosos (pés, mãos, bolas meio segmentadas). A logística usa todos os exemplos e modela a probabilidade, o que se ajusta melhor à cauda que importa. Os pesos mostram a diferença: o SVM quase abandona o encaixe no tamanho (0,72 × 2,79) e reforça o score do detector.
- **O melhor SVM ("bolas") só empata na estimativa** (−0,5 no CL, +0,6 no LC) e aceita 2× a 4× mais medições com a bola invisível (114 × 53, 67 × 16), que são saltos para pés e mãos no vídeo.

## Alternativas não testadas

- SVM com núcleo (RBF): sem o `cv2.ml`, exigiria implementação própria ou `scikit-learn`; com 8 atributos e um limite que está na geração das candidatas ([041](041-onde-a-trilha-perde-a-bola.md)), o ganho esperado é pequeno.

## Consequências

- O padrão não muda: `data/models/ball_scorer_campo_lateral.json` (logística). Referência do [006](006-estado-atual-e-proximos-passos.md) inalterada.
- O [044](044-eigenbolas-pca-e-svm.md) ganha uma revisão: a "equivalência" da troca direta foi medida e não se confirma no ponto de operação.
- `experiments/svm_scorer.py` e `tests/test_svm_scorer.py` ficam como evidência para o relatório. Modelos do SVM em `outputs/models_svm/` (fora do git).

## Revisão (07/12) — o Kalman consegue recusar os pés? E adoção do SVM

**Pergunta da dupla:** o filtro não consegue impedir que a trilha pule para os pés, que é o custo do SVM?

**Teste** (replay sobre as candidatas em cache, mesmo resultado do `src.main`; script de investigação no scratchpad da sessão). Três ajustes do lado da trilha, para a logística e o SVM (limiar "bolas"):

- `p_min`: probabilidade mínima para uma candidata **dentro da porta** corrigir o filtro (0; 0,1; 0,2; 0,3; 0,5);
- `score_weight`: peso da aparência no custo de associação (2, o padrão; 6);
- `max_gate_px`: teto da porta (60, o padrão; 40).

| Score | `p_min` | Porta | CL: estimativa | CL: aceitas c/ bola invisível | LC: estimativa | LC: aceitas c/ bola invisível |
|---|---:|---:|---:|---:|---:|---:|
| Logística | 0 | 60 | 81,7 | 53 | 70,6 | 16 |
| SVM | 0 | 60 | 81,2 | 114 | 71,2 | 67 |
| SVM | 0,2 | 60 | 80,9 | 98 | 71,0 | 54 |
| SVM | 0,5 | 60 | 81,1 | 80 | 68,6 | 43 |
| SVM | 0 | 40 | 80,5 | 112 | 68,6 | 65 |

`score_weight` = 6 não muda nada (±0,1).

**Leitura.** O Kalman não resolve esse caso, e o motivo é geométrico: quando o pé encobre a bola, ele está **exatamente onde a predição espera a bola**, dentro da porta. A porta de Mahalanobis recusa o que está longe; o peso da aparência escolhe entre várias candidatas, mas quando o pé é a única não há o que escolher. Exigir probabilidade mínima corta parte dos falsos (114 → 80) ao preço de perder bolas reais (LC 71,2 → 68,6). É um problema de aparência, não de dinâmica.

**Decisão (07/12): a dupla adota o SVM** (C = 1, limiar "bolas", sem `p_min`), por ser técnica vista em aula. O acerto da estimativa é o mesmo (81,2 × 81,7 no CL; 71,2 × 70,6 no LC), a medição na bola melhora um pouco (73,9 × 73,0 e 58,1 × 56,1: menos falsos negativos), e o custo é aceitar mais medições quando a bola está invisível (114 de 1520 quadros invisíveis no CL, 7,5% × 3,5%; 67 de 511 no LC). Esse custo entra nas limitações do relatório.

- `data/models/ball_scorer_campo_lateral.json` passa a ser o SVM; a logística fica em `data/models/ball_scorer_campo_lateral_logistica.json`, para comparação.
- `experiments/svm_scorer.py` regrava o modelo (padrões `--base ..._logistica.json` e `--threshold bolas`). O `experiments.candidate_features` continua regravando a logística no caminho padrão: depois dele, mover para `..._logistica.json` e rodar o `svm_scorer`.
- E1–E3 refeitos com o SVM: ver as revisões de 07/12 do [016](016-e1-trajetoria-crua-x-filtrada.md), [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md) e [017](017-e3-oclusao.md).
