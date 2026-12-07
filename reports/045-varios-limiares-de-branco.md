# 045 — Vários limiares de branco, ficando com a mancha mais redonda (opção 1 de geração)

**Data:** 06/12/2026

## Contexto

Com um limiar único de V (V da grama + 30), a bola sai **cortada**: só a metade iluminada entra na máscara ([041](041-onde-a-trilha-perde-a-bola.md)). Baixar o limiar ou crescer a máscara a **funde** com pés, meias e a faixa da parede ([042](042-segmentacao-do-branco-nos-dois-videos.md)). Um limiar só não serve para todas as bolas. A proposta: rodar a segmentação com vários limiares e, em cada lugar, ficar com a mancha que sai mais redonda em algum deles. É a ideia do MSER (regiões extremas estáveis).

## Decisão

1. **Implementado no detector, desligado por padrão.** `DetectorParams.white_v_offsets` (tupla de offsets de V; vazia = comportamento original).
   - `BallDetector._components`: a parte "máscara → campo → morfologia → componentes → filtros de forma", extraída do `detect` sem mudança de comportamento, roda uma vez por nível.
   - `merge_levels`: junta as candidatas dos níveis. Duas candidatas são o mesmo objeto se o centro de uma cai no raio da outra; fica a de maior circularidade, com desempate pela maior área.
   - Testes: `tests/test_detector.py` (junção por circularidade; bola com metade na sombra recuperada inteira).
2. **A melhor variante é a de 4 níveis (offsets 40, 30, 20, 10).** É a primeira mudança de geração que melhora a trilha nos **dois** vídeos.
3. **Ainda não é o padrão.** Há duas configurações candidatas, com trocas diferentes entre cobertura e aceitas com a bola invisível (tabela 2). A escolha fica com a dupla.

## Evidência

`experiments/segmentation_ablation.py` (variantes `niveis_*`). Detecção, score e trilha F1 padrão no mesmo quadro; raio de 10 px a 640. Modelos retreinados com `experiments.candidate_features` e o detector da variante, guardados em `outputs/experiments/segmentacao/niveis/`. O modelo padrão não foi alterado.

```bash
.venv/bin/python -m experiments.segmentation_ablation videos/campo_lateral.MOV --variants base niveis_30_15 niveis_30_20_10 niveis_40_30_20_10 niveis_50_40_30_20_10_0
.venv/bin/python -m experiments.segmentation_ablation videos/lateral_c.MOV --variants base niveis_30_15 niveis_30_20_10 niveis_40_30_20_10 niveis_50_40_30_20_10_0
```

**1. Score atual (sem retreino)**, % dos quadros com a bola visível:

| Offsets de V | CL: HSV gera a bola | CL: estimativa na bola | CL: medição na bola | CL: aceitas c/ bola invisível | LC: HSV gera a bola | LC: estimativa na bola | LC: medição na bola | LC: aceitas c/ bola invisível | Detector + score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 (padrão) | 69,1 | 79,4 | 63,8 | 33 | 66,8 | 64,5 | 50,3 | 9 | 6,3 ms |
| 30, 15 | 77,3 | 80,0 | 70,2 | 46 | 72,9 | 68,4 | 52,4 | 19 | 7,4 ms |
| 30, 20, 10 | 79,1 | 80,7 | 71,6 | 51 | 74,6 | 68,1 | 52,6 | 20 | 8,4 ms |
| **40, 30, 20, 10** | **80,7** | **81,7** | **73,0** | **53** | **77,5** | **70,6** | **56,1** | **16** | 9,1 ms |
| 50, 40, 30, 20, 10, 0 | 83,2 | 81,4 | 74,3 | 61 | 81,6 | 72,4 | 58,5 | 26 | 10,7 ms |

**2. Score retreinado para o detector da variante, com o limiar subido de +0, +1 e +2:**

| Configuração | CL: estimativa na bola | CL: aceitas c/ bola invisível | LC: estimativa na bola | LC: aceitas c/ bola invisível |
|---|---:|---:|---:|---:|
| Padrão (1 nível, score atual) | 79,4 | 33 | 64,5 | 9 |
| **4 níveis, score atual** | **81,7** | 53 | **70,6** | 16 |
| 4 níveis, retreinado, +0 | 80,7 | 86 | 56,1 | 108 |
| 4 níveis, retreinado, +1 | 81,4 | 53 | 70,9 | 30 |
| **4 níveis, retreinado, +2** | 81,0 | **38** | 68,9 | **14** |
| 6 níveis, score atual | 81,4 | 61 | 72,4 | 26 |
| 6 níveis, retreinado, +1 | 81,2 | 91 | 71,9 | 55 |
| 6 níveis, retreinado, +2 | 80,7 | 61 | 72,9 | 29 |

O retreino com o limiar original aceita falsos demais. O limiar escolhido pelo `candidate_features` na metade de treino não se transfere bem para a geração com vários níveis.

## Alternativas

- **Limiar único mais baixo e histerese** ([042](042-segmentacao-do-branco-nos-dois-videos.md)): fundem a bola com os pés. Ao contrário deles, os vários níveis guardam a versão redonda de cada objeto, e a fusão do nível baixo perde para a bola inteira do nível médio.
- **6 níveis** (até V da grama + 0): o maior ganho no `lateral_c` (72,4%), mas com mais aceitas com a bola invisível e o `campo_lateral` ligeiramente abaixo dos 4 níveis.

## Consequências

- **Duas candidatas a padrão:**
  - **(A) 4 níveis com o score atual:** CL 79,4 → 81,7 (+2,3), LC 64,5 → 70,6 (+6,1). Aceitas com a bola invisível: 33 → 53 e 9 → 16, ou seja, de 2,2% para 3,5% dos quadros invisíveis no CL e de 1,8% para 3,1% no LC.
  - **(B) 4 níveis com o score retreinado e o limiar +2:** CL 81,0 (+1,6), LC 68,9 (+4,4), com aceitas com a bola invisível 38 e 14, quase no nível de hoje.
- **Custo:** +3 ms por quadro no detector + score. O pipeline continua bem acima de 15 fps.
- **Antes de adotar:** rodar o `src.main` completo com a escolha para confirmar o replay, e refazer E1–E3 (as aceitas com a bola invisível pesam no E3).

## Revisão (06/12) — configuração A adotada como padrão

A dupla escolheu a **configuração A**: `DetectorParams.white_v_offsets = (40, 30, 20, 10)` com o score atual (`ball_scorer_campo_lateral.json` do [040](040-cool-com-balanco-de-branco.md)), sem retreino.

Confirmado no pipeline completo, com números idênticos aos do replay:

```bash
.venv/bin/python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video --tag campo_lateral_F1_niveis
.venv/bin/python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video --tag lateral_c_F1_niveis
```

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa na bola | 81,7% | 70,6% |
| Medição na bola | 73,0% | 56,1% |
| Aceitas com a bola invisível | 53 | 16 |
| Trilhas iniciadas | 47 | 54 |
| Pipeline com vídeo (os dois rodando juntos) | 64,8 fps | 65,9 fps |

Outras mudanças junto com a adoção:

- O cache do replay (`experiments/replay_tracker.collect`) passa a conferir também os parâmetros do detector (`repr(DetectorParams())`). Antes ele só conferia o modelo do score e a largura, e reaproveitaria candidatas de outro detector sem avisar.
- A linha de base do `experiments/segmentation_ablation.py` continua sendo um limiar só, para os números deste report se reproduzirem.
