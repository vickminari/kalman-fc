# 034 — Elipse sob demanda no quadro atual

**Data** 24/11/2026

## Método

O detector gera a lista de candidatos uma vez. Com uma trilha ativa e confirmada, uma medição apta dentro da elipse normal de até 60 px tem prioridade. Se todas as candidatas aptas estiverem fora da região normal, o rastreador pode aumentar a elipse para aquele quadro, com teto de 120 px. Quando aceita uma candidata nessa região, corrige o estado previsto com o centroide do próprio quadro. A escala afeta somente a associação. O ganho de Kalman usa a covariância prevista e o ruído de medição originais.

Comparamos duas políticas. A abertura imediata permite até dobrar os semieixos da elipse a cada quadro que exige recuperação. A política de teto sob demanda preserva os semieixos que a covariância prevê e só eleva o teto quando ele estava limitando a elipse e a abertura habilita uma candidata. A referência conserva o teto de 60 px. Os modelos usados são os mesmos da referência com retomada e blobs, cujas saídas foram reproduzidas quadro a quadro. As duas políticas usam a trilha principal existente e o mesmo conjunto de candidatas.

## Evidência

| Configuração | Lateral após 2:00 (490) | Lateral teste (1229) | Lateral inteiro (2595) | Centro teste (353) | Centro, marcações visíveis (599) |
|---|---:|---:|---:|---:|---:|
| Referência | 208 | 853 | 2077 | 254 | 454 |
| Dobrar os semieixos sob demanda | 220 | 846 | 2070 | 260 | 470 |
| Elevar somente o teto sob demanda | 218 | 852 | 2076 | 254 | 463 |

O teto sob demanda tem saldo de dez acertos depois de 2:00 (11 ganhos e uma perda). No lateral inteiro houve 15 ganhos e 16 perdas. No centro, o saldo é de nove nas marcações regulares e zero no teste. No fim do lateral, as medições erradas com bola visível ficaram em 13, e as medições aceitas com bola invisível passaram de uma para duas. No vídeo lateral completo, as contagens passaram de 20 para 21 e de 31 para 32, respectivamente.

O teto maior foi ativado em quatro quadros no lateral e seis no centro. Uma só correção pode alterar as predições dos quadros seguintes. A comparação pareada do rastreamento, com detecção e homografia compartilhadas, mediu aumentos medianos de 0,003 ms no lateral e 0,005 ms no centro. Esse relógio exclui leitura, detecção e renderização.

## Decisão

Entre as políticas de abertura no quadro atual, a escolhida é a que eleva somente o teto quando a covariância o justifica. Ela reduz a perda de acertos no lateral fora do recorte crítico. O efeito no conjunto de teste dos dois vídeos é praticamente neutro (1107 para 1106 acertos em 1582). A implementação está disponível como variante F1 experimental.

```bash
.venv/bin/python -m experiments.on_demand_gate videos/campo_lateral.MOV videos/campo_centro.MOV --out outputs/experiments/elipse_sob_demanda
.venv/bin/python -m pytest -q
```

Os 103 testes passaram. Os CSVs ficam em `outputs/experiments/elipse_sob_demanda/`.

## Revisão (24/11) — Configuração mantida

A dupla escolheu manter a referência. O aumento de teto recuperou posições no trecho crítico, com saldo praticamente neutro no teste dos dois vídeos. A elipse sob demanda permanece apenas como comparação desta ablação.
