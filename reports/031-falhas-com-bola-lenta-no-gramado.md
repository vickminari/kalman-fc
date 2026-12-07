# 031 — Falhas com bola lenta no gramado

**Data** 24/11/2026

## Recorte

Partimos dos rótulos revisados do lateral. O recorte reúne quadros com bola visível também no quadro anterior, deslocamento estabilizado de até 2 px por quadro e centro pelo menos 12 px abaixo da borda estimada da grama. É um recorte de baixa velocidade e interior do campo. A revisão visual ainda encontra oclusão parcial e contato com pés ou trave.

Dos 787 quadros, o detector escolheu a bola em 606 e a versão de referência com Kalman, retomada e blobs acertou a posição em 698. Entre os 89 erros finais, em 73 o detector não gerou candidata correta, em 15 a candidata ficou abaixo do score e em um a candidata correta foi escolhida no detector, mas o rastreador errou. No teste com corte no quadro 2012, são 235 quadros desse recorte, 154 acertos do detector e 179 da estimativa.

Entre os 73 erros finais sem candidata, 34 apresentam branco dentro da máscara do campo sem componente com centro próximo, 21 foram classificados em forma, 15 no anel, dois sem branco local e um em área. O quadro 386 (12,87 s) mostra uma bola localizável no gramado que aparece em fragmentos na máscara de branco. No quadro 354 (11,80 s) a bola também está visível e há candidata correta, mas o score ficou 0,84 abaixo do limiar na escala de logits. Há outros exemplos com a bola junto de jogadores e da trave na montagem `falhas_bola_lenta.jpg`.

## Piloto

Reexecutamos o detector isolado em todos os quadros avaliáveis, com o score congelado e raio de 10 px a 640 de largura. A saída é a candidata de maior score entre as que passam no limiar.

| Configuração do detector | Acertos nos 2595 visíveis | Saídas nos 1520 invisíveis | Acertos nos 235 quadros de teste do recorte | Novas candidatas aptas entre os 89 erros da estimativa |
|---|---:|---:|---:|---:|
| Referência | 1699 | 37 | 154 | 0 |
| Fechamento 3 px | 1563 | 29 | 151 | 1 |
| Fechamento 7 px | 1723 | 37 | 158 | 3 |
| Exigência de brilho acima da grama de +30 para +15 | 1810 | 43 | 164 | 6 |

A mudança de brilho recuperou a candidata em 11,80 s. Nenhuma das alterações recuperou a de 12,87 s. A mudança de brilho troca 71 acertos antigos por 182 novos acertos no detector isolado. Os ganhos líquidos do detector não comprovam ganho da estimativa, que já cobre vários desses quadros.

## Decisão

A reserva de área do [030](030-reserva-da-bola-grande.md) continua experimental. Para bola lenta e visível, a prioridade é a segmentação. O ajuste de brilho merece comparação com o rastreador, preservando a prioridade da medição normal. Os casos com fragmentos persistentes motivam testar uma segmentação local que una o branco e as zonas coloridas antes de medir o centro. A associação do Kalman permanece uma etapa separada. Nenhum padrão mudou nesta rodada.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_revisado/piloto_bola_lenta.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_revisado/resumo_bola_lenta.py
```
