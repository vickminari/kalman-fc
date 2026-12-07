# 027 — Latência da reserva de blobs com trilha protegida

**Data** 23/11/2026

## Contexto e método

A [ablação dos blobs locais](026-blobs-locais-apos-a-retomada.md) mediu o efeito da reserva por replay. Esta rodada verifica a composição completa do quadro e compara o custo de manter a segunda trilha ativa com o de criá-la sob demanda.

- **Retomada.** Executa a trilha com score e forma locais, sem reserva de blobs.
- **Paralela.** Mantém uma segunda trilha desde o início. No quadro em que a principal fica sem medição, pode publicar um blob aceito pela segunda, desde que a reserva esteja aberta.
- **Sob demanda.** Copia o estado da trilha principal no quadro que confirma a retomada. A segunda trilha trabalha pelos seis quadros seguintes e é descartada ao sair da janela. A principal mantém seu próprio estado. O histórico curto de imagens fica disponível para a diferença compensada.

Os modos compartilham uma única passagem de detector e score por quadro, além da mesma estabilização. Em um processamento sequencial dos originais, o tempo começa antes da leitura do próximo quadro e termina com a imagem composta em memória, incluindo resize, estabilização, detecção, trilha, sobreposições e minimapa. OpenCV 5.0, OpenCL desligado, leitura FFmpeg sem aceleração de hardware. A medição usa arquivo e exclui a gravação do composto e a apresentação na tela. As coordenadas publicadas são confrontadas em todos os quadros com a variante de replay correspondente.

```bash
.venv/bin/python -m experiments.kick_motion_latency videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

## Auditoria visual

Revisamos os 13 quadros nos quais o replay protegido publicou uma medição de blob. São quatro sequências, duas por vídeo. Onze quadros já tinham marcação densa. Dez estão a até 10 px, e o quadro 2749 ficou a 10,25 px dessa marcação. O mesmo ponto está a 3,16 px da marcação regular. Os outros dois quadros são 2016 e 2017, fora das janelas densas no lateral. A inspeção visual confirma que ambos os blobs estão sobre a bola borrada junto à trave. Esses dois pontos ampliam a auditoria dentro do mesmo lance e não constituem um teste em novas gravações. O mosaico com os quadros e pontos está em `outputs/experiments/kick_motion_latency/auditoria_blobs.jpg`.

## Latência da leitura ao quadro composto

| Vídeo | Variante | Média | P95 | P99 | Quadros > 33,33 ms | Quadros com segunda trilha |
|---|---|---:|---:|---:|---:|---:|
| Lateral | Retomada | 9,42 ms | 14,92 ms | 19,36 ms | 2 / 4169 | 0 |
| Lateral | Paralela | 10,08 ms | 17,06 ms | 22,47 ms | 3 / 4169 | 4169 |
| Lateral | Sob demanda | 10,72 ms | 18,53 ms | 25,70 ms | 8 / 4169 | 30 |
| Centro | Retomada | 10,57 ms | 18,48 ms | 26,24 ms | 9 / 3722 | 0 |
| Centro | Paralela | 10,81 ms | 18,86 ms | 26,75 ms | 11 / 3722 | 3722 |
| Centro | Sob demanda | 10,82 ms | 18,67 ms | 27,37 ms | 18 / 3722 | 24 |

Nos dois vídeos, nenhuma posição publicada divergiu do replay correspondente. As variantes com blobs publicaram as mesmas 13 medições e fizeram as mesmas 16 buscas. A versão sob demanda atualizou a segunda trilha em 54 dos 7891 quadros processados. A redução de atualizações é explícita, mas as passagens de ponta a ponta em momentos diferentes não mostraram redução de P99. O P99 da versão sob demanda ficou abaixo de 33,33 ms em ambos os vídeos, com alguns quadros acima do orçamento.

## Comparação pareada do rastreamento

As duas variantes usam a mesma imagem, homografia e candidatas pré-calculadas. A ordem de execução alterna por quadro. O relógio cobre apenas o rastreamento, incluindo a busca por blob quando ela ocorre. O delta pareado é a mediana das diferenças por quadro.

| Vídeo | Mediana paralela | Mediana sob demanda | Economia mediana pareada |
|---|---:|---:|---:|
| Lateral | 0,053 ms | 0,032 ms | 0,022 ms |
| Centro | 0,088 ms | 0,046 ms | 0,027 ms |

```bash
.venv/bin/python -m experiments.kick_motion_latency videos/campo_lateral.MOV videos/campo_centro.MOV --paired
```

## Decisão

Usar a versão sob demanda como configuração experimental preferida. Ela reduz o trabalho de rastreamento e mantém a saída observada. A economia pareada é pequena diante do custo da detecção, estabilização e sobreposições. O benchmark sequencial não estabelece uma melhora do tempo de ponta a ponta nem mede o atraso de uma câmera conectada até a tela. As medições devem ser validadas em novos chutes antes da integração no pipeline padrão. A suíte passou com 87 testes.

## Revisão (24/11) — Configuração estável escolhida

A dupla escolheu a referência F1 com retomada após o chute e reserva local de blobs sob demanda. É a versão dos MP4 com minimapa em `outputs/kick_motion_videos/`. A entrada `experiments.kick_motion_latency --modes sob_demanda` reproduz as posições em memória. A entrada `src.main` usa o rastreador base e ainda não oferece essa combinação de recuperação.

O detector HSV com score combinado, o Kalman em pixels estabilizados e a elipse derivada da covariância com teto de 60 px formam a trilha principal. A retomada usa propostas coerentes para recuperar mudanças bruscas e permite tolerância à forma e ao score nas condições do [025](025-borrao-na-retomada-de-chutes.md). Após a retomada, os blobs por movimento compensado podem fornecer uma medição local durante seis quadros. A publicação dos 13 blobs nos dois vídeos usa o centro medido como posição de saída nesses quadros, enquanto o filtro auxiliar também faz sua atualização interna. A trilha principal conserva seu estado.

A abertura adicional de elipse do [034](034-elipse-sob-demanda-no-quadro-atual.md) e a máscara complementar em resolução nativa do [036](036-mascara-complementar-com-branco-local.md) ficam como ablações. A referência escolhida acertou 2077/2595 (80,04%) no lateral completo com rótulos revisados e 454/599 (75,79%) nas marcações visíveis do centro.
