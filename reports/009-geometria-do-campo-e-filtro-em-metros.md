# 009 — Geometria do campo, filtro em metros (F2) e minimapa

**Data:** 22/11/2026

**Código:** `src/field.py`, `src/minimap.py`, `tools/calibrate_field.py`, `src/main.py` (`--metric`, `--field`)

**Dados:**

- `data/calib/<vídeo>_landmarks.json` (marcos e opções de calibração);
- `data/calib/<vídeo>_field.json` (calibração resultante).

**Testes:** `tests/test_field.py`

## Contexto

O "campo virtual" é a proposta da dupla, não o mínimo do enunciado. Para levar a bola da imagem para metros é preciso a **homografia do chão**.

**O que tínhamos:**

- as medidas do Gabriel: escanteio → trave 5 m, trave → trave 3 m, escanteio a escanteio 13 m;
- a calibração de Zhang do iPhone 15 (fotos HEIC 4284×5712, retrato): fx = 4389,5, fy = 4393,5, cx = 2144,2, cy = 2846,2, k1 = 0,155, k2 = −0,540, RMSE de 1,6 px;
- a matriz do ARKit para quadros de 1920×1440, com f ≈ 1478 px.

**Problema:** todos os pontos medidos estão **na linha do gol** (colineares). Com pontos alinhados não se obtém a homografia do chão.

## Decisão

**1. Mundo:**

- X na linha do gol: escanteios em X = 0 e X = 13, traves em X = 5 e X = 8;
- Y entrando no campo;
- Z para cima.

O sistema é destro: olhando para o gol de dentro do campo, X cresce para a esquerda.

**2. Calibração por pose da câmera** (`src/field.calibrate`), e não por homografia de 4 pontos. Com K conhecida, estimamos R e t por mínimos quadrados no erro de reprojeção, usando marcos com geometria conhecida mesmo sem medida:

- **bases das traves:** pontos 3D conhecidos;
- **topos das traves:** altura h do travessão, uma **incógnita compartilhada**;
- **eixo da trave:** X e Y fixos, Z livre (é vertical);
- **base da parede lateral:** perpendicular à linha do gol (X fixo, Y livre);
- **base do muro do fundo:** paralela à linha do gol (Y = d, incógnita compartilhada).

O resultado é H_mundo→imagem = K [r1 r2 t].

**Como os marcos foram obtidos:** as traves foram medidas por inspeção ampliada do quadro 0 (recortes de 5–6× com régua de pixels); as paredes, por uma reta RANSAC na borda da grama. A ferramenta interativa para a dupla refinar os marcos fica como próximo passo.

**3. Distância focal do vídeo: f = 1743 px**, estimada na cena do lateral, e não os 1477 px derivados das fotos.

- **Derivação a partir das fotos:** paisagem, largura total do sensor 5712 → 1920, recorte 16:9 → f ≈ 1476 px, coerente com o ARKit (~1478 px).
- **Na cena** (lateral, bem condicionado), com f livre: f = **1743 px**, erro de reprojeção de 2,28 px. Com f = 1477 fixo, o erro é de 3,62 px.
- **Interpretação:** o vídeo usa um recorte ~18% maior que as fotos, compatível com a estabilização eletrônica do iPhone.
- **Checagem pelo tamanho da bola** (diâmetro detectado / esperado para 0,22 m na posição calibrada, bolas verdadeiras do lateral): 1,10 com f = 1477; 1,04 com f = 1743. O borrão aumenta o diâmetro detectado, então o teste é só indicativo, mas favorece o f maior.

**4. Distorção desprezada.** A base da parede lateral, de x = 800 a 1900 px, é reta na imagem: resíduo de 1,45 px, flecha de ~3 px. Os coeficientes das fotos (k1 = 0,155) curvariam bastante as bordas. O iPhone já corrige a distorção no vídeo.

**5. Bola no plano Z = 0,11 m** (o raio), não no gramado. O centro detectado da bola está a essa altura; projetá-lo em Z = 0 jogava bolas encostadas na parede para "atrás da parede" (no lateral, 128 de 353 bolas caíam em X < 0 antes da correção).

**6. Vídeo do centro: calibração com priors.**

- **Por que só as traves não bastam:** elas ficam num plano quase de frente para a câmera; a pose não fica determinada e a câmera sai **no chão** (Z ≈ 0,0–0,4 m) para qualquer f.
- **Por que o muro do fundo não resolve:** a base dele é quase paralela, na imagem, à linha das traves. Ele fixa a direção, mas não a distância d (o ajuste a leva ao infinito).
- **Priors usados:**
  - **altura da câmera ~ 1,2 ± 0,25 m:** mesmo cinegrafista, que no lateral filmou a 1,07–1,22 m;
  - **d ~ −1,6 ± 0,4 m:** a borda atrás do gol, vista na calibração do lateral, fica a 1,0–2,0 m da linha.
- **Com f do lateral e os priors:** erro de 1,98 px, câmera em (7,0; 11,9; 1,33) m, d = −2,0 m.

**7. Filtro F2 em metros** (`--metric`): candidatos levados ao campo pela homografia (plano da bola); Σm de cada quadro = J Σm_px Jᵀ, com J = ∂(X, Y)/∂(u, v) no ponto da trilha. Parâmetros em metros (`TrackerParams.metric`):

| Parâmetro | Valor |
|---|---|
| σa | 150 m/s² |
| σv0 | 12 m/s |
| teto da região de busca | 2,5 m |
| raio de "parada" | 0,15 m |
| célula da desordem | 0,25 m |

Valores convertidos dos em px por ~0,04 m/px.

**8. Minimapa** (`src/minimap.py`): metade do campo vista de cima, com o gol em cima. Mostra traves, laterais, a câmera, a região do chão visível, a bola (laranja: estimativa; azul: medição), o rastro e a velocidade em km/h. Ativado sempre que existe `data/calib/<vídeo>_field.json`.

## Evidência

**Calibrações** (`python -m tools.calibrate_field videos/<v>.MOV`, sobreposição em `outputs/<v>/field_overlay.jpg`):

| | Lateral | Centro |
|---|---|---|
| f (px) | 1743,2 (estimado) | 1743,2 (do lateral) |
| Erro de reprojeção | 2,28 px | 1,98 px |
| Altura do travessão h | **2,09 m** | 2,25 m |
| Câmera (X, Y, Z) | (12,8; 3,8; 1,22) m | (7,0; 11,9; 1,33) m |
| Outras incógnitas | — | d = −2,02 m |

**Checagens independentes:**

- **h ≈ 2,1 m:** um gol de futsal ou society tem 2 m, e h não foi informado ao ajuste.
- **Altura da câmera ≈ 1,2 m:** celular na mão.
- **Sobreposição visual:** a grade do campo, a linha do gol, as laterais e as traves projetadas caem sobre o vídeo.
- **Centro menos confiável:** h dá 2,25 m contra 2,09 m no lateral.

**Teste sintético:** câmera conhecida (f = 1700, h = 2 m), partindo de f = 1476. Recupera f com erro < 20 px, h com erro < 5 cm e a posição da câmera com erro < 15 cm. O jacobiano analítico confere com diferenças finitas.

**F1 × F2 (E6)**, com score combinado, vídeo inteiro, % na bola (raio de 10 px no quadro atual):

| Vídeo | Filtro | Na bola (teste) | Na bola (todo) | Aceitas com a bola invisível | Velocidade mediana / p95 |
|---|---|---|---|---|---|
| Lateral | F1 (px) | 63,7% | 73,5% | 11 | 5,2 / 48,2 km/h* |
| Lateral | **F2 (m)** | **64,6%** | 70,2% | 13 | 5,0 / 61,6 km/h |
| Centro | F1 (px) | 66,3% | 69,6% | 9 | 5,7 / 96,5 km/h* |
| Centro | **F2 (m)** | **68,0%** | 72,1% | 10 | 5,9 / 49,2 km/h |

\*No F1, a velocidade em km/h é convertida da velocidade em px pela homografia. No fundo do campo um px vale muitos metros, e o p95 de 96 km/h do centro não é plausível. No F2 a velocidade é estado do filtro, em m/s.

Comando: `python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_<v>.json [--metric] --save-video`.

## Consequências e limitações

- **F2 e F1 rastreiam igualmente bem;** a diferença está na interpretação física: velocidade em km/h plausível e região de busca coerente com a geometria (maior no fundo). Fica disponível o E6 do escopo.
- **Bola no ar:** a homografia vale para o plano Z = 0,11 m. Bola alta ou encostada na parede aparece deslocada no minimapa. É a limitação prevista na proposta (extra 7.5).
- **O centro depende de priors.** Uma medida a mais resolveria: a distância da linha do gol até o muro do fundo, ou a altura do travessão para conferir h.
- **Os marcos foram medidos por inspeção ampliada,** com erro estimado de ±2–4 px. Uma ferramenta interativa para a dupla refinar os marcos ainda não existe (próximo passo).
- **A calibração vale para o quadro 0.** O `main.py` estabiliza desde o quadro 0 mesmo com `--start > 0`.
- **Prior de tamanho do score:** o campo agora permite calcular o tamanho esperado da bola pela geometria (`FieldModel.expected_diameter_px`), o caminho para tornar o score combinado independente do vídeo. Ainda não usado.

## Revisão (08/12): calibração do `lateral_c`

**Contexto.** O `lateral_c` não tinha `data/calib/lateral_c_field.json`, então rodava sem minimapa nem F2. Reusar a calibração do `campo_lateral` não serve: a câmera mudou de lugar e as traves projetadas ficam ~90 px fora. Para a dupla marcar os pontos foi criada a ferramenta `tools/mark_landmarks.py` (clique no quadro 0, lupa, calibração e resíduos na hora com a tecla `c`). Isso fecha a Tarefa 6 do `plano_limpeza_kalman.md`.

**Marcos (Gabriel, 08/12).** As 4 marcações das traves são as mesmas do `campo_lateral`. Na parede lateral (X = 0) foram marcados 5 pontos no pé dos pilares: as duas bordas de um pilar, as duas bordas do seguinte e a borda esquerda do terceiro.

**Decisão.** Usar a calibração com o Y dos pontos da parede livre, que é a mesma configuração do `campo_lateral`. Ela foi gravada em `data/calib/lateral_c_field.json`.

| Variante | rms (px) | f (px) | h (m) | Câmera (X, Y, Z) m |
|---|---|---|---|---|
| **Y da parede livre (adotada)** | **1,80** | 1613 | 2,21 | (12,66; 4,06; 1,16) |
| Livre, prior h = 2,09 ± 0,05 | 1,98 | 1615 | 2,14 | (12,54; 3,76; 1,09) |
| Medidas dos pilares (0,3 m e 2,5 m) | 4,76 | 1678 | 1,90 | (12,22; 2,94; 0,87) |
| Medidas, sem o ponto 1 | 3,91 | 1683 | 1,95 | (12,34; 3,14; 0,90) |
| Medidas, sem o ponto 1, X da parede livre | 3,64 | 1626 | 2,00 | (12,30; 3,22; 0,95) |

**As medidas dos pilares não fecham com as traves.** Pela medida da dupla, cada pilar tem 0,30 m de largura e o vão livre entre dois pilares mede 2,50 m. A calibração livre, cuja escala vem das traves (5 m e 3 m), põe os pontos em Y = −0,30 / 0,14 / 2,91 / 3,25 / 5,84 m:

- larguras dos pilares: 0,45 e 0,34 m;
- vãos: 2,77 e 2,59 m, cerca de 7% a mais que a medida.

Impor as medidas dobra o rms, puxa a altura da câmera para 0,9 m (no `campo_lateral` era 1,2 m) e espalha erro de 4–6 px nas traves. A parede cai sobre a borda da grama na sobreposição em todas as variantes.

**Causas possíveis, não resolvidas:**

- o ponto 1 está ~10 px à esquerda da borda do pilar, que no pé fica escondida pelo rodapé;
- o vão pode ter sido medido de centro a centro de pilar, ou pode ser arredondado;
- a distância de 5 m do escanteio à trave pode não ser exata.

As medidas ficam como **checagem**, não como restrição.

**Evidência.**

- Sobreposição em `outputs/lateral_c/field_overlay.jpg`: a linha do gol passa pelas bases das traves, e a parede cai na borda da grama.
- Variantes: script de investigação no scratchpad. A calibração adotada vem de `python -m tools.calibrate_field videos/lateral_c.MOV`.

**F1 × F2 no `lateral_c`** (vídeo todo, macOS, SVM):

| Filtro | Na bola | Aceitas com a bola invisível | Erro da predição no escuro (média / mediana) |
|---|---|---|---|
| F1 (px) | 71,2% | 67 | 65 / 18 px |
| F2 (m) | 69,7% | 73 | 137 / 26 px |

Comando: `python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --metric --save-video --tag lateral_c_F2`. O pipeline rodou a 89,6 fps (`wall_fps`, com minimapa).

**Consequências.**

- O `lateral_c` ganha minimapa e F2.
- O F2 fica 1,5 ponto abaixo do F1, e a predição no escuro erra mais: velocidade em m/s extrapolada no fundo do campo vira muitos px. O F1 continua sendo o padrão do relatório; o F2 entra como E6 e para a velocidade em km/h.
- `h` = 2,21 m, contra 2,09 m no `campo_lateral` (o mesmo gol). Isso dá uma ideia da incerteza da calibração, cerca de 10 cm.

### Atualização (08/12): medidas dos pilares incorporadas

O Gabriel remarcou as traves e mediu a distância do canto (Y = 0) ao início do pilar 2: **2,7–2,8 m**.

**O conflito anterior vinha de dois erros:**
- **Ponto 1 mal clicado.** Pelo zoom, a quina esquerda do pilar 1 fica em x ≈ 868. Os cliques estavam em 858 e depois em 891.
- **Primeiro vão.** Os 2,50 m valem entre o pilar 2 e o 3. O primeiro vão, do pilar 1 ao 2, é maior.

Com o ponto 1 em x = 868, a calibração livre dá larguras de 0,30 e 0,34 m e vão de 2,54 m entre o pilar 2 e o 3, conferindo com as medidas.

**Adotado** (`data/calib/lateral_c_landmarks.json`):
- pontos 3, 4 e 5 com Y fixo em 2,75 / 3,05 / 5,55 m;
- pilar 1 (pontos 1–2) com Y livre.

| Início do pilar 2 (Y) | rms (px) | f (px) | h (m) | Câmera (X, Y, Z) m | Largura do pilar 1 (resultado do ajuste) |
|---|---|---|---|---|---|
| 2,70 | 2,41 | 1754 | 2,15 | (13,04; 4,21; 1,18) | 0,30 m |
| **2,75 (adotado)** | **2,44** | **1731** | **2,13** | **(12,92; 4,03; 1,14)** | **0,30 m** |
| 2,80 | 2,53 | 1709 | 2,10 | (12,80; 3,85; 1,11) | 0,30 m |

**Checagens independentes:**
- f e h ficam perto do `campo_lateral` (1743 px e 2,09 m), que é o mesmo celular e o mesmo gol.
- O pilar 1, sem medida imposta, sai com 0,30 m. Ele fica entre Y = −0,24 e 0,06, sobre o canto.

O maior resíduo restante é o da trave longe: 4,7 px na base e 4,2 px no topo.

**F2 no `lateral_c` com esta calibração:**
- 70,0% na bola (antes 69,7%; no F1, 71,2%);
- 72 medições aceitas com a bola invisível;
- erro da predição no escuro: mediana de 24 px, média de 261 px. A média é puxada por poucos episódios longos;
- velocidade: mediana de 5,1 km/h, p95 de 29,3 km/h;
- 93 fps.

Comando: `python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --metric --save-video --tag lateral_c_F2_medidas`.

## Revisão (08/12): o campo virtual no relatório e o custo do minimapa

**Contexto.** O relatório citava o minimapa numa frase. Como o campo virtual é a parte própria da proposta, ele ganhou um trecho em cada seção: introdução, fundamentação (modelo *pinhole*, homografia do plano e por que calibrar pela pose), materiais e métodos (medidas, marcos, K de Zhang com f reestimada, Levenberg–Marquardt, plano da bola) e uma subseção nos resultados.

**Figura** (`report/figs/minimapa.jpg`, `python -m report.figuras minimapa`):
- (a) sobreposição da calibração do `lateral_c` no quadro dos marcos;
- (b) minimapa no quadro 961 do `lateral_c`.
- O minimapa é redesenhado a partir do `track.csv` da rodada `python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --save-video --tag fig_minimapa` (F1, padrão, macOS). O quadro foi escolhido entre janelas de 90 quadros sem troca de trilha, dentro do campo e com ≥ 80% de medição. Nele a trilha está rastreando, e a medição coincide com a estimativa.
- `tools/calibrate_field.draw_overlay` ganhou `info=False` (sem a linha de texto) e `lw` (multiplica a espessura, para a figura reduzida). O padrão não mudou. Testes em `tests/test_calibrate_field.py`.

**Números citados no relatório** (mesma rodada; `python -m report.figuras minimapa` imprime os dois primeiros):
- velocidade nos quadros com medição: mediana de 4,7 km/h, p95 de 23,9 km/h (2049 quadros);
- 98,5% das medições caem dentro do campo (X de −0,5 a 13,5 m);
- calibração: rms de 2,44 px, h = 2,13 m, câmera a 1,14 m (seção anterior).

**Custo do minimapa.** As taxas do relatório (report 048) foram medidas com `--no-field`, sem o minimapa. O minimapa só é desenhado quando o vídeo de saída é gravado.
- Só a função `Minimap.draw` mais a junção com o quadro, repetida sobre os 1799 quadros do `campo_lateral` (0–60 s): **0,39 ms por quadro** (macOS, Apple Silicon). Isso dá menos de 2% dos 23,9 ms por quadro do Windows (41,8 quadros/s).
- No pipeline inteiro com vídeo (`--end 60 --save-video`, com e sem `--no-field`, duas rodadas de cada): 104,3 e 94,7 quadros/s com o minimapa, 107,1 e 92,6 sem. A diferença fica dentro da variação entre rodadas.
- `python -m report.figuras minimapa` agora imprime também esse custo, medido sobre o `lateral_c` inteiro (3715 quadros): **0,58 ms por quadro** no macOS. A diferença para os 0,39 ms acima vem do vídeo e do trecho. O relatório usa o número do script: cerca de 0,6 ms, menos de 3% do quadro no Windows, sem alterar a taxa de forma perceptível.
- **Falta medir no Windows** (pendência em `report/PENDENCIAS.md`).

## Revisão (08/12, noite): números do campo virtual no Windows

**Contexto.** Os números da revisão anterior foram medidos no macOS (ARM). O resto do relatório usa os do Windows (x86, report 047), e o relatório não avisa da diferença. Refeito na mesma máquina do resto.

**Comandos:**

```bash
python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --save-video --tag fig_minimapa
python -m report.figuras minimapa
```

| | macOS (ARM) | **Windows (i5-11400F)** |
|---|---:|---:|
| Velocidade nos quadros com medição: mediana | 4,7 km/h | **4,7 km/h** |
| Velocidade: p95 | 23,9 km/h | **23,8 km/h** |
| Quadros com medição | 2049 | 1940 |
| Medições dentro do campo | 98,5% | 99,4% |
| Desenho do minimapa (`lateral_c` inteiro, 3715 quadros) | 0,58 ms | **1,61 ms** |

- **Velocidade:** o relatório continua com "mediana de 4,7 km/h e percentil 95 de 24 km/h", que arredonda os dois.
- **Minimapa:** 1,61 ms é ~7% dos 23,9 ms por quadro (41,8 quadros/s, medidos com `--no-field`). O relatório passou a dizer "cerca de 1,6 ms, menos de 7% do tempo de um quadro", no lugar de "0,6 ms, sem alterar a taxa de forma perceptível".
- **Figura 5:** o quadro 961 continua com a bola rastreada, medição e rastro; o quadro não mudou.
- A calibração (rms 2,44 px, travessão 2,13 m, câmera a 1,14 m, pilar 0,30 m) depende só dos marcos e não muda entre máquinas.
