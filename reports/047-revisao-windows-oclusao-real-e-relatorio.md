# 047 — Revisão no Windows: E1–E3 refeitos, `max_dark` na oclusão proposital, desempenho e relatório

**Data:** 08/12/2026

## Contexto

Revisão do estado do trabalho antes da entrega (prazo: **10/12/2026**), com o `main` em `fc27c85` (detector com vários limiares, `cool` com balanço de branco e score por SVM, [046](046-svm-linear-no-score-combinado.md)). Os números de 016, 014 e 017 (revisões de 06–07/12) foram medidos num macOS. O relatório precisa de números de uma só máquina e de uma decisão sobre a oclusão proposital, que até aqui perdia a trilha.

Os vídeos novos chegaram com os nomes do celular. `IMG_1521.MOV` é byte a byte o `campo_lateral.MOV`; `IMG_1671.MOV` é o `lateral_b`; `IMG_1672.MOV` é o `lateral_c` ([001](001-videos-e-resolucao.md)). Em `videos/` foram criados *hard links* com os nomes do projeto (`lateral_b.MOV`, `lateral_c.MOV`), sem cópia.

## Decisões

1. **`max_dark` continua 20 como padrão; a oclusão proposital é mostrada com 30**, lado a lado com 20, no relatório e no vídeo.
2. **Os números do relatório são todos desta máquina** (Windows 11, Intel Core i5-11400F, OpenCV 5.0, NumPy 2.5), com os padrões do `main`.
3. **O branch `experimentos` fica de lado** (decisão da dupla, 08/12): nada dele entra no pipeline nem no relatório.
4. **Relatório** em `report/` (LaTeX, modelo da SBC), 6 páginas. As figuras que não saem prontas dos experimentos são geradas por `report/figuras.py`.

## Evidência

### Oclusão proposital (`campo_lateral`, quadros 3375–3402)

A marcação tem a bola invisível em 28 quadros seguidos (3375–3402), 25 deles totalmente encoberta.

```bash
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --start 100 --end 118 --max-dark 30 --save-video --tag oclusao_real
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --start 100 --end 118 --max-dark 20 --save-video --tag oclusao_real_d20
```

| | `max_dark` = 20 | `max_dark` = 30 |
|---|---|---|
| Última medição antes | 3374 | 3374 |
| Trilha | perdida em 3395 (BUSCANDO) | mantida (NO_ESCURO 1 → 28) |
| Volta da medição | 3403 como TENTATIVA, confirmada em 3405 | **3403, correção na mesma trilha** |
| Predição × marcação em 3403 | — | 9,0 px (11,3 px da medição) |

### `max_dark` no vídeo inteiro (replay, F1)

`python -m experiments.replay_tracker videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --max-dark 15 20 25 30 45`

| `max_dark` | 15 | **20** | 25 | 30 | 45 |
|---|---:|---:|---:|---:|---:|
| CL: na bola, todo / teste (%) | 82,0 / 75,1 | **81,5 / 73,9** | 81,2 / 73,7 | 80,8 / 73,2 | 80,3 / 71,3 |
| CL: saltos > 20 px | 54 | **55** | 29 | 33 | 29 |
| CL: escuro de 10–30 q. recuperado | 3 | **6** | 6 | 8 | 7 |
| LC: na bola, todo / teste (%) | 69,1 / 71,3 | **66,6 / 66,0** | 64,9 / 65,5 | 63,0 / 67,2 | 63,0 / 65,0 |
| LC: saltos > 20 px | 122 | **138** | 165 | 180 | 172 |
| LC: aceitas com a bola invisível | 75 | **68** | 61 | 55 | 40 |

F2 no CL (`--metric --max-dark 20 30`): 82,0 → 80,7% na bola, saltos 86 → 174.

**Leitura.** No `campo_lateral`, 30 custa 0,7 ponto e reduz os saltos (55 → 33). No `lateral_c`, custa 3,6 pontos e aumenta os saltos (138 → 180): a predição longa, numa bola que muda de direção a cada toque, encontra pés. Por isso não há base para trocar o padrão. O valor 15 é melhor no `lateral_c`, mas perde as oclusões de 10–30 quadros (E3); fica registrado, sem mudança.

### E1–E3 refeitos nesta máquina (vídeo todo; teste entre parênteses)

```bash
python -m experiments.e1_raw_vs_filtered videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json [--metric]
python -m experiments.e2_sigma_a videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --sigma-a 300 1000 4000 --adaptive 2000:3:8
python -m experiments.e3_occlusion videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --max-dark 20 30
```

| | `campo_lateral` | `lateral_c` | macOS (006, 07/12) |
|---|---|---|---|
| E1: na bola, detector → medição → estimativa | 76,0 → 74,9 → **81,5 (73,9)** | 63,0 → 54,8 → **66,6 (66,0)** | CL 81,2; LC 71,2 |
| E1: cobertura da estimativa | 95,5% | 94,9% | 94,1 / 94,7% |
| E1: tremor medição → estimativa | 0,91 → 0,72 px | 1,05 → 0,81 px | 0,97 → 0,77 / 1,04 → 0,83 |
| E1: aceitas com a bola invisível | 88 / 1520 | 68 / 511 | 114 / 67 |
| E1 F2 (CL): na bola | 82,0% | — | 81,0% |
| E2: na bola, 300 / 1000 / 4000 / adaptativo | 67,3 / 80,9 / 79,2 / **81,5** | 50,9 / 59,4 / **69,7** / 66,6 | |
| E3 (bola apagada), recuperados ≤ 10 px, N = 10 / 20 / 30 (`max_dark` 20) | 59 / 46 / 36% | 66 / 40 / 27% | |
| E3, N = 30 com `max_dark` 30: trilha mantida / recuperados | 100% / 41% | 100% / 28% | |
| E3: erro da predição pura em k = 5 / 10 / 20 / 30 | 4,6 / 7,8 / 17,7 / 36,2 px | 6,5 / 13,6 / 40,3 / 64,0 px | |

O `campo_lateral` reproduz o macOS (±0,5 ponto). O `lateral_c` fica 4,6 pontos abaixo (66,6 × 71,2%), com o mesmo código, os mesmos modelos e o OpenCV 5.0. A causa provável é a decodificação do HEVC (FFmpeg no Windows × AVFoundation no macOS), que muda os pixels de entrada; não foi verificada. **No `lateral_c`, o nervoso (σa = 4000) volta a ser o melhor nesta máquina** (69,7 × 66,6%), como era com a logística (revisão de 06/12 do [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)).

### Desempenho (E9)

Média de duas execuções de 60 s (`campo_lateral`, quadros 0–1799), sem gravar vídeo. Script de medição no scratchpad da sessão: chama `src.main` com `--no-field --end 60 --width <w>` e desconta o custo fixo de uma execução com `--end 0.2`.

| Entrada | Largura | Ponta a ponta | Processamento (`pipeline_fps`) |
|---|---:|---:|---:|
| Original 1080p HEVC | 640 | **30,5** | 34,1 |
| Original 1080p HEVC | 853 | **24,4** | 27,5 |
| Cópia já reduzida (MPEG-4, 640×360) | 640 | 35,0 | 35,3 |
| Cópia já reduzida (MPEG-4, 853×480) | 853 | 28,2 | 28,5 |

- A decodificação do HEVC 1080p sozinha roda a 232 quadros/s (~4 ms por quadro). **A qualidade do vídeo pesa pouco**: o tempo está no processamento, que é feito sempre na resolução reduzida.
- Perfil (`python -m cProfile -s cumtime -m src.main ... --end 20`), por quadro: detector ~18 ms (os 4 limiares de branco ~7 ms, balanço de branco ~4 ms), score ~8 ms (quase tudo LSS), estabilização ~6 ms, **Kalman, gating e trilha 0,3 ms**.
- Uma medida isolada de 60 s, logo no começo da sessão, deu 21 e 17 quadros/s de ponta a ponta. Ela não se repetiu nas execuções seguintes. As medidas variam com o estado da máquina, por isso a tabela usa a média de duas execuções.
- O `lateral_b` (4K, 60 fps) roda sem ajuste. Nos primeiros 40 s, com gravação do vídeo de saída: 24,3 quadros/s de processamento e 13,5 de ponta a ponta, por causa da decodificação do 4K. Sem marcação, a avaliação é só visual: segue bem a bola no chão e a perde no ar.

## Alternativas

- **Trocar o padrão para `max_dark` = 30 (1 s):** descartada pela tabela acima (custo de 3,6 pontos no `lateral_c`).
- **Usar os números do macOS no relatório:** descartada. As saídas não estão no repositório, e misturar máquinas deixaria o relatório inconsistente (o `lateral_c` diverge 4,6 pontos).
- **Otimizar o detector para ganhar fps:** não é necessário para o requisito (24 quadros/s a 853×480). Feito depois pelo Gabriel sem mudar resultados ([048](048-desempenho-paralelismo.md)): 41,8 / 36,9 quadros/s nesta máquina. Se for preciso, os candidatos óbvios são calcular o LSS só nas candidatas que ainda podem passar no limiar e o balanço de branco sobre uma amostra de pixels. Não foi feito.

## Consequências

- O relatório (`report/relatorio.tex`) cita estes números. Refazer as figuras: `python -m report.figuras passos`, `python -m report.figuras recortes` (depois do E1 e do E2) e `python -m report.figuras oclusao` (depois do comando com `--tag oclusao_real`).
- **O vídeo de entrega** deve usar o trecho `outputs/oclusao_real/tracked.mp4` (1:40–1:58 do `campo_lateral`, `max_dark` 30) para a oclusão. Mostrar também o `_d20` é opcional e serve para comparar.
- **Montagem automática do vídeo (08/12):** `python -m report.video_demo` gera `outputs/video_demo/kalman_fc_demo.mp4` (1280×720, 30 fps, mp4v, 92 s) a partir dos `tracked.mp4` já gravados. Os comandos dos clipes de que ele depende estão na docstring do script. Roteiro: título → vídeo cru → passos do detector (`figs/passos.jpg`) → trilha no `campo_lateral` com o minimapa → **oclusão proposital** em câmera lenta (×2 e ×4), com legendas que mudam com o estado da trilha → `max_dark` 30 × 20 lado a lado → E2 σa 300 × 4000 lado a lado (teimoso perde o chute) → `lateral_c` → limitação (bola no ar) → resultados → créditos. As legendas são em português e desenhadas com Pillow (fonte DejaVu do matplotlib); não há narração. Escolha do mp4v: o OpenCV desta máquina não tem a DLL do OpenH264 e não há `ffmpeg`. Se a plataforma de entrega não tocar o mp4v, basta reconverter para H.264 em qualquer editor. Testes em `tests/test_video_demo.py` (montagem das telas, quebra de linha, durações); 86 testes passando. A avaliação do roteiro fica com a dupla.
- **README final (08/12):** reescrito com os entregáveis, os resultados desta tabela, a tabela "requisito do enunciado → código → evidência", a correspondência entre os nomes do celular e os do projeto, e os comandos de E1–E3, da oclusão proposital e do relatório (todos executados nesta máquina). O `requirements.txt` passou a fixar `opencv-python==5.0.0.93`, a versão destes resultados ([018](018-reproducao-no-macos.md): o 5.1 muda a estabilização).
- **Pendente da dupla:** confirmar a divisão de tarefas escrita no relatório e decidir se o score fica no SVM ou volta à logística ([046](046-svm-linear-no-score-combinado.md)); os dois são permitidos pelo enunciado.
  - **Decidido (08/12): o score fica no SVM linear.** A logística continua só como alternativa registrada no 046.

## Revisão (08/12): a diferença entre as máquinas vem da decodificação

**Teste no macOS.** O mesmo código e o mesmo `.MOV` foram rodados com dois decodificadores do OpenCV: o FFmpeg, que é o padrão no macOS (`getBackendName()` = FFMPEG nos dois vídeos), e o AVFoundation do sistema, forçado com `OPENCV_VIDEOIO_PRIORITY_AVFOUNDATION=10000`.

Comando: `OPENCV_VIDEOIO_PRIORITY_AVFOUNDATION=10000 python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --tag dec_avf_<v>`.

| | Na bola (FFmpeg, Mac) | Na bola (AVFoundation, Mac) | Na bola (Windows, acima) | Medição na bola (FFmpeg → AVF) |
|---|---|---|---|---|
| `campo_lateral` | 81,2% | 80,2% | 81,5% | 73,9 → 73,3% |
| `lateral_c` | 71,2% | **66,5%** | **66,6%** | 58,1 → 53,3% |

Trocar só o decodificador reproduz a diferença do Windows: −4,7 pontos no `lateral_c` e −1 no `campo_lateral`.

**O que muda nos pixels.** A diferença é sistemática: outra conversão de YUV para RGB.
- Diferença média de B, G e R entre os decodificadores: −1, −2 e +1 níveis.
- Diferença média de V: cerca de −4 níveis nos tons médios e +1 nos claros.
- O padrão é o mesmo nos dois vídeos. No `lateral_c`, 15% dos pixels mudam mais de 5 níveis; no `campo_lateral`, 6,5%.

**Por que o `lateral_c` sente mais.** A perda está no detector: a medição na bola cai 4,8 pontos no `lateral_c` e 0,6 no `campo_lateral`. O `lateral_c` foi gravado à noite, com luz artificial, e a bola fica mais perto dos limiares de branco, muitas vezes partida pela sombra (042). Poucos níveis de V mudam quais pedaços passam, e uma troca de alvo puxa a trilha inteira. É o mesmo mecanismo do 042: o teto do `lateral_c` é a segmentação.

**Correção do texto acima.** O macOS não usa o AVFoundation por padrão; usa o FFmpeg, como provavelmente o Windows. Que o Windows decodifique como o AVFoundation (talvez pelo MSMF, o decodificador do sistema) é **hipótese**. Para confirmar, comparar no Windows `cv2.VideoCapture("videos/lateral_c.MOV").getBackendName()` e o hash do quadro 0 com os do Mac.

**Consequências.**
- A diferença entre máquinas não é bug nem não determinismo. Cada máquina é determinística: o paralelo e o sequencial dão o mesmo resultado (048).
- O `lateral_c` é sensível à conversão de cor da entrada. Isso entra como limitação: limiares de branco fixos dependem da cadeia de captura e decodificação.
- O relatório continua com os números do Windows (decisão acima). A variação de ~5 pontos entre decodificadores dá a medida da incerteza do `lateral_c`.

## Revisão (08/12, Windows): o teste do quadro 0 — a diferença é ARM × x86

**No Windows o OpenCV já usa o FFmpeg** (`getBackendName()` = FFMPEG; o pacote traz o FFmpeg 7.1, avcodec 61.19). O MSMF existe, mas não é o padrão: entrega 1920×1088 e cores bem diferentes (médias 75 / 101 / 97). A hipótese do MSMF cai.

**O vídeo é HDR de 10 bits.** `ffprobe`: HEVC Main 10, `yuv420p10le`, BT.2020, transferência HLG (`arib-std-b67`), faixa de TV. O OpenCV converte para BGR de 8 bits pelo `swscale`, com a matriz BT.601 e sem tratar o HDR. Nenhuma cadeia de decodificação está "certa" para esse vídeo.

**Teste com o FFmpeg oficial em Docker** (Alpine, sem instalar nada no Windows). Quadro 0 do `lateral_c` convertido para `bgr24` com `-vf scale=in_color_matrix=<m>:in_range=tv:flags=bicubic`; script de comparação no scratchpad da sessão (`dec_cmp.py`).

| Decodificação | Hash (12) | B, G, R médio |
|---|---|---|
| **OpenCV no Windows (padrão)** | `732809a351c5` | 117,22 / 152,97 / 144,93 |
| FFmpeg 6.1.2, x86-64, BT.601 | `732809a351c5` (idêntico) | 117,22 / 152,97 / 144,93 |
| FFmpeg 9.1, x86-64, BT.601 | `096fe12104b5` (dif. média 0,07) | 117,21 / 152,98 / 144,93 |
| FFmpeg 6.1.2, x86-64, BT.709 | `26c3e9d6be22` | 115,86 / 149,98 / 144,78 |
| FFmpeg 6.1.2, x86-64, automático (BT.2020) | `fc5855eb0253` | 115,44 / 149,83 / 144,76 |
| **FFmpeg 6.1.2, ARM64 (emulado), BT.601** | **`29e3d2510fea`** | 115,86 / 153,18 / 143,20 |
| OpenCV no Mac, FFmpeg (referência do Gabriel) | `29e3d2510fea` | 115,86 / 153,18 / 143,20 |
| OpenCV no Mac, AVFoundation (referência do Gabriel) | `d53484d3f096` | 114,80 / 150,82 / 144,36 |

- **O Mac e o Windows fazem a mesma conversão** (FFmpeg, BT.601, bicúbica). O resultado muda só com a arquitetura do processador: o `swscale` tem rotinas otimizadas diferentes para ARM (NEON) e x86 (SSE/AVX) na passagem de 10 para 8 bits. O mesmo FFmpeg 6.1.2, emulado em ARM64 no Docker, reproduz **byte a byte** o quadro do Mac. Em x86, reproduz byte a byte o do Windows.
- Diferença média por pixel entre ARM e x86: 1,3 níveis (máximo 5).
- A versão do FFmpeg quase não importa (6.1 × 9.1 em x86: 0,07 nível). A matriz de cor importa mais (BT.601 × BT.709: 1,7 nível, com o verde 3 níveis abaixo).
- **Forçar `cv2.CAP_FFMPEG` em `src/video.py` não muda nada no Windows**: já é o padrão, e o quadro é o mesmo.

**Decisão: não mexer no código.**
- Para alinhar com o Mac, o Windows teria de imitar o arredondamento do ARM. Isso não é possível por uma opção do OpenCV.
- Trocar a conversão nas duas máquinas (por exemplo, decodificar fora do OpenCV com a matriz BT.2020) mudaria os pixels também no Mac. Seria preciso retreinar o score e refazer E1–E3 a 2 dias da entrega.
- **O professor usa um Mac.** Num Mac com Apple Silicon (ARM), ele deve ver os números do Gabriel: `lateral_c` ~71% na bola (006, 07/12), `campo_lateral` ~81%. Num Mac Intel, os do Windows. O relatório cita os dois (66,6% em x86, 71,2% em ARM), então qualquer um que ele obtenha está explicado. Trocar a tabela do relatório para os números do Mac exigiria refazer E1–E3 no Mac do Gabriel; fica a critério da dupla.
- O relatório continua com os números desta máquina. A diferença de ~5 pontos no `lateral_c` entra como limitação: limiares fixos de branco sentem a cadeia de decodificação de um vídeo HDR.
