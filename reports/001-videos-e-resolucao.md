# 001 — Vídeos originais (.MOV 1080p) e processamento em 640 px

**Data:** 21/11/2026

## Contexto

Os primeiros vídeos de teste chegaram como `.mp4` de 848×480 (`campo_lateral_low.mp4` e `campo_centro_low.mp4`). Nessa resolução, a bola no fundo do campo fica com uns 5 px. Depois chegaram os originais do celular.

| Arquivo | Resolução | Codec | fps | Quadros | Duração |
|---|---|---|---|---|---|
| `campo_lateral.MOV` | 1920×1080 | HEVC | 29,994 | 4169 | 139,0 s |
| `campo_centro.MOV` | 1920×1080 | HEVC | 29,994 | 3722 | 124,1 s |
| `campo_*_low.mp4` | 848×480 | H.264 | 29,99 | iguais | iguais |

## Decisão

1. **Usar os `.MOV` originais como fonte, sem converter.**
   - **Leitura:** o OpenCV 5.0 (pip, com FFmpeg) lê HEVC direto, decodificando ~180 fps em 1080p.
   - **Mesmos quadros:** os `.MOV` têm o mesmo número de quadros dos `_low`, então os índices batem.
2. **Processar em 640 px de largura**, mantendo a proporção: 1920×1080 → 640×360.
   - O enunciado pede 640×480 a ≥ 15 fps; como o vídeo é 16:9, 640×360 é o equivalente (até menos pixels).
3. **Marcações em pixels do vídeo original.** Cada ferramenta converte para a sua resolução de processamento.

## Alternativas

- **Continuar com os `_low`:** descartado.
  - **Recorte com zoom:** os `_low` são recortes do original, com campo de visão menor. Isso apareceu na comparação lado a lado do quadro 3708: o `.MOV` mostra bem mais parede e gol.
  - **Resolução:** a bola fica menor no fundo do campo.
- **Converter os .MOV para H.264:** desnecessário, porque a leitura direta funciona e é rápida.
- **Processar em resolução maior** (1280 px): fica como opção para um modo "recorte guiado" (seção 5.4 do escopo). O detector a 1280 roda a ~60 fps contra ~300 fps a 640.

## Evidência

As cores do `.MOV` vêm mais claras e menos saturadas que as do `_low` (mediana HSV da grama na mesma cena):

| | H | S | V |
|---|---|---|---|
| `.MOV` lateral | 35 | 101–103 | 133–135 |
| `_low` lateral | 36 | 126 | 105 |
| `.MOV` centro | 38 | 96–106 | 108–139 |
| `_low` centro | 40 | 137 | 89 |

Isso obrigou a tornar adaptativos os limiares de "branco" do detector (ver [002](002-detector.md)).

## Consequências

- O README lista os `.MOV` como vídeos principais; os `_low` ficam só para comparação.
- Os vídeos ficam fora do git (`videos/` no `.gitignore`), com link para o Google Drive no README.
- A bola mede de ~3 a ~30 px de diâmetro em 640 px de largura, dependendo da distância e do borrão de movimento.

## Revisão (23/11) — nomes dos originais no macOS

Os arquivos locais chegaram com os nomes do celular. A leitura direta com OpenCV confirmou a resolução de 1920×1080, ~29,994 fps e a contagem de quadros da tabela acima. As durações abaixo vêm de `n_frames / fps`.

| Original | Nome usado pelo projeto | Quadros | Duração |
|---|---|---:|---:|
| `IMG_1521.MOV` | `campo_lateral.MOV` | 4169 | 138,99 s |
| `IMG_1522.MOV` | `campo_centro.MOV` | 3722 | 124,09 s |

O comando abaixo confere os arquivos após a renomeação.

```bash
for video in videos/campo_lateral.MOV videos/campo_centro.MOV; do
  .venv/bin/python -c 'import sys; from src.video import open_video, video_info; c = open_video(sys.argv[1]); i = video_info(c, sys.argv[1]); print(i, i.duration, c.read()[0]); c.release()' "$video"
done
```

Os nomes do projeto permitem localizar as marcações, a calibração e os modelos que os experimentos buscam pelo nome-base. No `src.main`, o modelo continua sendo fornecido por `--scorer`. Também seria possível fornecer `--annotations` e `--field` ao pipeline com os nomes da câmera, mas os experimentos ainda procurariam arquivos pelo nome-base original. A renomeação preserva o conteúdo e a indexação dos quadros.

## Revisão (06/12) — novos vídeos da lateral

Em 06/12 o Gabriel gravou dois vídeos novos da lateral, com o gol à esquerda. Os nomes vieram do celular e foram trocados para nomes do projeto, sem recodificar. O conteúdo e a numeração dos quadros não mudaram. Valores lidos com OpenCV 5.0:

| Original | Nome usado pelo projeto | Resolução | fps | Quadros | Duração |
|---|---|---|---:|---:|---:|
| `IMG_1671.MOV` | `lateral_b.MOV` | 3840×2160 (HEVC) | 59,924 | 7976 | 133,1 s |
| `IMG_1672.MOV` | `lateral_c.MOV` | 1920×1080 (HEVC) | 29,994 | 3715 | 123,9 s |

O `lateral_b` também é processado a 640×360. A conversão das marcações continua sendo `pw / largura_original`, que agora vale 640 / 3840. A decodificação sequencial em CPU ficou em ~108 quadros/s no 4K e ~456 quadros/s no 1080p. Decisão de uso dos vídeos no [report 037](037-novos-videos-da-lateral.md).

## Revisão (06/12) — desempenho em 853×480 (requisito de 640×480)

**Contexto.** O enunciado pede ≥ 15 fps com vídeo 640×480. Os vídeos são 16:9, e o pipeline processa a 640×360 (230 mil pixels por quadro, contra 307 mil do 640×480).

**Decisão.** O pipeline continua em 640×360: todos os números de referência e os parâmetros em px estão nessa escala. Para cumprir o requisito sem deformar a imagem, o desempenho é medido também a **853×480**. Essa resolução mantém o 16:9, tem 410 mil pixels por quadro (33% a mais que 640×480) e é, portanto, uma carga maior que a do enunciado.

**Alternativas descartadas.**
- **Redimensionar 16:9 para 4:3:** achata a bola, e a circularidade é filtro do detector e atributo do score. Mudaria o que está sendo medido.
- **Recortar o centro em 4:3** (1440×1080 → 640×480): não deforma, mas corta as laterais do campo, onde a bola passa.

**Evidência.** Os dois vídeos inteiros, em F1, com score e sem campo, num Apple M6 (CPU, 12 núcleos). `pipeline_fps` é o `track.json` (estabilização, detector, score e Kalman, sem leitura nem desenho). "Ponta a ponta" inclui a decodificação HEVC do original e o redimensionamento, sem gravar vídeo.

```bash
python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --width <640|853> --tag fps_<v>_<w>
```

| Vídeo | Largura | Processamento | Ponta a ponta | Estimativa na bola |
|---|---:|---:|---:|---:|
| `campo_lateral` | 640 | 75,9 fps | 67,2 fps | 81,7% |
| `campo_lateral` | 853 | 52,8 fps | 43,4 fps | 76,0% |
| `lateral_c` | 640 | 71,1 fps | 61,9 fps | 70,6% |
| `lateral_c` | 853 | 50,2 fps | 41,3 fps | 63,6% |

**Consequências.**
- Mesmo com mais pixels que 640×480, o pipeline roda a **41–43 fps de ponta a ponta**, perto de 3× o mínimo de 15 fps.
- A taxa de acerto cai a 853 (81,7 → 76,0% e 70,6 → 63,6%). O detector, o score e a estabilização se ajustam à largura (`scale = w / 640`, e a estabilização trabalha internamente a 640). O que não se ajusta:
  - **a régua:** o raio de acerto de 10 px a 853 equivale a 7,5 px a 640. Com o raio proporcional (13,3 px), o acerto vai a 78,0% (CL) e 66,9% (LC). A régua explica cerca de 2–3 pontos;
  - **a trilha:** os parâmetros do `TrackerParams` são fixos em px (σa = 2000 px/s², σm = 1,5 px, σv0, teto da porta de 60 px, célula de desordem, raio de bola parada). A 853 eles valem 1,33× menos em escala de imagem: o filtro fica mais teimoso e a porta mais estreita. É o provável resto da queda (cerca de 4 pontos), não verificado separadamente. A medida a 853 serve **só para o desempenho**; os resultados de acerto do relatório continuam a 640×360.
- No relatório, dizer: "os vídeos são 16:9; processamos a 640×360 e medimos também a 853×480, com mais pixels que 640×480".
