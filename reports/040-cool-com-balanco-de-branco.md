# 040 — `cool` com balanço de branco por quadro (e por que "só pixels saturados" não serviu)

**Data:** 06/12/2026

## Contexto

O [039](039-por-que-o-lateral-c-e-pior.md) mostrou que o `cool` ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)) mede o tom do branco da bola, com saturação ≈ 10, e não a estampa azul. A matiz mediana desse branco é 119 no `campo_lateral` e 38 no `lateral_c`. A proposta testada primeiro foi fazer o `cool` contar só pixels saturados, ou seja, a estampa de verdade.

## Decisão

1. **Descartado: `cool` só com pixels saturados.** Separa a bola pior nos dois vídeos (tabela 1) e, com o score retreinado, perde até 10 pontos no `campo_lateral` (tabela 2).
2. **Adotado: balanço de branco por quadro antes de medir o `cool`.** Função `white_balance_gains` em `src/detector.py`. Os pixels quase sem saturação e claros da cena (S < 40, V ≥ 150: parede, rede, linhas) definem um ganho por canal que leva a mediana deles ao cinza neutro. O `cool` é medido nesse quadro corrigido. A máscara de branco e o resto do detector continuam no quadro original. O parâmetro é `DetectorParams.cool_white_balance`, com padrão `True`; `False` volta à definição antiga.
3. **Score do `campo_lateral` retreinado** (`experiments.candidate_features`, primeira metade, marcações atuais). O modelo antigo está em `outputs/models_antes_cool_wb/`, o novo também em `outputs/models_cool_wb/`, e o controle em `outputs/models_controle_cool_antigo/`. O `ball_scorer_campo_centro.json` **não** foi retreinado: o centro saiu da análise ([037](037-novos-videos-da-lateral.md)), e esse modelo agora não combina com o detector padrão.

## Evidência

Diagnósticos com scripts no scratchpad da sessão, fora do repositório: candidatas HSV de 1 em cada 2 quadros marcados, com cada variante de cor calculada no mesmo disco do `cool`. Raio de 10 px a 640 px.

**1. AUC do atributo sozinho, bola × falsos:**

| Variante | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| `cool` atual (matiz 85–150, qualquer S) | 0,973 | 0,892 |
| `cool` com S ≥ 20 / 40 / 60 | 0,837 / 0,760 / 0,710 | 0,758 / 0,684 / 0,638 |
| vermelho saturado (S ≥ 60) | 0,785 | 0,756 |
| estampa azul + vermelha, S ≥ 40 | 0,922 | 0,856 |
| **`cool` com balanço de branco** | **0,957** | **0,963** |

Com saturação mínima, muitas bolas ficam com `cool` = 0: de 33% a 72% delas. A bola tem 10–15 px a 640, e o borrão dilui a estampa.

**2. Score retreinado na 1ª metade do `campo_lateral`.** % dos quadros visíveis com a bola acima do limiar, no limiar que dá N falsos por quadro:

| Cor no score | `campo_lateral`, teste, 0,025 | `campo_lateral`, teste, 0,05 | `lateral_c`, todo, 0,025 | `lateral_c`, todo, 0,05 | `lateral_c`, todo, 0,1 |
|---|---:|---:|---:|---:|---:|
| `cool` atual | 60,2 | 61,6 | 42,8 | 54,3 | 59,2 |
| estampa, S ≥ 60 | 50,0 | 55,7 | 51,4 | 56,0 | 59,8 |
| `cool` + estampa S ≥ 60 | 60,5 | 61,8 | 40,8 | 56,0 | 61,2 |
| sem atributo de cor | 43,0 | 49,0 | 47,2 | 51,4 | 54,2 |
| **`cool` com balanço de branco** | **60,8** | **62,0** | **53,9** | 55,4 | 56,9 |

**3. Ganho do balanço de branco:** mediana (B, G, R) = (1,026; 0,995; 0,980) no `lateral_c` e (1,025; 0,993; 0,982) no `campo_lateral`. Os brancos da cena têm o mesmo tom nas duas gravações; o que mudou foi o branco da bola. A correção puxa o branco quase neutro para o lado frio de modo igual nos dois vídeos. Por isso a bola passa a ter `cool` alto nos dois (mediana 0,64 e 0,39), enquanto pés, pele e grama continuam quentes.

**4. Pipeline completo** (referência F1, `python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --tag <v>_F1_<tag>`). O controle retreina o score com o `cool` antigo e as mesmas marcações, para separar o efeito do atributo do efeito do retreino:

| Score | `campo_lateral` na bola | `lateral_c` na bola | Aceitas com bola invisível (CL / LC) | Medição na bola (CL / LC) |
|---|---:|---:|---:|---:|
| Antigo (marcações de 22/11), `cool` antigo | 79,0% | 64,5% | 33 / 19 | 63,7 / 49,8% |
| Controle: retreinado, `cool` antigo | 79,5% | 64,2% | 37 / 20 | 64,2 / 49,7% |
| **Retreinado, `cool` com balanço de branco** | **79,4%** | **64,5%** | **33 / 9** | 63,8 / 50,3% |

Pipeline a 75 fps (CL) e 74 fps (LC), com vídeo desligado. 107 testes passando.

## Consequências

- **O ganho de ponta a ponta é de limpeza, não de cobertura.** As aceitas com a bola invisível caem de 20 para 9 no `lateral_c`, e de 37 para 33 no `campo_lateral` em relação ao controle. O acerto na bola fica igual (±0,3 ponto). O ganho medido no score (+11 pontos com 0,025 falsos por quadro) não chega à trilha. A trilha já filtrava parte desses falsos pelo gate, e as perdas restantes do `lateral_c` vêm de quadros em que a bola não passa no score por outros atributos ou não é gerada pelo HSV ([039](039-por-que-o-lateral-c-e-pior.md)).
- **A diferença de ~15 pontos entre os vídeos continua.** O próximo suspeito é a cena (pés calçados e a base da rede), não a cor.
- **Caches e saídas dependentes do score antigo** precisam ser refeitos para comparar experimentos: `outputs/experiments/campo_lateral/replay_cache.pkl` (o cache confere o modelo e se refaz) e as saídas de E1–E3. Os números de 016–038 ficam como histórico.
- O `ball_scorer_campo_centro.json` ficou defasado em relação ao detector.
