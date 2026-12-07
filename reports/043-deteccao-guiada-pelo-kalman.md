# 043 — Detecção guiada pelo Kalman: busca local na região de busca e retomada tolerante

**Data:** 06/12/2026

## Contexto

Depois de [041](041-onde-a-trilha-perde-a-bola.md) e [042](042-segmentacao-do-branco-nos-dois-videos.md), a hipótese era que o desenho "detector global decide, Kalman confere" desperdiça o filtro. A proposta foi usar a predição para **guiar** a detecção: com uma trilha confirmada, procurar a bola só dentro da região de busca (elipse da covariância prevista, teto de 60 px) com critérios mais tolerantes que os do detector global.

## Decisão

1. **Nenhuma variante entra no padrão.** Os ganhos na estimativa ficaram abaixo de 1 ponto.
2. **A variante `ncc_0.8_seq5` fica como opção experimental.** É a correlação com o modelo da bola, com limiar 0,8 e no máximo 5 medições locais seguidas. Ela aumenta a fração de medições na bola: `campo_lateral` 63,8 → 70,3%, `lateral_c` 50,3 → 54,2%. As medições locais acertam a bola em 93–96% dos casos. É material para o relatório (o filtro guiando a medição), mas a estimativa quase não muda.
3. **Conclusão:** o gargalo é a **retomada** quando não há trilha, e ela depende do detector global. O Kalman não tem o que guiar quando a trilha já morreu.

## Implementação

`experiments/guided_search.py` (`GuidedTrack`, `GuidedParams`, `predicted_gate`, `ncc_peak`). Lê o vídeo uma vez e roda todas as variantes sobre a mesma detecção, o mesmo score e a mesma estabilização. A variante `base` reproduz o `src.main` (79,4 / 64,5%).

- **Busca local** (só em trilha confirmada, quando nenhuma candidata normal cai na elipse):
  - `ncc`: correlação normalizada (`cv2.matchTemplate`, `TM_CCOEFF_NORMED`) com um recorte colorido da bola (1,3 × diâmetro) da última medição **do detector normal** numa trilha confirmada. Medições locais não atualizam o modelo;
  - `relaxado`: candidatas do HSV até `relax_margin` abaixo do limiar do score, dentro da elipse.
- A medição local entra no Kalman como qualquer outra (correção normal, mesmo Σm).
- **Salvaguarda `max_local_run`:** no máximo N medições locais seguidas sem uma medição normal.
- **Retomada tolerante `reacq_margin`:** sem trilha confirmada, candidatas até a margem abaixo do limiar podem iniciar e confirmar uma trilha, com os mesmos 3 acertos de confirmação.

```bash
.venv/bin/python -m experiments.guided_search videos/campo_lateral.MOV
.venv/bin/python -m experiments.guided_search videos/lateral_c.MOV
```

## Evidência

Raio de 10 px a 640 px. % dos quadros com a bola visível. "Locais" são as medições da busca local, separadas em na bola, fora da bola (com a bola visível) e com a bola invisível.

| Variante | CL: estimativa | CL: medição | CL: aceitas c/ bola invisível | CL: locais (na / fora / invisível) | LC: estimativa | LC: medição | LC: aceitas c/ bola invisível | LC: locais (na / fora / invisível) |
|---|---:|---:|---:|---|---:|---:|---:|---|
| **base** | **79,4** | 63,8 | **33** | — | **64,5** | 50,3 | **9** | — |
| relaxado 3, sem limite | 78,3 | 64,2 | 49 | 42 / 16 / 19 | 59,2 | 49,5 | 103 | 137 / 288 / 94 |
| ncc 0,8, sem limite | 80,2 | 72,0 | 35 | 231 / 8 / 7 | 62,7 | 53,1 | 43 | 165 / 58 / 34 |
| ncc 0,7, sem limite | 79,2 | 74,6 | 77 | 340 / 54 / 51 | 61,6 | 55,7 | 46 | 290 / 176 / 37 |
| ncc 0,6, sem limite | 73,8 | 71,9 | 128 | 396 / 167 / 102 | 53,4 | 50,1 | 84 | 306 / 468 / 78 |
| **ncc 0,8, até 5 seguidas** | **80,3** | 70,3 | 34 | 184 / 7 / 6 | **65,0** | 54,2 | 17 | 140 / 6 / 8 |
| ncc 0,8, até 10 seguidas | 80,2 | 71,3 | 35 | 211 / 8 / 7 | 64,9 | 54,7 | 22 | 161 / 10 / 13 |
| ncc 0,7, até 5 seguidas | 80,3 | 73,6 | 50 | 263 / 16 / 24 | 65,0 | 57,2 | 20 | 238 / 19 / 11 |
| ncc 0,7, até 10 seguidas | 80,0 | 74,0 | 58 | 302 / 22 / 32 | 64,9 | 58,3 | 25 | 276 / 25 / 16 |
| retomada tolerante 1 | 78,9 | 63,5 | 40 | — | 63,6 | 49,4 | 17 | — |
| retomada tolerante 2 | 79,3 | 63,7 | 54 | — | 61,8 | 48,0 | 30 | — |
| retomada tolerante 3 | 77,3 | 62,8 | 77 | — | 58,7 | 45,9 | 54 | — |
| retomada 2 + ncc 0,8 até 5 | 80,2 | 70,3 | 55 | — | 63,7 | 52,0 | 49 | — |

**Por que a busca local sem limite piora o `lateral_c`.** Nas medições locais fora da bola, a estimativa do quadro anterior **já estava fora da bola** em 90% (ncc 0,8) e 92% (relaxado) dos casos. Nas medições locais na bola, isso acontece em 3% e 9%. A busca local não erra a bola: ela sustenta trilhas que já estavam num pé ou na rede. Isso impede o detector global de reiniciar na bola. A distância das medições `ncc` 0,8 à bola no `lateral_c`: 74% ≤ 10 px, 9% entre 10 e 20 px, 15% > 40 px.

**Por que o limite de 5 seguidas acerta, mas quase não muda a estimativa.** A busca local só atua com trilha confirmada, ou seja, quando a predição já estava perto da bola. Ela troca "predição na bola" por "medição na bola": a medição sobe 4–7 pontos, a estimativa sobe menos de 1. As perdas grandes são trilha morta ("buscando": 51–55% dos quadros errados, [041](041-onde-a-trilha-perde-a-bola.md)), e ali não há predição para guiar.

**Por que a retomada tolerante piora.** Abaixo do limiar, pés, pernas e a base da rede formam sequências coerentes de 3 quadros e viram trilhas confirmadas. O oráculo do [041](041-onde-a-trilha-perde-a-bola.md) ("o score nunca corta a bola", +11,7 no `lateral_c`) só funciona porque sabe qual candidata é a bola. Com os atributos atuais, nenhuma regra separa essas candidatas dos falsos ([039](039-por-que-o-lateral-c-e-pior.md), tabela 3).

## Consequências

- O que separa os vídeos e limita os dois é a **discriminação e a geração do detector global**: na retomada, a bola tem que ser reconhecida sem ajuda da trilha. Do lado da trilha, já foi testado o que tinha boa chance: busca local, região maior ([032](032-janela-de-busca-no-fim-do-lateral.md)–[034](034-elipse-sob-demanda-no-quadro-atual.md)), retomada tolerante.
- A melhora que falta exige um detector com outra fonte de informação. As opções dentro das regras da disciplina estão no [006](006-estado-atual-e-proximos-passos.md).
- `ncc_0.8_seq5` é a candidata a demonstração para o relatório: medição guiada pela covariância, com 96% de acerto local.
