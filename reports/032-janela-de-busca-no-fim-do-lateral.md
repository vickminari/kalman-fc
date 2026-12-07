# 032 — Janela de busca no fim do lateral

**Data** 24/11/2026

## Método

A suspeita é que a janela de busca fique pequena quando a bola se aproxima da câmera, sobretudo depois de 2:00 no lateral. O detector HSV de referência gera componentes na imagem de 640 px de largura. A elipse derivada da covariância limita a associação. A busca de blobs usa um recorte em torno dessa elipse. A lupa do anotador usa um recorte fixo de 32 × 32 px e fica fora do pipeline de rastreamento.

Reexecutamos o lateral inteiro com o mesmo detector, score, modelo dos blobs e homografias. A referência reproduziu as posições e os blobs do CSV congelado. Variamos o teto do maior semieixo da elipse de 60 para 120 px e, em ensaios separados, multiplicamos a covariância da inovação usada no gate por quatro. A ablação muda a associação, mantendo o modelo e a covariância usados na correção de Kalman. Em algumas variantes, a abertura só acontece após dois ou quatro quadros sem medição aceita. Os rótulos ambíguos ficam excluídos e o raio de avaliação é de 10 px.

## Evidência

| Política de janela | Acertos a partir de 2:00 (490 visíveis) | Acertos no lateral (2595 visíveis) | Medições erradas com bola visível, lateral inteiro | Medições com bola invisível, lateral inteiro |
|---|---:|---:|---:|---:|
| Referência, teto 60 px | 208 | 2077 | 20 | 31 |
| Teto 120 px | 218 | 2081 | 21 | 32 |
| Teto 120 px só após duas falhas | 218 | 2081 | 21 | 32 |
| Covariância ×4, teto 120 px | 221 | 2076 | 25 | 33 |
| Covariância ×4 e teto 120 px após duas falhas | 220 | 2073 | 22 | 33 |
| Covariância ×4 e teto 120 px após quatro falhas | 220 | 2073 | 21 | 33 |

O teto de 120 px acrescentou 11 acertos e tirou um depois de 2:00, todos concentrados até aproximadamente 2:10. No vídeo inteiro são 20 ganhos e 16 perdas, saldo de quatro. A ampliação pela covariância trouxe ganhos de 12 a 13 quadros no trecho, com perda líquida no vídeo inteiro. No trecho, todas as variantes ampliadas passaram de uma para duas medições com a bola invisível.

Dos 282 erros da referência a partir de 2:00, em 267 o detector HSV padrão não tinha componente correto antes do score. Em 14 havia ao menos uma candidata normal correta acima do limiar e todas ficaram fora do gate. No restante, a candidata correta ficou abaixo do limiar. Dos 145 erros em que existia uma elipse no começo do quadro, em 93 ela estava no teto de 60 px e em 109 o rótulo estava fora da elipse. Entre os 88 quadros lentos e no interior da região de gramado nesse fim de vídeo, o rastreador errou 38. Em 37 faltou uma candidata correta no detector original. Assim, o tamanho da janela explica uma parte dos erros, e há falhas de geração mesmo entre os quadros lentos.

Nos quadros do [piloto de área](030-reserva-da-bola-grande.md), foi verificada a elegibilidade das propostas grandes, sem introduzi-las na correção nestas rodadas. A referência abriu a elipse para uma dessas propostas corretas, e a trajetória com covariância alargada em todos os quadros colocou 15 na elipse. A diferença combina o tamanho da elipse e o centro previsto após as associações anteriores.

## Decisão

Manter o teto de referência no pipeline principal. A abertura teve ganho localizado e, quando se torna parte da trilha principal, também desfaz acertos anteriores. Um próximo teste pode confirmar uma nova trajetória nas perdas e publicar a reserva com a referência protegida. Nas perdas sem componente correto, o ajuste de janela precisa ser acompanhado de uma fonte adicional de candidatas. A avaliação das variações foi feita só no lateral.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/janela_final_lateral/medir.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/janela_final_lateral/resumo.py
```
