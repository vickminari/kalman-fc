# 021 — Confirmação temporal de propostas aéreas

**Data** 23/11/2026

## Contexto

Na [ablação anterior](020-ablacao-de-deteccao-aerea.md), os blobs de movimento geraram propostas próximas da bola, e o HSV melhorou sua posição no ranking. O limiar de aparência descartou as propostas corretas nos quadros aéreos de teste. Esta rodada permite que propostas bem ranqueadas acumulem evidência em vários quadros antes de entrarem no Kalman.

## Método

- A cada quadro, as cinco propostas de maior score entram na busca. As versões com e sem HSV usam as mesmas propostas brutas. O classificador é o da ablação anterior, ajustado só nas primeiras metades. Seu score determina o ranking, sem o limiar absoluto anterior.
- As posições são ligadas no referencial estabilizado. Mantemos até duas continuações por proposta e também permitimos começar uma hipótese. A confirmação exige pelo menos três observações em quatro quadros, com velocidade entre 2 e 70 px/quadro nos elos, velocidade média de pelo menos 3 px/quadro e consistência com a velocidade recente. Um elo pode saltar um quadro. A confiabilidade combina a posição no ranking e o erro em relação a uma trajetória curta de velocidade constante.
- O detector original tem prioridade quando apresenta uma proposta elegível. Com a trilha ativa, uma proposta aérea precisa cair dentro do gate. Com duas falhas consecutivas, permitimos confirmar e reiniciar fora da elipse anterior. Ao iniciar uma trilha aérea, a velocidade inicial é estimada pela trajetória confirmada.
- As variantes com prior controlam um termo suave de Mahalanobis no ranking das hipóteses já confirmadas. O gate da trilha ativa continua igual em todas elas. Com trilha perdida, não há previsão anterior para usar. A fase de recuperação inclui essas perdas e a fase em que a trilha está no escuro por dois ou mais quadros.

Os parâmetros da confirmação são hipóteses experimentais, sem busca de ótimo sobre os lances de teste. Uma falha em teste sintético mostrou que guardar apenas um antecedente deixava a aparência descartar uma trajetória correta antes de haver três pontos. A hipótese alternativa passou a ser preservada antes da execução final.

As marcações oficiais da segunda metade sustentam as métricas gerais e o recorte de 15 quadros acima da borda da grama. Também revisamos os dois intervalos mais longos desse recorte, escolhidos pela duração. O arquivo `data/annotations_aerial/long_flights.csv` tem **54 centros aproximados da bola** em pixels do original, marcados por inspeção visual. No lateral, são 18 dos quadros 3889–3909, com três excluídos pela ambiguidade perto da trave. No centro, são os 36 quadros 3327–3362. São 41 amostras novas além das 13 já marcadas nesses dois intervalos. A avaliação densa usa esses pontos à parte e mantém a divisão original de treino. As 54 observações vêm de dois intervalos, portanto o número de trajetórias independentes continua pequeno.

```bash
.venv/bin/python -m experiments.aerial_temporal \
  videos/campo_lateral.MOV videos/campo_centro.MOV \
  --dense data/annotations_aerial/long_flights.csv
.venv/bin/python -m pytest -q
```

Saídas em `outputs/experiments/aerial_temporal/`, incluindo `resumo.csv`, `resumo_denso.csv` e as trilhas por variante. Consideramos acerto a até 10 px da marcação, na resolução de processamento de 640×360.

## Resultados

| Variante | Medições corretas lateral (18) | Medições corretas centro (36) | Estimativas corretas lateral / centro |
|---|---:|---:|---:|
| Referência | 0 | 0 | 0 / 0 |
| Blobs + confirmação temporal | 2 | 24 | 3 / 28 |
| Confirmação temporal + HSV | 6 | 22 | 8 / 22 |
| HSV + prior na trilha ativa | 6 | 22 | 8 / 22 |
| HSV + prior também na recuperação | 4 | 22 | 5 / 22 |

Nos 13 quadros com dupla marcação, os centros da revisão diferiram até 4,27 px dos centros originais, na resolução de processamento. Variar o raio entre 8 e 12 px preserva a leitura do lateral e do centro. Com 8 px, a versão só de movimento tem 22 medições no centro e a com HSV tem 21. A 10 e 12 px, os valores são 24 e 22. Os cinco candidatos por quadro se baseiam no diagnóstico anterior sobre os mesmos vídeos. Por isso a medição densa é uma verificação local, ainda sem validação em novos chutes.

| Variante | Acerto estimado no teste lateral / centro | Medições com a bola invisível lateral / centro |
|---|---:|---:|
| Referência | 73,4% / 70,0% | 2 / 0 |
| Blobs + confirmação temporal | 56,1% / 58,4% | 48 / 3 |
| Confirmação temporal + HSV | 55,7% / 59,5% | 42 / 1 |
| HSV + prior na trilha ativa | 55,7% / 59,5% | 42 / 1 |
| HSV + prior também na recuperação | 55,3% / 59,2% | 41 / 1 |

Com confirmação e HSV, houve **42** medições aéreas falsas nas marcações de teste do lateral com trilha ativa e **26** na recuperação. No centro houve **14** e **19**. A coerência temporal do movimento também ocorre em falsos. O HSV ajuda a reduzir esses falsos em parte e melhora o chute lateral, com leve perda de cobertura no chute central. O prior durante a trilha ativa não alterou os resultados nas marcações. Estender o prior à recuperação reduziu as medições corretas de 6 para 4 no trecho denso lateral e atrasou a primeira medição correta de 3894 para 3897. No centro não trouxe ganho no trecho denso.

O P99 da confirmação e atualização da trilha ficou entre 0,56 e 0,63 ms, com os blobs e os scores já em memória. Essa medição exclui a geração das propostas, a renderização e a captura. A suíte passou com 73 testes.

## Decisão

Manter a confirmação temporal como experimento. Ela resolve parte da perda de medição nos chutes, mas esta política de ativação degrada a referência ao longo dos vídeos. A próxima comparação deve focar quando habilitar o sensor aéreo, com evidência de transição de uma trilha recente e retomada mais conservadora. É preciso testar o controle tanto durante a trilha ativa quanto na busca aberta. Reservar novos lances completos para confirmar se o HSV melhora a recuperação. Manter a previsão do Kalman no rastreamento normal e usar a versão sem a penalização adicional no ranking aéreo como referência de recuperação.

## Revisão (23/11) — de onde vêm as perdas fora do recorte aéreo

Em `outputs/experiments/aerial_temporal/`, cruzamos `*_recortes.csv`, `*_base.csv` e `*_temporal_hsv.csv` por quadro. Selecionamos as marcações visíveis da metade de teste fora do recorte `above` em que a referência estimou a até 10 px da bola e a extensão estimou mais longe ou ficou sem estimativa. A classificação abaixo descreve a saída naquele quadro, sem atribuir cada predição errada a um falso específico anterior.

| Saída da extensão nos quadros perdidos | Lateral | Centro |
|---|---:|---:|
| Medição aérea incorreta aceita | 12 | 13 |
| Predição incorreta, sem medição no quadro | 32 | 34 |
| Sem estimativa | 3 | 4 |
| Total de acertos perdidos | 47 | 51 |

Em 33 desses quadros do lateral e 20 do centro, a referência ainda aceitou uma medição correta do detector original. A extensão e a referência recebem as mesmas propostas desse detector. Na extensão, a proposta original tem prioridade se estiver dentro do gate da trilha vigente. Em quadros em que a extensão aceita uma proposta aérea apesar de a referência ter aceitado uma medição correta, a trilha divergente já deixou a medição original fora de sua região de busca.

Inspeção visual dos originais nas posições `z_x` e `z_y` aceitas pelo sensor aéreo, em px de processamento:

- Lateral, 1:24,5–1:24,8 (2535 e 2545). O blob acompanha a manga e o braço do jogador de branco. Em 2545, a medição aérea está a 145,7 px da bola e a medição da referência a 2,2 px.
- Lateral, 1:53,5–1:53,7 (3404 e 3409). As medições caem em manchas junto à base da parede, enquanto a bola reaparece no gramado. A referência aceita medições a 1,2 e 1,6 px da marcação, respectivamente.
- Centro, 1:32,9–1:35,4 (2785–2860). A extensão chegou a reiniciar perto do encontro de travessão e poste (2785) e, depois, no tronco do jogador de branco (2830). Há 16 acertos perdidos em marcações desse intervalo, agrupadas quando separadas por até 16 quadros.

Esses casos mostram por que a confirmação de movimento em poucos quadros é insuficiente. Um braço tem trajetória coerente, e resíduos que mudam de posição perto da rede ou da parede também podem ser ligados em sequência. Se a extensão corrige ou reinicia a trilha num falso, as previsões seguintes extrapolam o objeto errado e o gate passa a procurar longe da bola real.
