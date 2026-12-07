# 024 — Retomada do Kalman após mudança brusca de direção

**Data** 23/11/2026

## Contexto e método

Nos quatro chutes do lateral indicados no [report 023](023-medicao-em-mudancas-de-direcao.md), o detector chegou a produzir candidatas compatíveis com a bola que a trilha antiga rejeitou. O experimento roda em F1 com as mesmas candidatas e score que a referência. Retomamos a medição quando uma sequência causal de candidatas fora da elipse forma uma trajetória provisória consistente.

- Uma medição válida dentro da elipse tem prioridade. A tentativa usa somente quadros consecutivos sem candidata elegível e precisa de uma medição confirmada recente na trilha antiga. A primeira proposta da sequência deve estar a uma distância alcançável desde essa medição, com margem de 10 px e limite de 70 px por quadro decorrido.
- A hipótese liga posições estabilizadas em uma janela de quatro quadros, admitindo uma ausência. Com três observações coerentes, a trilha reinicia confirmada. Com duas, o filtro reinicia em `TENTATIVA` e precisa de outra medição aceita para confirmar. A velocidade inicial vem do deslocamento da sequência e o Kalman usa o estado, as matrizes e a inicialização de covariância da referência.
- A elipse antiga continua derivada da covariância, assim como a da nova trilha. A previsão na ausência de medição continua com o limite configurado.

```bash
.venv/bin/python -m experiments.kick_reacquisition videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

## Resultados

| Variante | Estimativas corretas no teste lateral (237) | Estimativas corretas no teste centro (353) | Medições corretas lateral / centro |
|---|---:|---:|---:|
| Referência | 174 | 247 | 150 / 193 |
| Três propostas coerentes | 175 | 254 | 151 / 200 |
| Duas propostas, em tentativa | 176 | 257 | 151 / 203 |
| Duas, mínimo de 15 px/quadro | 174 | 254 | 150 / 200 |
| Três rápidas, mínimo de 18 px/quadro e tolerância relativa | 175 | 253 | 150 / 199 |

As contagens das medições erradas quando a bola estava visível (6 / 1) e das medições aceitas com bola invisível (2 / 0) foram iguais nas marcações das metades de teste. A inspeção dos quadros de reinício detectou associações com a mão em 3871/3872 e 3916 no lateral nas variantes sem a proteção de três propostas rápidas. Foram inspecionados também os oito reinícios da versão rápida de três propostas, quatro por vídeo, todos sobre a bola. A proteção de velocidade sozinha ainda admitiu um desses reinícios errados com 15 px/quadro. Os limites da variante rápida foram explorados nestes mesmos vídeos e precisam de validação independente.

### Quatro chutes do lateral

| Chute | Variante de três propostas rápidas |
|---|---|
| **0:36** | Reinicia em 1102 (36,74 s) e produz medições da bola em 1102–1108. A referência ficou sem medição nesse intervalo. |
| **1:06** | Reinicia em 2001 (66,71 s) e mede em 2001–2010. Desde a falha em 1992, a referência só volta a medir em 2013, 12 quadros depois. |
| **1:31** | O score só deixa passar as duas propostas de 2744 e 2745 no início do chute. A variante de duas iniciou uma tentativa correta em 2745, sem confirmação seguinte. Com três, a regra aguarda a confirmação. |
| **2:09** | Reinicia em 3882 (129,43 s) e mede também em 3883. Em 3884 o score corta a proposta borrada, como registrado no report 023. |

## Decisão

Manter a retomada por sequência de candidatas como experimento. A variante rápida de três observações sustentou medições em três dos quatro chutes, e a lentidão da retomada em 1:31 aponta para a geração ou o corte das candidatas seguintes. Avaliar esse gargalo em separado, inclusive a tolerância ao borrão depois do contato e o limiar do score. Os resultados detalhados estão em `outputs/experiments/kick_reacquisition/`.
