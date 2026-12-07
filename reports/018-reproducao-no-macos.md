# 018 — Reprodução local no macOS

**Data** 23/11/2026

## Contexto

O repositório veio com os dois vídeos originais, as anotações, as calibrações e os modelos. A identificação dos vídeos pela contagem de quadros está no [report 001](001-videos-e-resolucao.md). A reprodução foi feita em macOS arm64 com Python 3.12.16 numa `.venv` na raiz.

Os comandos abaixo criam o ambiente local com a versão selecionada e rodam a suíte.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt 'opencv-python==5.0.0.93'
.venv/bin/python -m pytest -q
```

## Evidência

### Testes

| Versão de `opencv-python` | `python -m pytest -q` |
|---|---|
| 5.1.0.95 | 65 passaram, 1 falhou. `test_recovers_known_camera_motion` chegou a 2,06 px de erro máximo, acima do limite de 2,00 px. |
| 5.0.0.93 | 66 passaram. |

### Pipeline completo

Os quatro comandos foram executados com OpenCV 5.1.0.95. O diagnóstico calcula as mesmas métricas do [report 006](006-estado-atual-e-proximos-passos.md). A estimativa conta como acerto quando fica a até 10 px da marcação, entre os quadros marcados com a bola visível.

```bash
for view in lateral centro; do
  /usr/bin/time -p .venv/bin/python -m src.main "videos/campo_${view}.MOV" \
    --scorer "data/models/ball_scorer_campo_${view}.json" --save-video --tag "macos_${view}_F1"
  /usr/bin/time -p .venv/bin/python -m src.main "videos/campo_${view}.MOV" \
    --scorer "data/models/ball_scorer_campo_${view}.json" --save-video --metric --tag "macos_${view}_F2"
done
.venv/bin/python -m experiments.track_diagnostics macos_lateral_F1 macos_lateral_F2 macos_centro_F1 macos_centro_F2
```

`pipeline_fps` mede estabilização, detecção, classificação dos candidatos e atualização da trilha. Para medir a execução inteira, incluindo leitura, renderização, gravação e inicialização, divida os quadros pelo tempo `real`.

| Vídeo e modo | Quadros | Na bola, referência teste / todo | Na bola, macOS 5.0 teste / todo (replay E1) | Na bola, macOS 5.1 teste / todo | Medições aceitas com bola invisível (5.1) | FPS interno / ponta a ponta (5.1) |
|---|---:|---:|---:|---:|---:|---:|
| Lateral F1 | 4169 | 71,7 / 77,8% | 73,4 / 81,0% | 79,7 / 84,3% | 2 | 163,7 / 70,3 |
| Lateral F2 | 4169 | 73,8 / 78,6% | 73,8 / 81,0% | 81,0 / 85,1% | 2 | 124,9 / 52,6 |
| Centro F1 | 3722 | 68,3 / 73,6% | 70,0 / 74,1% | 70,8 / 76,1% | 1 | 129,3 / 51,1 |
| Centro F2 | 3722 | 71,1 / 76,8% | 71,4 / 77,0% | 69,7 / 76,8% | 1 | 156,9 / 63,2 |

Os quatro MP4 foram reabertos e verificados no primeiro e no último quadro. Parte das medições de tempo coincidiu com a execução dos experimentos e dos testes, então os valores de FPS descrevem esta execução local, com variação de carga entre rodadas. As execuções com OpenCV 5.1 ocorreram antes da troca da versão padrão na `.venv`.

### Experimentos obrigatórios

E1, E2 e E3 rodaram nos dois vídeos e nos dois modos com `opencv-python==5.0.0.93`. Os experimentos compartilham a coleta de candidatos em `outputs/experiments/<vídeo>/replay_cache.pkl`.

```bash
export MPLBACKEND=Agg
for video in videos/campo_lateral.MOV videos/campo_centro.MOV; do
  .venv/bin/python -m experiments.e1_raw_vs_filtered "$video"
  .venv/bin/python -m experiments.e1_raw_vs_filtered "$video" --metric
  .venv/bin/python -m experiments.e2_sigma_a "$video" --sigma-a 300 1000 4000 --adaptive 2000:3:8
  .venv/bin/python -m experiments.e2_sigma_a "$video" --metric --sigma-a 10 40 150 --adaptive 40:3:16
  .venv/bin/python -m experiments.e3_occlusion "$video" --max-dark 20 30
done
```

- E1, lateral F1, vídeo todo. Detector bruto a 68,4% na bola, estimativa a 81,0%. A cobertura passou de 71,0% para 93,1%. Nos trechos com medição, o tremor mediano caiu de 0,71 px para 0,57 px. Referência em [016](016-e1-trajetoria-crua-x-filtrada.md).
- E2, lateral F1. O ganho de posição em regime foi 0,48 / 0,70 / 0,90 para σa de 300 / 1000 / 4000 px/s². O tremor mediano das estimativas foi 0,28 / 0,47 / 0,63 px, respectivamente. Referência em [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md).
- E3, lateral F1, com `max_dark=20` e remoção apenas dos candidatos perto da bola. Foram simuladas 27 / 21 / 21 oclusões de 10 / 20 / 30 quadros. A bola foi reaceita na mesma trilha em 96,3% / 71,4% / 0,0% dos casos. Referência em [017](017-e3-oclusao.md).

### Diferença entre versões

No mesmo Mac, a troca do pacote do OpenCV alterou os bytes da imagem BGR nos oito quadros amostrados dos originais (0, 600, 1800 e 3600 de cada vídeo, lidos com `VideoCapture`). Os dois pacotes usaram o backend FFmpeg e tinham versões distintas de `libavcodec` (61.19.101 e 63.1.102 em OpenCV 5.0 e 5.1). O detector usa limiares de cor, e a estabilização também depende dos pixels decodificados. A amostra estabelece que muda a entrada do pipeline, mas não mede quanto da diferença final vem de cada etapa.

## Decisão

Usar `opencv-python==5.0.0.93` como versão local da `.venv` para partir de uma suíte que passa. As métricas históricas permanecem no report 006 com o ambiente em que foram geradas. Para fechar os números da entrega, a dupla deve rodar os experimentos e gerar o material de demonstração com uma versão acordada e registrar o ambiente junto aos valores.

## Alternativas consideradas

- Continuar localmente com o OpenCV 5.1 instalado pela faixa aberta de `requirements.txt`. Ele processa os vídeos, mas deixa a falha no teste de estabilização.
- Alterar o limite do teste ou os parâmetros do estabilizador. Seria uma mudança de comportamento ou de critério sem evidência de que o projeto precise dela para entregar.

## Consequências

- Os vídeos de saída têm 1100×360 no lateral e 1014×360 no centro, com o minimapa. O processamento foi a 640×360. Para declarar uma medida em 640×480, é preciso medir nessa resolução e descrever o tratamento da proporção do vídeo.
- O trecho em `outputs/macos_exemplo_5_0/tracked.mp4`, exportado com `--end 26` em F1, mostra uma falha de detecção entre os quadros 697 e 709. A trilha volta a receber medições no quadro 710. Esse trecho ilustra a recuperação do pipeline com a bola visível segundo o diagnóstico do E3.
- Os caches de replay atuais são do OpenCV 5.0. A validação do cache considera o modelo de score e a largura, por isso é preciso recriar o cache se repetir os experimentos em outra versão do OpenCV.
