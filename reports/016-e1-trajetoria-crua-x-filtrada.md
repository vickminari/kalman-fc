# 016 — E1: trajetória bruta do detector × trajetória filtrada

**Data:** 23/11/2026

**Código:** `experiments/e1_raw_vs_filtered.py` (novo).

**Testes:** `tests/test_e1_e3.py` (3 do E1: detector bruto, posição da bola interpolada, tremor e saltos). 66 no total.

## Contexto

- **O E1 é obrigatório:** trajetória bruta do detector × trajetória filtrada, quantificada (erro contra a marcação, variância da posição, atraso).
- **O [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md) já mediu medição × estimativa dentro de cada σa**, mas sem o detector sozinho e sem fechar as medidas no formato do relatório.
- **Parâmetros:** os padrões atuais ([006](006-estado-atual-e-proximos-passos.md)): F1 σa = 2000 px/s² e F2 σa = 40 m/s², com manobra, σm = 1,5 px, gate 0,99, `max_dark` 20, score combinado com `cool`.

## Método

**Três trajetórias, no mesmo vídeo e sobre os mesmos candidatos** (cache do `replay_tracker`, [013](013-limites-fisicos-no-f2.md)):

- **detector bruto:** em cada quadro, o candidato de **maior score combinado**, sem filtro e sem gating. É o que se teria usando só o "sensor". O sensor já inclui o score: sem ele, o HSV dá ~6 falsos por quadro ([007](007-candidatos-falsos-e-detectores.md)) e a comparação seria trivial;
- **medição aceita:** o candidato que o gating do filtro aceitou, a medição crua que entra na correção;
- **estimativa filtrada:** o x̂ do Kalman, que inclui a predição nos quadros no escuro.

**Medidas** (px a 640; erros no quadro atual, como `src/evaluation.py`; saltos, tremor e σ local no quadro de referência estabilizado):

| Medida | Definição |
|---|---|
| Cobertura | % dos quadros marcados com a bola visível em que a trajetória tem um ponto |
| Na bola | % desses quadros com o ponto a ≤ 10 px da marcação |
| Erro | média e mediana da distância à marcação, nos quadros "na bola" |
| Saídas com a bola invisível | quadros marcados como bola invisível em que o detector devolve um ponto ou o filtro aceita uma medição (falsos positivos) |
| Saltos | deslocamentos > 20 px entre quadros consecutivos (troca de alvo) |
| Tremor | norma da 2ª diferença da posição (mediana e p90), em trechos de 3 quadros seguidos |
| σ local ("variância da posição") | desvio robusto (MAD) do resíduo de uma parábola em janelas de 7 quadros, como no `experiments/sigma_m.py` (revisão do [004](004-filtro-de-kalman.md)) |
| Atraso | deslocamento s (quadros) que minimiza o erro mediano entre a trajetória em f + s e a marcação em f (`lag_frames` do [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)) |

Medição e estimativa têm o tremor e o σ local medidos **nos mesmos quadros** (trechos com medição). O detector bruto é medido nos próprios trechos.

Comandos:

```bash
python -m experiments.e1_raw_vs_filtered videos/campo_lateral.MOV
python -m experiments.e1_raw_vs_filtered videos/campo_lateral.MOV --metric
```

(idem para `campo_centro`; tabelas em `outputs/experiments/<vídeo>/e1_F1.csv` e `e1_F2.csv`, detalhes em `.json`)

## Evidência

### F1, vídeo todo (entre parênteses, "na bola" na metade de teste)

| | Detector bruto | Medição aceita | **Estimativa filtrada** |
|---|---|---|---|
| **Lateral:** cobertura | 68,6% | 65,9% | **91,0%** |
| Na bola | 66,3% (64,6) | 64,5% (62,9) | **77,8% (71,7)** |
| Erro na bola, média / mediana | 2,73 / 2,38 px | 2,71 / 2,38 | 2,96 / 2,51 |
| Saídas com a bola invisível | 6 de 300 | 5 de 300 | — |
| Saltos > 20 px | 37 | 3 | 46 |
| Tremor, mediana / p90 | 0,72 / 2,53 px | 0,68 / 2,35 | **0,54 / 1,84** |
| σ local | 0,22 px | 0,21 | **0,16** |
| Atraso | 0,12 quadro | 0,11 | 0,21 |
| **Centro:** cobertura | 66,4% | 63,1% | **85,8%** |
| Na bola | 66,1% (59,5) | 62,6% (55,8) | **73,6% (68,3)** |
| Erro na bola, média / mediana | 3,20 / 2,98 px | 3,20 / 2,98 | 3,40 / 3,07 |
| Saídas com a bola invisível | 0 de 128 | 0 de 128 | — |
| Saltos > 20 px | 7 | 0 | 17 |
| Tremor, mediana / p90 | 1,02 / 2,87 px | 1,00 / 2,75 | **0,77 / 2,22** |
| σ local | 0,37 px | 0,37 | **0,28** |
| Atraso | 0,14 quadro | 0,15 | 0,06 |

**Medição × estimativa nos mesmos quadros** (medição aceita na bola): erro mediano 2,38 × 2,39 px no lateral (329 quadros) e 2,98 × 2,99 px no centro (375).

### F2 (metros), vídeo todo

| | Lateral: medição → estimativa | Centro: medição → estimativa |
|---|---|---|
| Cobertura | 65,7 → **91,2%** | 65,3 → **86,1%** |
| Na bola | 64,3 → **78,6%** (teste 73,8) | 64,9 → **76,8%** (teste 71,1) |
| Tremor, mediana | 0,69 → **0,49 px** | 1,01 → **0,74 px** |
| σ local | 0,21 → **0,16 px** | 0,37 → **0,29 px** |
| Saltos > 20 px | 10 → 60 | 4 → 66 |

Os números da estimativa batem com a referência do [006](006-estado-atual-e-proximos-passos.md) (mesmos parâmetros, mesmo cache).

### Gráficos

`outputs/experiments/<vídeo>/e1_<F1|F2>_trecho_<quadro>.png`: x(t), y(t), plano da imagem e distância à bola, no trecho de 90 quadros em que o detector bruto mais deixa de estar na bola (sem candidato ou candidato errado) enquanto a estimativa fica nela. Exemplo para o relatório: `campo_lateral/e1_F1_trecho_660.png`. O detector some várias vezes por 3–8 quadros com a bola andando; a predição (vermelho) atravessa os buracos a menos de 10 px da bola.

## Leitura

- **O ganho do filtro sobre o detector é preencher as falhas.** A cobertura sobe 20–23 pontos e o "na bola" 7–12 pontos (lateral 66,3 → 77,8%, centro 66,1 → 73,6%). São os quadros em que o detector não acha a bola e a predição segue a menos de 10 px dela.
- **A suavização é real, mas pequena, e está no lugar certo.** O tremor cai ~25% (0,72 → 0,54 px no lateral, 1,02 → 0,77 no centro), assim como o σ local (0,22 → 0,16 px; 0,37 → 0,28). É o esperado para K ≈ 0,81 em regime ([011](011-regua-de-diagnostico-da-trilha.md)), com o filtro no lado "peixinho-dourado" moderado do [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md). O F2 suaviza mais (0,49 px no lateral), porque no fundo do campo o Σm em metros é maior e o K cai.
- **O erro contra a marcação não separa as trajetórias** (2,38 × 2,39 px nos mesmos quadros). O ruído do detector (σ local 0,2–0,4 px) é muito menor que a diferença entre o centro detectado e o ponto marcado à mão (~2,4–3 px). Parte dela é sistemática: a medição fica, na mediana, 1,7 px (lateral) e 2,2 px (centro) **acima** da marcação, provavelmente porque o detector pega a parte de cima da bola, mais iluminada pelos refletores, e quem marca clica no centro. A suavização se mede pelo tremor e pelo σ local, não pelo erro.
- **O modelo de velocidade constante não atrasa** com a bola em velocidade constante (0,1–0,2 quadro, igual para detector e estimativa). O atraso aparece como perda da bola nos chutes, que é o E2 ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)).
- **O gating tira as trocas de alvo da medição:** 37 saltos no detector bruto contra 3 na medição aceita (lateral F1). Os saltos da estimativa (46) são de outro tipo: retomadas depois do escuro e trilhas novas, classificadas na régua do [011](011-regua-de-diagnostico-da-trilha.md). Eles aparecem porque a estimativa existe em todo quadro, inclusive quando o detector não tem nada.
- **Com o score combinado, quase não há falsos positivos com a bola invisível** no próprio detector (6 de 300 quadros no lateral, 0 de 128 no centro). Hoje o papel do filtro é cobrir as falhas, suavizar e associar, não limpar falsos: quem limpa é o score ([007](007-candidatos-falsos-e-detectores.md), [015](015-falsos-positivos-de-pele-e-cor-da-bola.md)). Sem o score, a trilha ficava na bola em 14,8% dos quadros de teste do lateral (histórico do [006](006-estado-atual-e-proximos-passos.md)).

## Decisão

- **O E1 do relatório usa este experimento:** a tabela F1 (vídeo todo, com o teste entre parênteses), a linha "mesmos quadros" para o erro e o gráfico `campo_lateral/e1_F1_trecho_660.png`.
- **O F2 entra como complemento** (mesma conclusão, um pouco mais suave).
- **Nenhum padrão muda.**

## Alternativas

- **Detector bruto sem o score combinado** (só o HSV): não dá para escolher "o" candidato sem um critério, e qualquer regra (o maior, o mais redondo) seria arbitrária. A comparação com e sem score já está no [007](007-candidatos-falsos-e-detectores.md).
- **Erro contra a marcação como medida principal:** não separa nada (ver Leitura). Fica na tabela, com a explicação.

## Limitações

- **A marcação é a cada 5 quadros.** Erro, "na bola" e atraso só usam os quadros marcados. A posição interpolada entre marcações só serve para escolher o trecho do gráfico e para o E3 ([017](017-e3-oclusao.md)).
- **O detector bruto já é bom** porque inclui o score treinado nas marcações da 1ª metade de cada vídeo. A metade de teste (entre parênteses) é a comparação justa.

## Revisão (23/11) — F1 com retomada e blobs sob demanda

Comparamos o detector com score, as medições aceitas e as estimativas do original da [ablação de borrão](025-borrao-na-retomada-de-chutes.md) e da [versão sob demanda](027-latencia-da-trilha-protegida.md). Mantivemos as saídas congeladas e o corte de teste definido pelo CSV original de cada vídeo. No lateral, as [marcações novas](028-novas-marcacoes-manuais-do-lateral.md) ficaram antes desse corte e foram avaliadas à parte.

| Amostra | Visíveis | Detector com score | Medição original | Estimativa original | Medição final | Estimativa final |
|---|---:|---:|---:|---:|---:|---:|
| Teste lateral | 237 | 154 | 150 | 174 | 152 | 176 |
| Teste centro | 353 | 206 | 193 | 247 | 200 | 254 |
| Teste dos dois vídeos | 590 | 360 | 343 | 421 | 352 | 430 |
| Lateral, todas as marcações atuais | 986 | 742 | 733 | 875 | 738 | 881 |
| Lateral, só os quadros novos | 477 | 393 | 393 | 462 | 393 | 462 |

Na versão final, a estimativa acrescentou 78 acertos líquidos sobre a medição nos dois testes. Em 77, o filtro acertou a posição sem medição aceita. Em um, a medição estava a mais de 10 px e a estimativa ficou dentro desse raio. Nenhuma medição correta virou estimativa errada nesses testes. No lateral, o tremor mediano em trechos com medição passou de 0,83 px para 0,71 px. Nos 152 quadros de medição correta, a distância mediana à marcação passou de 2,54 para 2,53 px.

Quando a bola estava invisível, o detector publicou três pontos no teste lateral, a versão final aceitou uma medição e a estimativa existiu em 35 dos 168 quadros. A contagem de estimativas inclui saídas de predição sem verdade de campo de posição nesses quadros.

O comando abaixo usa o cache do detector e os CSVs da execução. O detector isolado escolhe a candidata de maior score entre as que passam no limiar, sem Kalman. Os limiares e os modelos foram mantidos.

```bash
.venv/bin/python - <<'PY'
from pathlib import Path

import numpy as np
import pandas as pd

from experiments.e1_raw_vs_filtered import top_candidate
from experiments.replay_tracker import collect
from src.evaluation import load_annotations

base = Path("outputs/experiments")
for video in ("campo_lateral", "campo_centro"):
    scorer = Path(f"data/models/ball_scorer_{video}.json")
    data = collect(f"videos/{video}.MOV", str(scorer), cache=base / video / "replay_cache.pkl")
    ann = load_annotations(Path(f"data/annotations/{video}.csv"), data["size"][0] / data["orig_width"])
    split = int(pd.read_json(scorer, typ="series")["trained_on"].split()[-1])
    test = ann[(ann.frame >= split) & ann.visible.eq(1)]
    original = pd.read_csv(base / f"kick_blur/{video}_original.csv")
    final = pd.read_csv(base / f"kick_motion_latency/{video}_sob_demanda.csv")
    for name, log, prefix in [
        ("detector", top_candidate(data), "raw"),
        ("medição original", original, "z"),
        ("estimativa original", original, "est"),
        ("medição final", final, "z"),
        ("estimativa final", final, "est"),
    ]:
        merged = test.merge(log, on="frame", validate="one_to_one")
        error = np.hypot(merged[f"{prefix}_x"] - merged.gx, merged[f"{prefix}_y"] - merged.gy)
        print(video, name, int(error.le(10).sum()), "/", len(test))
PY
```

## Revisão (06/12) — E1 com o detector atual (vários limiares) e o `lateral_c`

Detector com vários limiares ([045](045-varios-limiares-de-branco.md)), `cool` com balanço de branco e o score de 06/12 ([040](040-cool-com-balanco-de-branco.md)). O `campo_centro` saiu da análise ([037](037-novos-videos-da-lateral.md)) e entrou o `lateral_c`, que só tem F1, porque falta a calibração do campo. Marcações completas nos dois vídeos, por isso "bola invisível" agora conta 1520 e 511 quadros, contra 300 antes. Os números não são diretamente comparáveis com a tabela acima.

```bash
.venv/bin/python -m experiments.e1_raw_vs_filtered videos/campo_lateral.MOV --scorer data/models/ball_scorer_campo_lateral.json [--metric]
.venv/bin/python -m experiments.e1_raw_vs_filtered videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json
```

F1, vídeo todo (entre parênteses, "na bola" na metade de teste):

| | `campo_lateral`: detector | `campo_lateral`: medição | `campo_lateral`: **estimativa** | `lateral_c`: detector | `lateral_c`: medição | `lateral_c`: **estimativa** |
|---|---:|---:|---:|---:|---:|---:|
| Cobertura | 75,9% | 73,9% | **91,3%** | 61,5% | 57,1% | **88,2%** |
| Na bola | 74,5% (67,3) | 73,0% (66,1) | **81,7% (73,1)** | 59,4% (65,5) | 56,1% (61,6) | **70,6% (74,1)** |
| Erro na bola, média / mediana | 2,59 / 2,20 px | 2,56 / 2,18 | 2,78 / 2,29 | 2,81 / 2,53 | 2,78 / 2,52 | 3,05 / 2,66 |
| Saídas com a bola invisível | 64 / 1520 | 53 / 1520 | — | 27 / 511 | 16 / 511 | — |
| Saltos > 20 px | 41 | 2 | 48 | 34 | 2 | 53 |
| Tremor, mediana / p90 | 0,91 / 3,15 px | 0,88 / 2,90 | **0,70 / 2,15** | 1,05 / 3,13 | 1,01 / 2,82 | **0,78 / 2,21** |
| σ local | 0,33 px | 0,32 | **0,24** | 0,36 | 0,35 | **0,26** |
| Atraso | 0,26 quadro | 0,22 | 0,30 | 0,30 | 0,32 | 0,23 |

F2 no `campo_lateral` (todo): medição → estimativa. Cobertura 72,4 → **92,1%**, na bola 71,6 → **80,3%**, tremor 0,88 → **0,64 px**.

A leitura de 23/11 se mantém. O filtro preenche as falhas: +7 pontos na bola no CL e +11 no LC, e +15–27 pontos de cobertura. O tremor cai 23–26%. Nos mesmos quadros, o erro contra a marcação é igual (2,18 × 2,19 px no CL e 2,52 × 2,52 px no LC). Tabelas e gráficos em `outputs/experiments/<vídeo>/e1_F1*`.

## Revisão (07/12) — E1 com o score por SVM ([046](046-svm-linear-no-score-combinado.md))

Mesmos comandos da revisão de 06/12; `data/models/ball_scorer_campo_lateral.json` agora é o SVM. F1, vídeo todo, detector → medição → **estimativa** (entre parênteses, a logística de 06/12):

| | `campo_lateral` | `lateral_c` |
|---|---|---|
| Cobertura | 82,0 → 77,5 → **94,1%** (75,9 → 73,9 → 91,3) | 70,9 → 61,9 → **94,7%** (61,5 → 57,1 → 88,2) |
| Na bola | 76,4 → 73,9 → **81,2%** (74,5 → 73,0 → 81,7) | 63,9 → 58,1 → **71,2%** (59,4 → 56,1 → 70,6) |
| Saídas com a bola invisível (detector / medição) | 171 / 114 de 1520 (64 / 53) | 115 / 67 de 511 (27 / 16) |
| Tremor medição → estimativa, mediana | 0,97 → 0,77 px (0,88 → 0,70) | 1,04 → 0,83 px (1,01 → 0,78) |
| Saltos > 20 px: medição / estimativa | 3 / 58 (2 / 48) | 2 / 135 (2 / 53) |

F2 no CL: na bola 73,9 → **81,0%**, cobertura 76,8 → 94,1%, tremor 0,95 → 0,70 px.

A leitura não muda: o filtro preenche falhas (+7 a +13 pontos na bola, +17 a +33 de cobertura) e reduz o tremor em ~20%. Com o SVM passam mais candidatas: a cobertura sobe, o acerto fica igual, e a estimativa salta mais no `lateral_c` (135 × 53), porque segue mais medições erradas com a bola invisível.
