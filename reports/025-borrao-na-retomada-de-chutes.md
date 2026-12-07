# 025 — Recuperação de medições borradas na retomada

**Data** 23/11/2026

## Método

Comparamos o pipeline original, a [retomada com três propostas rápidas](024-retomada-do-kalman-apos-chute.md), a retomada com tolerância local ao score e a combinação com tolerância local à forma. O Kalman continua em F1, com as mesmas matrizes, regra de atualização, região de busca pela covariância e limite de predição sem medição.

- **Score local.** Nos seis quadros após um reinício, aceitar propostas até 0,35 abaixo do limiar em logits apenas se estiverem dentro da nova elipse e faltar proposta normal elegível. Uma proposta fraca pode corrigir a trilha recém-reiniciada. A última medição confirmada usada como âncora para outra retomada continua sendo uma proposta normal.
- **Forma local.** Quando duas propostas normais e rápidas já apontam para um próximo ponto e falta uma terceira, permitir um componente alongado a até 10 px do ponto previsto pela sequência. A candidata deve passar no score normal e permanecer elegível para a confirmação temporal. O detector alternativo usa razão de aspecto máxima de 4 e circularidade mínima de 0,20, mantendo os critérios de grama e cor. Se existe medição do detector original elegível no gate ou perto do ponto previsto pela hipótese, ela tem prioridade.

O arquivo `data/annotations_aerial/kick_windows.csv` reúne a revisão visual de seis janelas de 15 quadros, começando junto aos chutes. São 87 quadros revisados, 83 com bola visível, e três omitidos por ambiguidade. As quatro janelas do lateral são os lances indicados pelo usuário. As duas adicionais do centro começam em 3137 e 3634. Os centros são aproximados, em pixels dos originais, e não entram na detecção, no score nem na trilha. A contagem de medições corretas por variante é a mesma com raios de 8, 10 e 12 px a 640×360.

```bash
.venv/bin/python -m experiments.kick_blur videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

## Evidência

| Janela | Quadros visíveis revisados | Original | Retomada | + score local | + score e forma locais |
|---|---:|---:|---:|---:|---:|
| Lateral 0:36 | 14 | 0 | 7 | 7 | 7 |
| Lateral 1:06 | 15 | 0 | 6 | 6 | 6 |
| Lateral 1:31 | 12 | 0 | 0 | 0 | 1 |
| Lateral 2:09 | 13 | 0 | 2 | 3 | 3 |
| Centro 3137 | 14 | 0 | 6 | 6 | 6 |
| Centro 3634 | 15 | 2 | 5 | 5 | 5 |
| **Medições corretas** | **83** | **2** | **26** | **27** | **28** |

- **1:31.** Depois das duas propostas normais em 2744–2745, o detector padrão fica sem candidata correta nos quadros 2746–2751. Em 2746 o componente mede 34×11 px e tem circularidade de 0,36. A variante de forma recupera a proposta a 0,9 px da marcação e a 3,3 px do ponto previsto pela sequência. O score é 4,72 para corte −0,81. Esse terceiro ponto reinicia a trilha em 2746, seis quadros após o início da janela. A estimativa permanece a até 10 px por três quadros marcados e o restante da trajetória volta a falhar na geração. Em 2747 a máscara de campo já corta boa parte da bola. Em 2748 a marcação está acima da máscara.
- **2:09.** Em 3884 a proposta do detector ficou a 6,7 px do centro revisto, com score −1,05 ante corte −0,81. O score local recupera essa medição dentro da elipse e alonga a sequência correta de dois para três quadros consecutivos. No quadro seguinte, falta proposta correta do detector mesmo antes do score.
- **Restante do teste.** Na comparação pareada das 590 marcações visíveis, os dois ajustes locais preservaram todos os 428 acertos de estimativa da retomada e adicionaram uma medição correta nas marcações regulares. A contagem de medições erradas com bola visível permaneceu em 6 no lateral e 1 no centro. Com score e forma, a contagem de medições em marcações com bola invisível mudou de 2 para 1 no lateral e permaneceu em 0 no centro.

As novas regras atuaram em um quadro cada nos dois vídeos. Elas resolvem dois gargalos observados. As duas janelas adicionais do centro confirmam o efeito da retomada, com igual resultado entre os ajustes locais. Os parâmetros foram explorados nos mesmos vídeos e falta validação em novas gravações.

## Latência experimental no vídeo lateral

Rodamos separadamente os 4169 quadros com o original e com a versão combinada, em OpenCV 5.0 com OpenCL desligado. O relógio vai da chamada para ler o próximo quadro até o quadro composto em memória, com decodificação, resize, estabilização, detector, score, Kalman, sobreposições e minimapa. O detector de forma relaxada foi executado sob demanda em dois quadros. Verificamos a equivalência das coordenadas de todas as medições aceitas com os CSVs da ablação. O teste usa leitura de arquivo e renderização em memória.

| Variante | Média | P95 | P99 | Quadros acima de 33,33 ms |
|---|---:|---:|---:|---:|
| Original | 8,90 ms | 13,96 ms | 17,41 ms | 1 / 4169 |
| Retomada + score e forma locais | 9,62 ms | 16,16 ms | 20,13 ms | 2 / 4169 |

Medição local executada com `PYTHONPATH="$PWD" .venv/bin/python /tmp/kalman-fc-bench-kick-blur.py`. O log está em `outputs/macos_kick_blur_latency.log`. O tempo até a imagem chegar à tela com câmera real depende do sensor e da apresentação.

## Decisão

Manter os ajustes locais como candidatos à integração. Eles recuperam as falhas observadas sem sacrificar os acertos da retomada nas marcações regulares. O ganho vem de dois quadros e o teste reutiliza os mesmos vídeos usados para diagnosticar o problema. Validar em novos chutes antes de mudar o pipeline padrão. A suíte passou com 81 testes.
