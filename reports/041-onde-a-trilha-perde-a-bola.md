# 041 — Onde a trilha perde a bola: limites superiores (falsos × score × segmentação)

**Data:** 06/12/2026

## Contexto

Depois do [040](040-cool-com-balanco-de-branco.md), a referência F1 fica em 79,4% na bola no `campo_lateral` e em 64,5% no `lateral_c`. A bola do `lateral_c` é fácil de ver a olho, e o vídeo de saída mostra falsos nos pés e no chão. A pergunta era se atacar os falsos é o melhor ajuste e se o ajuste vale para os dois vídeos.

## Decisão

**Atacar os falsos não é o melhor ajuste.** A perda está na **segmentação da bola**:

- o HSV não gera a bola, ou a gera em pedaços;
- quando gera em pedaços, o score corta a bola: o candidato fica pequeno, pouco circular e com `score` do detector baixo.

O próximo trabalho é a segmentação, avaliada nos dois vídeos. Nenhum padrão muda nesta rodada.

## Evidência

Trilha F1 padrão (`replay` do `experiments/replay_tracker.py`) sobre as candidatas do detector com o score atual. Cada linha altera só as candidatas, usando as marcações como oráculo. O script está no scratchpad da sessão, fora do repositório. Raio de 10 px a 640 px. % dos quadros com a bola visível:

| Candidatas entregues à trilha | `campo_lateral` (2595): estimativa na bola | `campo_lateral`: medição na bola | `lateral_c` (3204): estimativa na bola | `lateral_c`: medição na bola |
|---|---:|---:|---:|---:|
| Atuais (igual ao `src.main`) | 79,4 | 63,8 | 64,5 | 50,3 |
| Sem nenhum falso (limiar atual) | 79,5 | 63,9 | 65,4 | 50,5 |
| Score nunca corta a bola gerada pelo HSV (falsos continuam) | 81,1 | 67,2 | **76,2** | 61,7 |
| Sem falsos e sem corte | 81,2 | 67,2 | 77,6 | 62,3 |
| Detector perfeito (a bola sempre gerada, sem falsos) | 95,2 | 95,2 | 93,2 | 93,2 |

- **Falsos:** removê-los todos rende +0,1 ponto no `campo_lateral` e +0,9 no `lateral_c`. A trilha já os rejeita pelo gate. Só as aceitas com a bola invisível iriam a 0 (33 e 9 hoje).
- **Corte da bola pelo score:** +1,7 no `campo_lateral` e **+11,7 no `lateral_c`**. O score corta a bola gerada em 13,2% dos quadros visíveis do `lateral_c`, contra 3,6% no `campo_lateral`. O logit mediano das cortadas é −2,75, com limiar −0,48.
- **Geração pelo HSV:** os ~14–17 pontos restantes até o detector perfeito são quadros em que o HSV não gera candidata na bola.

**Por que o score corta:** contribuição de cada atributo ao logit, com o modelo atual. Em 323 das 424 bolas cortadas do `lateral_c`, o atributo que mais derruba é o `score` do detector (circularidade × brancura × grama no anel). No `campo_lateral` são 68 de 93. Medianas no `lateral_c`:

| | Diâmetro do candidato | `score` | Circularidade | Grama no anel |
|---|---:|---:|---:|---:|
| Bola cortada | 9,1 px | 0,28 | 0,55 | 0,61 |
| Bola que passa | 15,2 px | 0,53 | 0,72 | 0,87 |

**Segmentação.** Disco de 5 px em volta da marcação, 120 bolas por grupo:

| | Pixels que passam no limiar de branco | Pixels abaixo do V mínimo | y mediano |
|---|---:|---:|---:|
| `lateral_c`, cortada | 56% | 42% | 154 |
| `lateral_c`, passa | 75% | 21% | 185 |
| `campo_lateral`, cortada | 26% | 73% | 161 |
| `campo_lateral`, passa | 62% | 32% | 165 |

Nos recortes de máscara, a máscara de branco das bolas cortadas é um crescente ou fragmentos: só a parte iluminada passa no V mínimo adaptativo (V da grama + 30). O fechamento morfológico não reconstrói o disco. As bolas cortadas no `lateral_c` estão mais longe da câmera (y menor) e não estão mais paradas que as outras (36% × 32% com deslocamento < 0,5 px por quadro).

## Alternativas descartadas

- **Filtrar mais os falsos (pés, base da rede) como prioridade:** limite superior de +0,9 ponto (tabela).

## Consequências

- **O ajuste que vale para os dois vídeos é a segmentação:** fazer a máscara cobrir a bola inteira, inclusive a metade menos iluminada. Isso alimenta tanto o corte pelo score (candidato com tamanho e forma corretos) quanto a geração.
- Já há pilotos nessa direção, ajustados só no `campo_lateral`: relaxar o contraste ([031](031-falhas-com-bola-lenta-no-gramado.md)) e a máscara complementar com branco local ([036](036-mascara-complementar-com-branco-local.md), +34 acertos depois de 2:00 sem saídas erradas a mais). Eles devem ser medidos agora nos dois vídeos, com esta tabela como régua.
- **Critério para adotar:** o `lateral_c` sobe e o `campo_lateral` não cai, olhando também as aceitas com a bola invisível.

## Revisão (06/12) — tolerância, estrutura dos erros e resolução

Medidas a partir da referência atual (`outputs/<v>_F1_coolwb/track.csv`). Scripts no scratchpad da sessão.

- **Tolerância:** a estimativa a ≤ 10 / 15 / 20 / 40 px da marcação fica em 79,4 / 81,6 / 82,7 / 84,3% no `campo_lateral` e 64,5 / 66,8 / 68,5 / 71,7% no `lateral_c`. O raio de 10 px não explica a diferença entre os vídeos.
- **Estado da trilha nos quadros errados:** "buscando" (sem trilha) em 51% (CL) e 55% (LC); "no escuro" em 43% e 42%. Metade dos erros está em trechos de mais de 1 s seguidos (49% e 54%). A trilha morre depois de `max_dark` = 20 quadros sem medição e só volta quando o detector global gera e confirma a bola de novo.
- **Resolução:** detector HSV padrão em 250 quadros visíveis de cada vídeo. A escala dos parâmetros acompanha a largura. % das bolas entre as candidatas (30 px no original = 10 px a 640):

| Largura | `lateral_c` | `campo_lateral` | Tempo do detector |
|---:|---:|---:|---:|
| 640 | 64% | 69% | 6 ms |
| 960 | 61% | 70% | 11 ms |
| 1280 | 57% | 68% | 20 ms |
| 1920 | 56% | 67% | 41 ms |

Processar em resolução maior não aumenta a geração com este detector. O teto de ~65–70% é da segmentação por branco, não da resolução.
