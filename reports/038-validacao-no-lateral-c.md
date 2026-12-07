# 038 — Validação da configuração estável no `lateral_c`

**Data:** 06/12/2026

## Contexto

O `lateral_c` ([037](037-novos-videos-da-lateral.md)) foi marcado em todos os 3715 quadros: 3204 com a bola visível, 511 com a bola invisível e nenhum ambíguo. É o primeiro vídeo que não entrou em nenhum ajuste: score, ranking dos blobs, σa, gate e as ablações de 020–036 foram todos ajustados em `campo_lateral` e `campo_centro`. É a mesma bola e a mesma posição de câmera do `campo_lateral`.

## Decisão

1. **Avaliar sem treinar no vídeo novo.** O score combinado vem do `ball_scorer_campo_lateral.json`. O ranking dos blobs é ajustado nas primeiras metades de `campo_lateral` e `campo_centro`, como em `experiments.kick_motion_latency`. O `lateral_c` inteiro é teste.
2. **Novo script `experiments/validate_new_video.py`.** Roda a configuração estável ([027](027-latencia-da-trilha-protegida.md)) com os modelos congelados e salva, por quadro, a saída da trilha principal e a publicada. Para expor a saída principal, `StreamingTrack` ganhou o atributo `last_original`, sem mudança de comportamento.
3. **Nenhum padrão muda nesta rodada.** O resultado é registrado como medida de generalização.

## Evidência

Raio de 10 px a 640 px de largura. Comandos:

```bash
.venv/bin/python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video --tag lateral_c_F1_ref
.venv/bin/python -m experiments.validate_new_video videos/lateral_c.MOV
```

| | `campo_lateral` (todo, ajuste) | `lateral_c` (todo, sem ajuste) |
|---|---:|---:|
| Estimativa na bola, referência F1 | 2046/2651 (77,2%) | **2067/3204 (64,5%)** |
| Estimativa na bola, configuração estável | 2077/2595 (80,0%) | **2067/3204 (64,5%)** |
| Medição aceita na bola | — | 49,8% |
| Aceitas com a bola invisível | 31 | 19 (de 511) |
| Blobs publicados pela reserva | 13 | 0 |
| Erro mediano da predição no escuro | — | 14,8 px (p90 180 px) |
| Pipeline (`src.main`, com vídeo) | 76 fps | 162 fps |

O `src.main` e a trilha principal do script deram os mesmos 2067 acertos. A retomada e a reserva não mudaram nenhuma posição no `lateral_c`.

**Onde se perde.** Comparação feita com um script de diagnóstico no scratchpad da sessão, fora do repositório. Ele roda o detector e o score quadro a quadro e mede contra as marcações:

| Bola visível | `campo_lateral`, treino (< 2012) | `campo_lateral`, teste (≥ 2012) | `lateral_c` |
|---|---:|---:|---:|
| Bola entre as candidatas do HSV | 74,2% | 63,4% | 66,8% |
| Bola acima do limiar do score | 69,9% | 60,6% | 54,2% |
| **Bola cortada pelo score** (está no HSV, fica abaixo do limiar) | 4,2% | 2,8% | **12,5%** |
| Falsos acima do limiar por quadro | 0,02 (todo) | | 0,05 |

O detector HSV gera a bola quase na mesma proporção. A diferença está no score.

**Qual atributo.** Contribuição de cada atributo (peso × valor padronizado) para a candidata que é a bola, 1 quadro a cada 3. Mediana entre as bolas que passam no limiar:

| Atributo | `campo_lateral`, teste | `lateral_c` |
|---|---:|---:|
| `cool` (valor) | 0,425 | **0,151** |
| `cool` (contribuição ao logit) | +8,8 | **+2,7** |
| `size_fit` (contribuição) | +2,5 | +2,9 |
| logit total | 9,3 | 3,8 |

Nas bolas cortadas, o `cool` é 0 nos dois vídeos, o diâmetro é menor (7–10 px) e o score do detector é baixo. A fração de matiz fria da bola, a parte azulada do branco e da estampa, caiu para cerca de um terço no `lateral_c`. Com isso, o logit da bola fica mais perto do limiar, e as bolas pequenas ou borradas caem abaixo dele. O tamanho (`size_fit`) não é o problema, o que é coerente com a mesma posição de câmera.

## Alternativas (não feitas nesta rodada)

- **Retreinar o score com parte do `lateral_c`:** resolveria o `cool`, mas deixaria de ser teste independente. Se for feito, treinar na primeira metade e avaliar na segunda, mantendo esta tabela como medida de generalização.
- **Tornar o `cool` relativo à cena** (por exemplo, normalizar a matiz pelo branco da parede ou pelo balanço de branco do quadro): ataca a causa, mas é ajuste novo, a ser medido nos três vídeos.
- **Baixar o limiar do score:** recupera bolas cortadas, mas também deixa passar falsos. O 029 mostrou esse custo no `campo_lateral`.

## Consequências

- A configuração estável **generaliza com perda**: 64,5% no vídeo novo, contra 77–80% no vídeo de ajuste. O ganho da retomada e da reserva no `campo_lateral` (+31 quadros) não se repete. Isso reforça que essas peças foram ajustadas nos mesmos lances que avaliam.
- O atributo de cor é a peça mais dependente da gravação, mesmo com a mesma bola e a mesma câmera. É um ponto para as limitações do relatório.
- O `lateral_c` tem marcação completa e não entrou em nenhum ajuste. Serve como teste independente para E1–E3 e para qualquer mudança no score.
