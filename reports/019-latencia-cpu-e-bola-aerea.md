# 019 — Latência na CPU e detecção de bola aérea

**Data** 23/11/2026

## Contexto

A taxa de processamento em `track.json` exclui leitura, sobreposições e minimapa. Para vídeo a 30 Hz, interessam os percentis do tempo até formar a imagem de cada quadro. A dupla também relatou perda de detecção nos chutes aéreos.

## Evidência de latência

Primeiros 30 s de cada original, 899 quadros por vídeo. OpenCV 5.0.0.93 no macOS arm64, OpenCL desligado, backend FFmpeg sem aceleração de vídeo (`CAP_PROP_HW_ACCELERATION == 0`). F1, score do próprio vídeo, processamento a 640×360, sobreposições e minimapa. O relógio começa antes da leitura e termina na chamada que receberia a imagem para exibição. A imagem foi renderizada em memória. A medição exclui o sensor, as filas de captura, a janela, o monitor e a gravação em disco.

| Vídeo | Média | P50 | P95 | P99 | Máximo | Acima de 33,33 ms |
|---|---:|---:|---:|---:|---:|---:|
| Lateral | 9,05 ms | 7,84 ms | 13,93 ms | 17,18 ms | 87,64 ms | 1 / 899 |
| Centro | 8,61 ms | 7,66 ms | 14,06 ms | 16,59 ms | 82,82 ms | 1 / 899 |

A estabilização consumiu em média 3,4–3,6 ms. O detector, 1,4–1,5 ms. A atualização da trilha, incluindo Kalman e associação, consumiu 0,03–0,04 ms. As duas rotinas de desenho somaram em média 0,57–0,92 ms. As saídas locais estão em `outputs/macos_latencia_{lateral,centro}.log`.

O trecho abaixo reproduz a medição total. Execute uma vez por vídeo mudando `view`.

```bash
.venv/bin/python - <<'PY'
import sys
from time import perf_counter

import cv2
import numpy as np
import src.main as app

view = 'lateral'
cv2.ocl.setUseOpenCL(False)
read_frames = app.frames
times = []
started = 0.0

def timed_frames(*args, **kwargs):
    global started
    iterator = iter(read_frames(*args, **kwargs))
    while True:
        started = perf_counter()
        try:
            yield next(iterator)
        except StopIteration:
            return

def rendered(name, image):
    times.append((perf_counter() - started) * 1000)

app.frames = timed_frames
cv2.imshow = rendered
cv2.waitKey = lambda delay: -1
cv2.destroyAllWindows = lambda: None
sys.argv = ['src.main', f'videos/campo_{view}.MOV', '--scorer',
            f'data/models/ball_scorer_campo_{view}.json', '--show',
            '--end', '30', '--tag', f'macos_latencia_{view}']
app.main()
print(len(times), np.mean(times), np.percentile(times, (50, 95, 99, 100)),
      sum(t > 1000 / 30 for t in times))
PY
```

## Evidência de detecção

Nos quadros marcados da metade de teste, testamos cada variante de `BallDetector.detect` sobre a mesma imagem a 640×360. Candidato correto significa centro a até 10 px da marcação. Os candidatos restantes contam como falsos. A variante sem anel usa `DetectorParams(ring_grass_min=0)`. A variante de imagem inteira também usa `field_margin=1000`, mantendo brancura, morfologia, área e circularidade.

| Vídeo | Quadros marcados visíveis no teste | Padrão, com candidato na bola | Sem anel de grama | Sem anel e sem máscara do campo |
|---|---:|---:|---:|---:|
| Lateral | 237 | 159 | 187 | 182 |
| Centro | 353 | 238 | 274 | 248 |

Tirar apenas o anel subiu os falsos de 7,64 para 10,10 por quadro no lateral e de 3,34 para 5,61 no centro. Nos **25 quadros anotados acima da borda estimada da grama por mais de 10 px**, as três variantes geraram zero candidatos na bola. Esse recorte de imagem não equivale a uma anotação de altura. A inspeção de 12 recortes no original mostrou bola sobre parede ou rede, frequentemente borrada. Exemplos em torno de 2:10 no lateral e 1:51 no centro.

### Prova de conceito de geração por movimento

Os 25 quadros do recorte acima foram avaliados sem usar a marcação para propor candidatos. Para cada quadro `i`, o fundo foi a mediana dos quadros `i−3`, `i−6` e `i−9`, alinhados ao quadro atual com `H[i]⁻¹ @ H[j]` do cache de replay. Aplicou-se Gaussiana 5×5 ao quadro atual e ao fundo, diferença absoluta com máximo entre canais e limiar 30. A máscara retém a região acima da borda estimada da grama, recebe fechamento 3×3 e vira componentes conectados. Mantêm-se componentes com área de 6–900 px² e razão de aspecto até 4. O centroide de cada componente entra na avaliação a 10 px.

| Recorte | Quadros | Candidato na bola | Falsos por quadro |
|---|---:|---:|---:|
| Lateral, teste | 6 | 6 | 15,67 |
| Centro, treino | 10 | 9 | 8,10 |
| Centro, teste | 9 | 8 | 11,11 |

Houve candidato correto em **23/25** quadros do recorte e **14/15** na metade de teste. O volume de falsos mostra a necessidade de classificar e associar os candidatos. A prova de conceito rodou sobre quadros selecionados, com homografias já calculadas. Ainda faltam a avaliação de uma trilha causal completa, a latência adicional e uma amostra maior de chutes. Os dados da comparação estão em `outputs/macos_chute_{lateral,centro}.csv` e `outputs/macos_movimento_aereo_{lateral,centro}.log`.

## Decisão para o próximo experimento

Avaliar a diferença temporal compensada como gerador complementar de candidatos em F1. Comparar a busca por movimento numa região derivada da covariância com uma busca mais aberta na recuperação. Classificar os candidatos pela aparência e pelo movimento. A separação entre bola e falsos pode usar um histograma com branco definido por saturação e valor e várias vistas da estampa colorida. Use a fração de grama e o tamanho esperado como evidências suaves no modo aéreo. Meça cobertura de bola aérea, falsos por quadro, aceitação de falsos pelo rastreador, tempo de retomada e P95/P99 de latência.

## Alternativas comparadas ou consideradas

- Afrouxar globalmente as restrições de grama aumentou os falsos. No recorte acima da borda, a brancura, a segmentação e a forma ainda impediram que as variantes recuperassem a bola.
- LoG e SimpleBlob já foram comparados como geradores gerais no [report 007](007-candidatos-falsos-e-detectores.md). Um blob obtido de diferença temporal tem um sinal de entrada diferente, o que justifica testá-lo em regiões candidatas.
- Aumentar o ruído do Kalman após um chute afeta o gating e a correção dos candidatos disponíveis. A comparação dos 25 quadros isolou falhas anteriores a essa etapa.

## Consequências

O processamento da versão atual cabe na cadência de 30 Hz na quase totalidade dos quadros medidos. Para caracterizar a latência de uma câmera ao vivo até a tela é preciso medir nessa configuração. A homografia de F2 supõe `Z=0`. Para uma bola aérea, sua saída é a interseção do raio com o chão e pode deslocar o ponto e distorcer a velocidade. A detecção pode ser avaliada primeiro em F1, em pixels da imagem estabilizada.
