# 042 — Segmentação do branco nos dois vídeos: limiar mais baixo e crescimento por histerese (resultado negativo)

**Data:** 06/12/2026

## Contexto

O [041](041-onde-a-trilha-perde-a-bola.md) mostrou que o `lateral_c` perde ~12 pontos porque o score corta bolas segmentadas em pedaços: a metade na sombra fica abaixo do V mínimo adaptativo (V da grama + 30), e a máscara vira um crescente. A proposta era completar a bola na máscara de branco com uma regra igual para os dois vídeos. Critério para adotar: o `lateral_c` sobe, o `campo_lateral` não cai e as aceitas com a bola invisível não aumentam.

## Decisão

**Nenhuma variante de segmentação entra no padrão.** O crescimento por histerese fica implementado e desligado (`DetectorParams.white_grow_delta = 0`), para documentar a ablação.

- **Limiar mais baixo** (`white_v_offset` 20/15/10 em vez de 30): o V mínimo fica mais perto do da grama.
- **Crescimento por histerese** (`white_grow_delta`, `white_grow_px`, método `BallDetector.grow_white`): um pixel até `delta` abaixo do limiar de V entra na máscara só se estiver a até `px` de um pixel branco "forte". É a histerese da aula, a mesma ideia do Canny: um limiar forte para semente e um fraco para completar.

## Evidência

Script novo `experiments/segmentation_ablation.py`. Ele lê e estabiliza cada quadro uma vez e roda todas as variantes do detector sobre o mesmo quadro. Depois roda a trilha F1 padrão (replay, igual ao `src.main`) e compara com as marcações. Raio de 10 px a 640 px.

```bash
.venv/bin/python -m experiments.segmentation_ablation videos/campo_lateral.MOV
.venv/bin/python -m experiments.segmentation_ablation videos/lateral_c.MOV
```

**1. Score atual (treinado com a máscara de base)**, % dos quadros visíveis:

| Variante | CL: HSV gera a bola | CL: bola acima do limiar | CL: estimativa na bola | CL: aceitas com bola invisível | LC: HSV gera a bola | LC: bola acima do limiar | LC: estimativa na bola | LC: aceitas com bola invisível |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **base** | 69,1 | 65,5 | **79,4** | **33** | 66,8 | 53,5 | **64,5** | **9** |
| `offset_20` | 73,8 | 68,9 | 79,3 | 36 | 67,8 | 53,2 | 65,6 | 11 |
| `offset_15` | 74,3 | 69,1 | 79,0 | 37 | 68,5 | 52,3 | 66,6 | 13 |
| `offset_10` | 75,1 | 69,5 | 79,8 | 42 | 69,0 | 52,2 | 66,3 | 15 |
| `cresce_15_r3` | 74,8 | 69,3 | 78,7 | 39 | 68,4 | 52,2 | 65,7 | 12 |
| `cresce_25_r3` | 75,5 | 69,7 | 78,7 | 40 | 68,4 | 52,1 | 66,4 | 13 |
| `cresce_25_r5` | 75,5 | 69,7 | 79,1 | 40 | 69,1 | 51,9 | 65,9 | 14 |
| `cresce_40_r5` | 76,0 | 69,9 | 80,5 | 42 | 69,4 | 50,7 | 63,0 | 14 |

A geração melhora nos dois vídeos (até +7 pontos no CL e +2,6 no LC). No `lateral_c`, porém, a bola acima do limiar **cai**.

**2. O que acontece com as bolas do `lateral_c`** (a mesma bola acompanhada em cada variante):

| Variante | Cortadas no base: ainda geradas | Cortadas no base: agora passam | Cortadas no base: diâmetro | Passavam no base: ainda geradas | Passavam no base: ainda passam |
|---|---:|---:|---:|---:|---:|
| base | 100% | 0% | 9,1 px | 100% | 100% |
| `cresce_25_r5` | 79% | 15% | 11,0 px | 95% | 89% |
| `offset_15` | 81% | 12% | 10,2 px | 96% | 92% |

A máscara maior completa parte das bolas, mas funde outras com pés, meias, pernas ou a faixa da parede. A mancha fundida é descartada pela forma (área, aspecto, circularidade). O saldo fica perto de zero.

**3. Score retreinado para cada máscara** (`experiments.candidate_features` com o detector da variante; modelos em `outputs/experiments/segmentacao/`; o modelo padrão não foi alterado):

| Variante + score retreinado | CL: estimativa na bola | CL: aceitas com bola invisível | LC: estimativa na bola | LC: aceitas com bola invisível | LC: falsos acima do limiar por quadro |
|---|---:|---:|---:|---:|---:|
| base (padrão) | 79,4 | 33 | 64,5 | 9 | 0,027 |
| `offset_15` | 79,5 | 46 | 59,8 | 53 | 0,166 |
| `cresce_25_r5` | 79,6 | 47 | **68,8** | 39 | 0,096 |
| `cresce_25_r5`, limiar +1 | 77,4 | 33 | 65,3 | 23 | 0,037 |
| `cresce_25_r5`, limiar +2 | 79,2 | 21 | **62,4** | 10 | 0,018 |
| `cresce_25_r5`, limiar +3 | 78,8 | 14 | 57,2 | 4 | 0,009 |

O +4,3 do `cresce_25_r5` vem de aceitar mais falsos (39 aceitas com a bola invisível contra 9). Com o limiar ajustado para a mesma limpeza da base (+2: 10 aceitas), o `lateral_c` fica **abaixo** da base.

**Custo:** detector + score a 7–10 ms por quadro em todas as variantes. Não é o gargalo.

## Alternativas

Todas as variantes acima foram testadas e descartadas. A máscara complementar local do [036](036-mascara-complementar-com-branco-local.md) não foi integrada ao script nesta rodada: os scripts dela estão em `outputs/`, fora do repositório.

## Consequências

- Mudar a máscara de branco de forma **global** não resolve: ou fragmenta a bola ou a funde com o que está encostado nela. No `lateral_c` o que está encostado são sobretudo pés.
- Caminhos que sobram, em ordem de custo:
  1. **Verificação local por candidata:** estimar o raio e o centro da bola em volta de cada candidata (círculo ajustado ou contraste local) e calcular a forma e o tamanho nesse círculo, em vez de na mancha da máscara global. É a mesma família do [033](033-recuperacao-hierarquica-por-aparencia-e-elipse.md) e do [036](036-mascara-complementar-com-branco-local.md).
  2. **Aceitar a diferença entre os vídeos** e tratá-la no relatório como limitação: bola encostada no pé e meia bola na sombra sob refletores.
- O padrão continua o do [040](040-cool-com-balanco-de-branco.md): `campo_lateral` 79,4% e `lateral_c` 64,5%.
