# 048 — Desempenho: cálculos repetidos no detector e etapas independentes em paralelo

Data: 08/12/2026.

## Contexto

Neste Mac (Apple M6) o pipeline com vídeo de saída rodava a ~62–67 fps de ponta a ponta. No Windows da dupla (Intel Core i5-11400F), o [047](047-revisao-windows-oclusao-real-e-relatorio.md) mediu 30,5 fps de ponta a ponta a 640 px e 24,4 a 853 px, com o detector em ~18 ms por quadro. O enunciado pede ≥ 15 fps a 640×480, então ainda passa, mas sem folga. A dupla pediu para otimizar com numpy e com threads para as etapas independentes.

Tempo por etapa (lateral_c, 900 quadros, OpenCV sem paralelismo interno, script de perfil no scratchpad da sessão):

| Etapa | ms/quadro | % |
|---|---:|---:|
| Detector | 7,65 | 41 |
| Estabilização (fluxo óptico LK ida e volta, ~500 cantos) | 4,82 | 26 |
| Leitura (decodificação HEVC 1080p) + redimensionamento | 2,37 | 13 |
| Score (LSS + atributos) | 1,12 | 6 |
| Conversão para L*a*b* | 0,88 | 5 |
| Desenho | 0,87 | 5 |
| Gravação do vídeo | 0,74 | 4 |
| Movimento compensado | 0,19 | 1 |
| **Kalman + trilha** | **0,04** | **0,2** |

O filtro de Kalman não é gargalo. Dentro do detector, o perfil (`cProfile`) mostrou dois cálculos desnecessários: a mediana de S e V da grama era refeita em cada um dos 4 limiares de branco, e o balanço de branco era aplicado (multiplicação, corte e conversão para HSV) no quadro inteiro, embora só seja usado nos discos das candidatas para o `cool`.

## Decisão

Duas mudanças, as duas com **resultado idêntico** ao anterior:

1. **Detector sem trabalho repetido** (`src/detector.py`):
   - `grass_stats` calcula as medianas da grama uma vez por quadro, e os 4 limiares reusam;
   - os ganhos do balanço de branco continuam sendo do quadro inteiro, mas o balanço e a conversão para HSV são aplicados só no recorte de cada candidata (`BallDetector._cool`). Como as duas operações são pixel a pixel, o `cool` é o mesmo.
2. **Etapas independentes em paralelo** (`src/main.py`, `src/video.py`):
   - a leitura do vídeo roda numa thread e entrega os quadros adiantados por uma fila (`prefetch`);
   - estabilização, detector e conversão para L*a*b* dependem só do quadro e rodam ao mesmo tempo (`ThreadPoolExecutor` com 3 threads);
   - a gravação do vídeo de saída roda numa thread (`AsyncWriter`);
   - score, Kalman, desenho e o registro seguem em ordem no laço principal, porque dependem das etapas anteriores (o Kalman depende do quadro anterior).
   - O OpenCV libera o GIL do Python nas funções pesadas (decodificação, fluxo óptico, morfologia, componentes conexos), então as threads usam outros núcleos.
   - `--sequential` desliga o paralelismo, para comparação.

## Alternativas

- **Lab só nos recortes das candidatas (para o LSS):** descartada. O LSS usa `warpAffine` com borda replicada; recortar poderia mudar a interpolação nas bordas. A conversão do quadro inteiro foi para a rodada paralela, sem custo no caminho crítico.
- **Medianas por amostra mais esparsa, menos cantos na estabilização, LK em resolução menor:** não feitas, porque mudam os resultados e exigiriam refazer E1–E3. Ficam como opção se faltar desempenho no outro computador.
- **Processos em vez de threads:** desnecessário, porque o trabalho pesado é do OpenCV, que libera o GIL; processos exigiriam copiar os quadros entre eles.

## Evidência

Detector isolado, 300 quadros de cada vídeo: 7,6 → 6,0 ms/quadro, com as 4250 (CL) e 3345 (LC) candidatas idênticas em todos os atributos.

Pipeline completo com vídeo de saída, F1, vídeo inteiro, neste Mac:

```bash
python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video [--sequential] --tag otim_<seq|par>_<v>
```

| Vídeo | Antes (ponta a ponta) | Sequencial, com detector otimizado | **Paralelo** | Estimativa na bola |
|---|---:|---:|---:|---:|
| `campo_lateral` | ~67 fps | 72,2 fps | **94,5 fps** | 81,2% (igual) |
| `lateral_c` | ~62 fps | 64,5 fps | **89,5 fps** | 71,2% (igual) |

"Antes" é a medição de 07/12 sem gravar vídeo (revisão do [001](001-videos-e-resolucao.md)); com gravação era menor. Os `track.csv` sequencial e paralelo são idênticos byte a byte, e iguais aos de antes da otimização. 86 testes (novos: `tests/test_video.py` e o teste do `cool` no recorte).

## Consequências

- O [047](047-revisao-windows-oclusao-real-e-relatorio.md) apontou como candidatos o balanço de branco sobre uma amostra e o LSS só nas candidatas que ainda podem passar; aqui foi feito o que não muda resultado. Os números do relatório (047, Windows) continuam válidos, porque as trilhas são idênticas; só o fps muda.

- Ganho de ~40% de ponta a ponta neste Mac, sem mudar nenhum resultado. Num processador comum o ganho relativo deve ser parecido ou maior, se ele tiver 4 ou mais núcleos, mas **não foi medido**: a tentativa de simular com os núcleos de eficiência do Mac (`taskpolicy -c background`) também reduz a prioridade do processo e não serve de referência (14 → 17 fps).
- No computador comum, o gargalo provável é a decodificação HEVC 1080p em software. Se ainda faltar desempenho, a saída é usar como entrada o vídeo já reduzido a 640 px de largura (que é o que o enunciado descreve: vídeo 640×480).
- A dupla precisa medir no outro computador: `python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video` e comparar com `--sequential` (campo `wall_fps` do `track.json`).
