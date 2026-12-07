# 035 — Estampas na faixa da parede e falhas no fim do lateral

**Data** 24/11/2026

## Recorte

Mantemos a referência F1 com retomada e blobs sob demanda. Ela acerta 2077 dos 2595 quadros visíveis (80,04%). No fim do lateral, acerta 156/279 de aproximadamente 2:00 a 2:10 e 52/211 a partir de 2:10. As falhas de 2:06 a 2:09 incluem a bola grande junto aos jogadores ou com parte fora da imagem. Depois de 2:10 predominam a bola menor junto à borda da grama, à parede e aos pés. Os quadros rotulados como ambíguos foram excluídos de acertos e falsos positivos.

## Diagnóstico e pilotos

- Aumentar a resolução do detector atual para 960 ou 1280 px introduziu uma candidata apta em apenas três das falhas da referência em cada resolução. O HSV de referência e o score ficaram congelados.
- A transformada de Hough em duas faixas de tamanho produziu uma mediana de cerca de 710 círculos por quadro. Em 231 dos 282 erros havia algum círculo perto da posição anotada. Ordenados por semelhança HSV, em apenas um erro o primeiro círculo estava perto da bola. A quantidade de círculos torna a cobertura bruta pouco informativa.
- A busca multiescala por branco junto a vermelho ou azul, sem exigir um componente redondo, colocou a candidata correta em primeiro em 44 dos 282 erros. Quase todos ficaram antes de 2:10. Para o fim, repetimos a busca em resolução nativa numa faixa centrada na mediana da borda superior estimada da grama. Essa faixa inclui chão e parede. Em 88 dos 159 erros a partir de 2:10, a primeira candidata ficou a até 10 px do rótulo na escala de 640 px.

A hipótese dos dois recortes deriva do tamanho observado da bola e do fundo. A faixa é calculada de cada quadro, sem usar o rótulo como centro. O contraste considera a densidade de branco e de estampa no interior de janelas de diferentes tamanhos e a densidade de estampa no entorno. A regra de confiança foi explorada no lateral.

## Replay nos dois vídeos

A reserva procura na faixa apenas quando a referência fica sem posição. Se houver proposta, um Kalman F1 auxiliar usa as candidatas do quadro e publica a estimativa corrigida quando há uma medição aceita em uma trilha confirmada. As posições da referência foram preservadas por construção e verificadas por igualdade em todos os 7891 quadros. O replay roda em cada vídeo inteiro, sem gatilho por horário.

| Variante | Lateral inteiro (2595 visíveis) | Lateral após 2:00 (490) | Extras erradas com bola visível no lateral | Saídas extras com bola invisível no lateral | Centro (599 visíveis) | Saídas extras com bola invisível no centro |
|---|---:|---:|---:|---:|---:|---:|
| Referência | 2077 | 208 | 0 | 0 | 454 | 0 |
| Reserva de estampa na faixa | 2157 | 288 | 47 | 357 | 459 | 63 |
| Reserva com publicação só em trecho estável | 2131 | 262 | 3 | 5 | 456 | 13 |

A reserva inicial acrescentou 80 acertos no lateral, todos depois de 2:00. Também publicou 357 posições extras com a bola invisível, 353 antes de 2:00. A revisão em coordenadas estabilizadas encontrou deslocamento mediano de 0,44 px por quadro entre os acertos e 3,58 px entre essas saídas indevidas anteriores a 2:00. A variante mais restrita só publica se os três últimos deslocamentos entre posições consecutivas da reserva forem de até 2 px. Trata-se de uma regra causal aplicada aos resultados do filtro auxiliar. No trecho crítico do lateral ela somou 54 acertos, nenhuma estimativa errada com a bola visível e uma saída indevida com a bola invisível. O centro ainda apresentou 13 saídas extras com bola invisível nessa variante, e sua verdade de campo é esparsa.

Nos 1499 quadros em que a busca por faixa foi executada no lateral, seu P95 isolado foi de 12,57 ms. Foi de 13,14 ms nas 1041 buscas do centro. Esse relógio mede extração da faixa e geração de candidatas. O replay não mediu a latência de apresentação ou de composição de minimapa com a reserva.

## Decisão

Conservar a referência. A localização pela estampa em resolução nativa recupera parte das perdas junto à parede, mas começar a busca só porque a referência ficou sem posição gera falsos demais. A regra de estabilidade reduz esse custo no lateral e ainda tem um problema no centro. Os resultados são experimentais nos mesmos dois vídeos. Para reduzir a diferença até a meta de 100 quadros, é necessário melhorar a validação da estampa sem excluir lances em que a bola se move. Com +100, o lateral passaria de 80,04% para 83,89%.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/resolucao.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/hough.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/estampa.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/estampa_borda.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/reserva_faixa.py videos/campo_lateral.MOV videos/campo_centro.MOV
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/falhas_fim_lateral/persistencia.py
```
