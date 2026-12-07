# 036 — Máscara complementar com branco local

**Data** 24/11/2026

## Diagnóstico

No [piloto de estampa](035-estampas-na-faixa-da-parede.md), mãos foram confundidas com marcas vermelhas e um reflexo atravessando a roupa virou estampa azul. Nos exemplos inspecionados, o vermelho das mãos ficou em geral no lado positivo próximo a zero da matiz HSV, enquanto o vermelho da bola apareceu também entre 169 e 179, no lado magenta da escala OpenCV. Parte da grama clara entrou na máscara de branco permissiva. Na checagem dos três falsos restantes da variante com azul mais saturado, o branco pouco saturado ocupava de 8% a 36% do disco. Nos 13 exemplos corretos inspecionados, ocupava de 64% a 92%.

## Método

A máscara principal segue com a prioridade da referência. A busca complementar examina uma faixa em torno da borda estimada do gramado somente em quadros sem posição da referência. A máscara da faixa separa três pistas:

- A estampa vermelha usa matiz de 169 a 179, com saturação de pelo menos 55 e valor de pelo menos 65 na escala OpenCV.
- A estampa azul usa matiz de 88 a 136 e saturação de pelo menos 85, reduzindo a contribuição de reflexos de baixa saturação.
- Um disco ao redor da proposta deve ter pelo menos 55% de branco de baixa saturação (S ≤ 45 e V ≥ 108). Assim, o branco distante do centro ou a grama clara não bastam para validar a estampa.

Comparamos adicionar só a verificação no disco ou também aplicar S ≤ 45 já na segmentação que propõe os centros. A publicação reaproveita a regra de estabilidade do [035](035-estampas-na-faixa-da-parede.md), com os últimos três deslocamentos consecutivos de até 2 px em coordenadas estabilizadas. O Kalman calcula as posições da reserva.

## Resultados

| Máscara da reserva com publicação estável | Acertos extras após 2:00 no lateral | Posições erradas extras no lateral visível / invisível | Acertos extras nas marcações do centro | Posições erradas extras no centro visível / invisível |
|---|---:|---:|---:|---:|
| Estampa anterior | 54 | 3 / 5 | 2 | 2 / 13 |
| Vermelho de 169 a 179 | 38 | 0 / 0 | 3 | 5 / 4 |
| Também azul com saturação a partir de 85 | 37 | 0 / 0 | 5 | 1 / 2 |
| Também exige branco no disco | 34 | 0 / 0 | 5 | 0 / 0 |
| Adicionalmente restringe o branco já na segmentação | 40 | 0 / 0 | 4 | 0 / 1 |

Com branco no disco, o lateral passou de 208/490 (42,4%) para 242/490 (49,4%) depois de 2:00, e de 2077/2595 (80,04%) para 2111/2595 (81,35%) no vídeo inteiro. Essa variante não publicou saída adicional anterior a 2:00 no lateral. As posições existentes da referência foram preservadas por igualdade em todos os quadros dos dois vídeos. O centro publicou 22 novas posições, com cinco acertos entre os cinco quadros que tinham rótulo. Os 17 quadros restantes mostram os marcadores sobre a bola na inspeção visual e não entram nas taxas. A montagem está em `outputs/experiments/mascara_complementar_branco/auditoria_centro.jpg`.

O P95 isolado de geração e verificação de candidatas ficou em 12,29 ms no lateral e 12,62 ms no centro nos quadros consultados. Exclui recorte, leitura, rastreamento e minimapa. Os 103 testes da suíte passaram.

## Decisão

A máscara complementar que exige branco no disco teve o menor custo em novos erros nas marcações. Ela é o candidato mais conservador. Os limiares foram explorados nos mesmos dois vídeos, e o ganho ainda se concentra em um trecho do lateral. Conservamos a referência no pipeline principal.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/mascara_complementar/teste.py videos/campo_lateral.MOV videos/campo_centro.MOV
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/mascara_complementar_branco/teste_branco.py videos/campo_lateral.MOV videos/campo_centro.MOV
```

## Revisão (24/11) — Tempo do pipeline completo

Medimos os 7891 quadros dos dois vídeos em CPU no mesmo ensaio pareado. Cada quadro foi decodificado em resolução nativa, redimensionado a 640 × 360, estabilizado e processado pelo detector e rastreador da referência. A variante completa também rodou a máscara complementar em resolução nativa e seu Kalman auxiliar quando faltava posição. Cada saída passou pelo próprio desenho de trilha e minimapa. Somamos o tempo comum ao de cada caminho e alternamos a ordem do desenho de referência. Os 34 usos publicados no lateral e os 22 do centro coincidiram com o replay. A medição termina no quadro composto em memória, antes de qualquer codificação ou exibição.

| Vídeo | Configuração | Média | P95 | P99 | Acima de 33,33 ms |
|---|---|---:|---:|---:|---:|
| Lateral | Referência | 8,78 ms | 13,77 ms | 17,08 ms | 1 / 4169 |
| Lateral | Pipeline completo | 13,13 ms | 20,72 ms | 25,67 ms | 4 / 4169 |
| Centro | Referência | 9,66 ms | 16,72 ms | 22,46 ms | 4 / 3722 |
| Centro | Pipeline completo | 13,21 ms | 23,40 ms | 28,55 ms | 19 / 3722 |

Nos quadros em que a reserva rodou, o pipeline completo teve média de 19,78 ms no lateral e 20,58 ms no centro. O P95 ficou em 25,20 ms e 26,33 ms, e o P99 em 26,90 ms e 35,21 ms. O custo adicional mediano nesses quadros foi de 11,92 ms e 12,15 ms, respectivamente. A reserva foi consultada em 2540 quadros. De 2:00 até o fim do lateral (570 quadros), o P99 total foi de 28,51 ms e houve três quadros acima de 33,33 ms. Entre os 188 quadros em que a reserva rodou nesse trecho, o P99 foi de 39,05 ms.

No total, o pipeline completo ficou no orçamento de 33,33 ms em 99,71% dos quadros. Dos 23 quadros acima do limite, 18 tiveram a reserva ativa. A única passagem de 66,67 ms foi a abertura do vídeo lateral, que ocorreu nas duas configurações com a reserva inativa. O ensaio confirma que a combinação cabe no orçamento na grande maioria dos quadros, com picos que importam caso se exija prazo de 30 FPS para todo quadro.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/mascara_complementar_branco/medir_latencia_integrada.py
```
