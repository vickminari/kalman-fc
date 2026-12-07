# 039 — Por que o `lateral_c` é pior que o `campo_lateral`: cor do branco e pés calçados

**Data:** 06/12/2026

## Contexto

Com a mesma referência F1 e o mesmo score, a estimativa fica na bola em **79,0%** dos quadros visíveis do `campo_lateral` (2595) e em **64,5%** no `lateral_c` (3204) ([038](038-validacao-no-lateral-c.md)). No vídeo de saída do `lateral_c` aparecem muitos "falsos" no chão e nos pés. Os dois vídeos foram filmados em dias diferentes, com a câmera no modo automático. A pergunta era se a diferença se resolve com um limiar.

## Decisão

**Não é limiar.** A diferença tem duas causas, e nenhuma se resolve mudando o limiar do score:

1. **O atributo `cool` mede o tom do branco da bola, não a estampa azul.** Ele conta pixels com matiz 85–150 com qualquer saturação ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)). Como 85% dos pixels da bola são brancos com saturação ≈ 10, a matiz deles reflete o balanço de branco da câmera. No `campo_lateral` o branco da bola saiu azulado. No `lateral_c` saiu amarelado ou esverdeado. O `cool` é o atributo de maior peso do score (2,45), então a bola perde força justamente nele.
2. **A cena tem falsos mais parecidos com a bola:** tênis com partes brancas, canelas e a base da rede do gol na grama, num ponto fixo. Nem um score retreinado no próprio `lateral_c` separa esses falsos da bola.

Nenhum padrão muda nesta rodada. As saídas abaixo vêm de diagnóstico.

## Evidência

Referência rodada nos dois vídeos com o mesmo comando (`python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --tag <v>_F1_ref`). Os demais números vêm de scripts de diagnóstico no scratchpad da sessão, fora do repositório: uma tabela com todas as candidatas HSV (atributos, logit e distância à marcação), 50 mil candidatas nos dois vídeos. Raio de 10 px a 640 px.

**1. Onde a trilha perde** (% dos quadros com a bola visível):

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa na bola | 79,0 | 64,5 |
| Predição no escuro fora da bola | 10,5 | 19,4 |
| Sem estimativa | 9,7 | 14,9 |
| Medição falsa aceita | 0,8 | 1,2 |

A trilha quase não aceita falsos. Ela perde a bola e fica no escuro ou sem estimativa, porque a bola não passa no score. A "trajetória louca" no vídeo é a predição no escuro, como no [010](010-diagnostico-do-kalman-no-video.md).

**2. Limiar.** % dos quadros visíveis com a bola acima do limiar, e falsos acima do limiar por quadro:

| Limiar | `campo_lateral`: bola | `campo_lateral`: falsos | `lateral_c`: bola | `lateral_c`: falsos |
|---:|---:|---:|---:|---:|
| −3,81 | 68,4 | 0,294 | 63,5 | 0,701 |
| −2,81 | 67,8 | 0,108 | 61,3 | 0,313 |
| −1,81 | 66,8 | 0,046 | 57,8 | 0,111 |
| **−0,81 (padrão)** | **65,5** | **0,024** | **54,2** | **0,046** |
| +0,19 | 64,6 | 0,012 | 50,1 | 0,028 |

Com o mesmo número de falsos por quadro (0,046), o `campo_lateral` mantém a bola em 66,8% dos quadros e o `lateral_c` em 54,2%. Mesmo baixando o limiar, a bola do `lateral_c` volta só até ~61%, com 7 vezes mais falsos.

**3. Recalibração e retreino.** Na segunda metade de cada vídeo, % dos quadros visíveis com a bola acima do limiar, com o limiar escolhido para dar N falsos por quadro. O teto (bola entre as candidatas do HSV) é 70,0% no `lateral_c`.

| Score | `lateral_c`, 0,025 falsos | `lateral_c`, 0,05 falsos | `lateral_c`, 0,3 falsos |
|---|---:|---:|---:|
| Congelado (`campo_lateral`) | 48,1 | 56,6 | 67,0 |
| Mesmos pesos, padronização pelas candidatas do vídeo (sem rótulo) | 27,3 | 53,3 | 66,8 |
| Retreinado na 1ª metade do `lateral_c` | 47,9 | 53,7 | 66,9 |
| Sem `cool` (treino no `campo_lateral`) | 51,3 | 55,1 | 66,2 |
| Treino `campo_lateral` + `lateral_c` (1ªs metades) | 50,1 | 57,1 | 67,9 |

Nenhuma recalibração passa de ~50% com 0,025 falsos por quadro. Os atributos atuais não separam a bola dos falsos desta cena.

**4. Atributos.** AUC bola × falsos, de todas as candidatas:

| | `cool` | `lss_sim` | `size_fit` | `whiteness` | logit |
|---|---:|---:|---:|---:|---:|
| `campo_lateral` | 0,975 | 0,932 | 0,935 | 0,570 | 0,997 |
| `lateral_c` | 0,890 | 0,799 | 0,905 | 0,829 | 0,978 |

Mediana do `cool` da bola: 0,36 → 0,11. Bolas com `cool` = 0: 4% → 21%.

**5. Cor do branco da bola.** Pixels do disco da bola em 150 quadros por vídeo:

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Pixels brancos (S < 40, V ≥ 120) | 85% | 87% |
| Matiz mediana dos brancos (S mediana ≈ 10) | **119 (azulado)** | **38 (amarelo/verde)** |
| Brancos com matiz "fria" (85–150) | 43% | 21% |
| Pixels coloridos (S ≥ 60), vermelho / azul | 79% / 18% | 84% / 10% |

A estampa colorida é sobretudo vermelha nos dois vídeos e ocupa menos de 10% do disco. O que o `cool` media no `campo_lateral` era o tom azulado do branco. Esse tom depende do balanço de branco automático e do reflexo da grama. A grama também mudou: matiz mediana 36 → 40 e saturação 105 → 124.

**6. O que são os falsos de score alto** (logit ≥ limiar − 2), num mosaico de recortes:

- `lateral_c`: 1161 falsos em 1038 quadros. **511 caem numa única célula de 20 px** (x 140–160, y 160–180): a base da rede do gol na grama. Esses têm logit entre −2,8 e −0,9, quase sempre logo abaixo do limiar. Acima do limiar, só 18 dos 172 falsos estão nesse ponto.
- Os demais falsos do `lateral_c` são pés com tênis (partes brancas), canelas e chinelos. Alguns têm logit de +4 a +6,5.
- `campo_lateral`: 445 falsos, espalhados (as 10 células mais frequentes somam 30%, contra 61% no `lateral_c`). No `campo_lateral` os jogadores estão descalços nos quadros conferidos.

## Alternativas

- **Baixar o limiar:** descartada pela tabela 2. Ganha poucos quadros de bola e multiplica os falsos.
- **Padronizar os atributos pelas candidatas de cada vídeo, sem rótulo:** piora (tabela 3). A mistura de candidatas muda de uma cena para outra, então a média não é uma referência estável.
- **Retreinar o score:** não resolve com os atributos atuais (tabela 3).

## Consequências e próximos testes

- **Redefinir o `cool`** para contar só pixels com saturação, ou seja, a estampa de verdade, ou para medir a matiz do branco da bola *relativa* a um branco da cena. A segunda opção não é trivial: a parede não mudou de tom (B − R ≈ −6 nos dois vídeos), e a bola mudou. Medir nos dois vídeos.
- **Mapa de falsos fixos (clutter):** a base da rede é um ponto fixo. O `ClutterMap` do rastreador já existe, mas o falso fixo também aparece no score. Vale medir se ele impede a retomada perto do gol.
- **Pés:** a separação precisa de um atributo de forma ou de contexto, como o contato com a perna. Não é uma questão de limiar.
- **Para o relatório:** a câmera em modo automático muda o tom do branco entre gravações. Um atributo de cor de branco quase sem saturação não generaliza. É um ponto de limitações e de "trabalhos futuros".
