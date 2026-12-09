# Kalman FC

Rastreamento da bola em um jogo de futebol com um filtro de Kalman implementado pela dupla, a partir de vídeos gravados por nós com o celular na mão.

Trabalho final de Visão Computacional (UFPI, 2026.2, Prof. Kelson Aires). Dupla: Gabriel Lopes Bastos e José Victor Vieira de Oliveira.

| Entregável | Onde está |
|---|---|
| Relatório (PDF, 7 páginas) | [`report/relatorio.pdf`](report/relatorio.pdf) (fonte LaTeX em [`report/`](report/)) |
| Vídeo de demonstração (1:32) | [Google Drive](https://drive.google.com/drive/folders/1hXzP4CNUjGQO7pOYsEOfk_iwmfEEQVic?usp=sharing), na raiz da pasta: `kalman_fc_demo_h264.mp4` (H.264, toca em qualquer player) e `kalman_fc_demo.mp4` (MPEG-4, como sai do script) |
| Vídeos gravados pela dupla | [Google Drive](https://drive.google.com/drive/folders/1hXzP4CNUjGQO7pOYsEOfk_iwmfEEQVic?usp=sharing), pasta `videos_gravados` |
| Marcações manuais (verdade de campo) | [`data/annotations/`](data/annotations/) |
| Registro das decisões técnicas, com os números e os comandos | [`reports/`](reports/README.md) |

## Em uma frase

A cada quadro, um detector por cor no HSV (com morfologia e componentes conectados) gera candidatas à bola, um classificador linear descarta pés, mãos e calções, e o **filtro de Kalman de velocidade constante** escolhe a medição pela distância de Mahalanobis, corrige a estimativa e, quando a bola some, segue só com a predição por até `max_dark` quadros.

![Passos intermediários do detector](report/figs/passos.jpg)

## Resultados principais

Filtro em pixels (F1), parâmetros padrão, vídeos inteiros. Medidos em Windows, Intel Core i5-11400F, OpenCV 5.0 (detalhes no [report 047](reports/047-revisao-windows-oclusao-real-e-relatorio.md)).

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa a até 10 px da bola (quadros com a bola visível) | 81,5% | 66,6% |
| Medição aceita a até 10 px da bola | 74,9% | 54,8% |
| Cobertura da estimativa | 95,5% | 94,9% |
| Tremor medição → estimativa | 0,91 → 0,72 px | 1,05 → 0,81 px |
| Quadros por segundo, de ponta a ponta, 640×360 / 853×480 | 41,8 / 36,9 | — |

Na oclusão proposital do `campo_lateral` (bola escondida por 28 quadros, 1:52–1:53), com `--max-dark 30` a mesma trilha atravessa a oclusão só com a predição e retoma a correção no primeiro quadro em que a bola volta.

## Onde cada requisito do enunciado está

| Requisito | Código | Evidência |
|---|---|---|
| Filtro de Kalman da dupla: x, D, M, Σd, Σm | [`src/kalman.py`](src/kalman.py) | [report 004](reports/004-filtro-de-kalman.md) |
| Validação contra o `cv2.KalmanFilter` (usado só aqui) | [`tests/test_kalman_vs_opencv.py`](tests/test_kalman_vs_opencv.py) | `python -m pytest -q tests/test_kalman_vs_opencv.py` |
| Detector com técnicas da disciplina | [`src/detector.py`](src/detector.py), [`src/scoring.py`](src/scoring.py) | reports [002](reports/002-detector.md), [045](reports/045-varios-limiares-de-branco.md), [046](reports/046-svm-linear-no-score-combinado.md) |
| Região de busca pela covariância prevista (Mahalanobis, χ²) | [`src/gating.py`](src/gating.py) | [report 005](reports/005-gating-e-trilha.md) |
| Só predição por até N quadros e retomada da correção | [`src/tracker.py`](src/tracker.py) (`max_dark`) | [report 017](reports/017-e3-oclusao.md) |
| Medição em azul, predição em vermelho, estimativa em laranja, rastro, "NO ESCURO" | [`src/viz.py`](src/viz.py) | [report 012](reports/012-visualizacao-honesta-da-predicao.md) |
| E1: trajetória crua × filtrada | [`experiments/e1_raw_vs_filtered.py`](experiments/e1_raw_vs_filtered.py) | [report 016](reports/016-e1-trajetoria-crua-x-filtrada.md) |
| E2: três valores de Σd | [`experiments/e2_sigma_a.py`](experiments/e2_sigma_a.py) | [report 014](reports/014-e2-sigma-a-e-ruido-de-processo-adaptativo.md) |
| E3: oclusão de 10–30 quadros | [`experiments/e3_occlusion.py`](experiments/e3_occlusion.py) | [report 017](reports/017-e3-oclusao.md), [report 047](reports/047-revisao-windows-oclusao-real-e-relatorio.md) |
| ≥ 15 quadros/s a 640×480 | `wall_fps` (de ponta a ponta) em `outputs/<tag>/track.json` | [report 047](reports/047-revisao-windows-oclusao-real-e-relatorio.md), [report 048](reports/048-desempenho-paralelismo.md) |

Não usamos rastreadores prontos nem redes neurais. O classificador das candidatas é um SVM linear sobre oito atributos feitos à mão.

## Instalação

Python 3.10 ou mais novo (testado com 3.12).

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest -q             # 89 testes
```

O `requirements.txt` fixa o **OpenCV 5.0.0**, a versão usada nos resultados. O OpenCV 5.1 muda um pouco a estabilização e os números ([report 018](reports/018-reproducao-no-macos.md)).

No Windows, se aparecer `UnicodeEncodeError` (por exemplo, no `--help`, que tem letras gregas), rode antes `set PYTHONIOENCODING=utf-8` (cmd) ou `$env:PYTHONIOENCODING="utf-8"` (PowerShell).

## Vídeos

Os vídeos não vão para o git, porque são grandes. Baixe-os da pasta `videos_gravados` do [Google Drive](https://drive.google.com/drive/folders/1hXzP4CNUjGQO7pOYsEOfk_iwmfEEQVic?usp=sharing) para a pasta `videos/`. O código encontra as marcações e a calibração do campo pelo nome do arquivo, então **renomeie os dois vídeos novos**, que estão no Drive com o nome do celular:

| No Drive | Salvar em `videos/` como | Conteúdo | Uso |
|---|---|---|---|
| `campo_lateral.MOV` | `campo_lateral.MOV` | 1920×1080, 30 fps, 139 s, câmera na lateral | Base: marcação completa, calibração do campo, oclusão proposital |
| `IMG_1672.MOV` | `lateral_c.MOV` | 1920×1080, 30 fps, 124 s, mesma posição, outro dia | Base: marcação completa, calibração do campo, não usado no treino do score |
| `IMG_1671.MOV` | `lateral_b.MOV` | 3840×2160, 60 fps, 133 s | Teste qualitativo (sem marcação) |
| `campo_centro.MOV` | `campo_centro.MOV` | 1920×1080, 30 fps, câmera no meio-campo | Primeira fase do trabalho; saiu da análise final ([report 037](reports/037-novos-videos-da-lateral.md)) |

O `IMG_1521.MOV` do Drive é o mesmo arquivo que o `campo_lateral.MOV` (o original do celular), e o `campo_centro_low.mp4` é uma cópia reduzida usada só em comparações antigas.

Os vídeos foram gravados à noite, sob refletores, com um iPhone 15 **na mão**. O movimento da câmera é compensado por [`src/stabilize.py`](src/stabilize.py). O OpenCV lê os `.MOV` (HEVC) diretamente, sem conversão. Todo o processamento é feito com o quadro reduzido a 640 px de largura (640×360).

## Como rodar

Todos os comandos rodam a partir da raiz do repositório.

### Rastrear a bola

```bash
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --save-video
```

Use sempre `--scorer data/models/ball_scorer_campo_lateral.json`, inclusive nos outros vídeos. Sem ele, a trilha usa só o score do detector e acerta bem menos.

Saídas em `outputs/<vídeo>/` (ou `outputs/<tag>/` com `--tag`):

- `tracked.mp4`: medição aceita (azul), predição e região de busca (vermelho), estimativa e rastro (laranja), faixa "NO ESCURO" sem medição e, quando existe a calibração do campo, o minimapa com a velocidade em km/h;
- `track.csv`: estado da trilha, medição, estimativa, velocidade e homografia da estabilização, quadro a quadro;
- `track.json`: parâmetros, `pipeline_fps` (processamento), `wall_fps` (de ponta a ponta, com leitura e gravação) e a comparação com as marcações manuais (`vs_annotations`), quando o vídeo tem marcação.

Outros usos:

```bash
python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --save-video
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --metric --save-video   # filtro em metros (F2)
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --start 30 --end 60 --show   # janela ao vivo
python -m src.main 0 --scorer data/models/ball_scorer_campo_lateral.json --show                        # câmera ao vivo
```

Na janela (`--show`): `q` ou `ESC` sai e `espaço` pausa.

| Opção | Efeito | Padrão |
|---|---|---|
| `--sigma-a` | Aceleração não modelada (Σd): o compromisso entre filtro teimoso e nervoso | 2000 px/s² (F1), 40 m/s² (F2) |
| `--no-maneuver` | Desliga a detecção de manobra (Σd × 8 na predição seguinte a uma medição com d² > 3) | ligada |
| `--sigma-m` | Ruído da medição (Σm = σm² I) | 1,5 px |
| `--gate` | Probabilidade do χ² com 2 graus de liberdade da região de busca | 0,99 (d² ≤ 9,21) |
| `--max-dark` | Quadros só com predição antes de perder a trilha | 20 |
| `--metric` | Filtro em metros no plano do campo; Σm propagado pelo jacobiano da homografia | desligado |
| `--no-field` | Sem minimapa, mesmo com calibração | — |
| `--sequential` | Desliga o paralelismo (leitura, estabilização, detector e gravação em threads, [report 048](reports/048-desempenho-paralelismo.md)); o resultado é idêntico, só mais lento | — |
| `--no-stab` | Sem compensação da câmera | — |
| `--width` | Largura de processamento | 640 |
| `--start`, `--end` | Trecho do vídeo, em segundos | vídeo todo |

### Oclusão proposital (trecho do vídeo de demonstração)

```bash
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --start 100 --end 118 --max-dark 30 --save-video --tag oclusao_real
python -m src.main videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --start 100 --end 118 --max-dark 20 --save-video --tag oclusao_real_d20
```

Com 30, a trilha fica 28 quadros no escuro (quadros 3375–3402) e retoma a correção em 3403. Com 20, a trilha é perdida em 3395 e uma nova é confirmada em 3405. O padrão continua 20 porque, no vídeo inteiro do `lateral_c`, 30 acerta menos ([report 047](reports/047-revisao-windows-oclusao-real-e-relatorio.md)).

### Experimentos do enunciado (E1–E3)

Os três rodam só a trilha sobre as candidatas guardadas em `outputs/experiments/<vídeo>/replay_cache.pkl`. A primeira execução de cada vídeo processa o vídeo inteiro (alguns minutos); as seguintes levam segundos. O cache é refeito sozinho quando o detector ou o modelo do score mudam. Tabelas e gráficos vão para `outputs/experiments/<vídeo>/`.

```bash
# E1: detector bruto × medição aceita × estimativa (cobertura, acerto, tremor, atraso)
python -m experiments.e1_raw_vs_filtered videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json
python -m experiments.e1_raw_vs_filtered videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --metric

# E2: três σa (teimoso 300, intermediário 1000, nervoso 4000 px/s²) e o padrão adaptativo
python -m experiments.e2_sigma_a videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --sigma-a 300 1000 4000 --adaptive 2000:3:8

# E3: oclusão simulada de 10, 20 e 30 quadros, com max_dark 20 e 30, e oclusões naturais
python -m experiments.e3_occlusion videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --max-dark 20 30
```

Para o `lateral_c`, troque o vídeo e mantenha o mesmo `--scorer`. Ele também tem calibração do campo (`data/calib/lateral_c_field.json`), então roda com `--metric`.

Para varrer parâmetros da trilha sobre o mesmo cache:

```bash
python -m experiments.replay_tracker videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json --max-dark 15 20 25 30 --sigma-a 1000 2000
```

### Figuras e PDF do relatório

```bash
python -m report.figuras passos      # passos intermediários do detector
python -m report.figuras recortes    # recortes dos gráficos do E1 e do E2 (rode o E1 e o E2 antes)
python -m report.figuras oclusao     # oclusão proposital (rode antes o comando com --tag oclusao_real)
python -m report.figuras minimapa    # campo virtual (rode antes o lateral_c com --tag fig_minimapa)
cd report && pdflatex relatorio && bibtex relatorio && pdflatex relatorio && pdflatex relatorio
```

### Vídeo de demonstração

```bash
python -m report.video_demo   # gera outputs/video_demo/kalman_fc_demo.mp4 (1280×720, ~1:30)
```

O script só junta os `tracked.mp4` já gravados, com legendas e câmera lenta. Os comandos que geram esses clipes estão no topo de [`report/video_demo.py`](report/video_demo.py).

## Ferramentas

| Comando | Para quê |
|---|---|
| `python -m tools.annotate videos/<vídeo>.MOV --every 5` | Marcação manual da bola. Clique esquerdo: bola; clique direito: bola invisível; `x`: centro ambíguo; `n`: próximo quadro sem marcação; `ESC`: salva e sai. Lista de teclas no topo de [`tools/annotate.py`](tools/annotate.py). Salva em `data/annotations/<vídeo>.csv`, em px do vídeo original |
| `python -m tools.analyze_video videos/<vídeo>.MOV --save-video` | Só o detector: candidatas por quadro, máscaras intermediárias (`debug_grid.jpg`) e, com marcação, o recall |
| `python -m tools.stabilize_video videos/<vídeo>.MOV --save-video` | Só a estabilização: homografias, mosaico e vídeo estabilizado para conferência |
| `python -m tools.mark_landmarks videos/<vídeo>.MOV` | Marcação interativa dos marcos do campo no quadro 0 (traves, pé dos pilares da parede), com lupa. A tecla `c` calibra na hora e mostra o erro de cada ponto. Salva em `data/calib/<vídeo>_landmarks.json` a cada clique |
| `python -m tools.calibrate_field videos/campo_lateral.MOV` | Pose da câmera a partir das traves e paredes (`data/calib/<vídeo>_landmarks.json`), com a K do iPhone 15. Gera `data/calib/<vídeo>_field.json` e `field_overlay.jpg` para conferência |

## Outros experimentos

Cada um está descrito no report indicado.

| Script | Report |
|---|---|
| `experiments/candidate_features.py`: detectores (HSV, LoG, SimpleBlob) e atributos das candidatas; treina a regressão logística do score | [007](reports/007-candidatos-falsos-e-detectores.md), [015](reports/015-falsos-positivos-de-pele-e-cor-da-bola.md) |
| `experiments/svm_scorer.py`: SVM linear sobre os mesmos atributos (o modelo padrão) | [046](reports/046-svm-linear-no-score-combinado.md) |
| `experiments/sigma_m.py`: ruído de medição medido nos vídeos | [004](reports/004-filtro-de-kalman.md) |
| `experiments/track_diagnostics.py`: régua de diagnóstico de uma trilha (ganho em regime, saltos, episódios no escuro) | [011](reports/011-regua-de-diagnostico-da-trilha.md) |
| `experiments/skin_check.py`: pele × cor da bola | [015](reports/015-falsos-positivos-de-pele-e-cor-da-bola.md) |
| `experiments/segmentation_ablation.py`: variantes da segmentação do branco | [042](reports/042-segmentacao-do-branco-nos-dois-videos.md) |
| `experiments/guided_search.py`: busca local por correlação dentro da região de busca | [043](reports/043-deteccao-guiada-pelo-kalman.md) |
| `experiments/sweep_tracker.py`: primeira varredura de σa × gating | [005](reports/005-gating-e-trilha.md) |

O branch `experimentos` guarda tentativas de detectar a bola no ar e de retomar a trilha após chutes (reports 019–036). Nenhuma delas entrou no pipeline.

## Estrutura

```
src/
  main.py           pipeline completo (arquivo ou câmera)
  video.py          leitura de vídeo/câmera e redimensionamento
  stabilize.py      homografia quadro -> referência (Shi-Tomasi + Lucas-Kanade + RANSAC, correção por ORB)
  detector.py       detector da bola: grama, borda do campo, branco em vários limiares, morfologia, forma
  motion_cue.py     movimento de cada candidata com a câmera compensada
  lss.py            auto-similaridade local (Shechtman & Irani, 2007)
  scoring.py        score das candidatas (classificador linear: SVM ou regressão logística)
  kalman.py         filtro de Kalman (predição e correção em NumPy) e modelo de velocidade constante
  gating.py         região de busca: Mahalanobis, limiar χ², elipse
  tracker.py        trilha: busca, tentativa, rastreando, no escuro, perda; manobra; desordem estática
  viz.py            sobreposições nas cores da aula
  field.py          pose da câmera por marcos, homografia do chão, jacobiano (filtro em metros)
  minimap.py        campo virtual com a bola, o rastro e a velocidade
  evaluation.py     comparação com as marcações (raio de 10 px)
  synthetic.py      sequências sintéticas para testar o filtro sem vídeo
  blob_detector.py  LoG e SimpleBlobDetector, só para comparação
  motion.py         movimento global da câmera (diagnóstico)
tools/              marcação manual, análise do detector, estabilização, calibração do campo
experiments/        E1–E3 e os demais experimentos (tabela acima)
tests/              testes automatizados (filtro × OpenCV, gating, trilha, detector, estabilização, campo, experimentos)
data/
  annotations/      marcações manuais: campo_lateral e lateral_c completos; campo_centro (primeira fase)
  calib/            marcos e calibração do campo
  models/           modelos do score (ball_scorer_campo_lateral.json = SVM; ..._logistica.json; ..._campo_centro.json, antigo)
report/             relatório em LaTeX (modelo SBC), figuras e o script que as gera
reports/            registro das decisões técnicas (001–047)
```
