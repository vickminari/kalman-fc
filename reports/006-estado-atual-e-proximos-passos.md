# 006 — Estado atual, métricas de referência e próximos passos

**Atualizado em:** 22/11/2026, depois de [008](008-videos-de-teste-como-base.md), [009](009-geometria-do-campo-e-filtro-em-metros.md), [010](010-diagnostico-do-kalman-no-video.md) e da limpeza do filtro, tarefas 0–5 ([011](011-regua-de-diagnostico-da-trilha.md)–[015](015-falsos-positivos-de-pele-e-cor-da-bola.md), revisão do [004](004-filtro-de-kalman.md)). Commits: `3405e91` (pipeline), `b8a686e` (score combinado), `d6fb94d` (marcações do centro), `3dea9e4` (campo, F2 e minimapa), `cdb6610` (limpeza do rastreamento, [011](011-regua-de-diagnostico-da-trilha.md)–[015](015-falsos-positivos-de-pele-e-cor-da-bola.md)), `5f1e373` (reports no repositório). Em 23/11: E1 ([016](016-e1-trajetoria-crua-x-filtrada.md)) e E3 ([017](017-e3-oclusao.md)).

## O que existe

| Peça | Arquivo | Situação |
|---|---|---|
| Leitura de vídeo/câmera | `src/video.py` | Pronta |
| Detector HSV (gerador de candidatos) | `src/detector.py` | ~69% de recall, ~6 falsos por quadro |
| Detectores de blob (comparação) | `src/blob_detector.py` | Testados e descartados como gerador ([007](007-candidatos-falsos-e-detectores.md)) |
| Movimento compensado | `src/motion_cue.py` | Pronto (AUC 0,91) |
| Auto-similaridade local (LSS) | `src/lss.py` | Pronto (AUC 0,92) |
| Score combinado | `src/scoring.py`, `data/models/ball_scorer_campo_{lateral,centro}.json` | Pronto, com a cor da bola (`cool`, [015](015-falsos-positivos-de-pele-e-cor-da-bola.md)). Modelo por vídeo (treino = 1ª metade); generaliza entre os dois vídeos |
| Estabilização (câmera na mão) | `src/stabilize.py` | Pronta e validada |
| Filtro de Kalman | `src/kalman.py` | Pronto e validado contra o OpenCV |
| Gating e trilha | `src/gating.py`, `src/tracker.py` | Prontos; σa reajustado com o score combinado (E2) e detecção de manobra ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)) |
| Visualização | `src/viz.py`, `src/minimap.py` | Cores da aula, elipse, faixa "NO ESCURO", minimapa com km/h; rastro sólido só com medição, predição no escuro tracejada e esmaecida por até 10 quadros ([012](012-visualizacao-honesta-da-predicao.md)) |
| Geometria do campo | `src/field.py`, `tools/calibrate_field.py`, `data/calib/` | Lateral calibrado (2,28 px; h = 2,09 m); centro calibrado com priors ([009](009-geometria-do-campo-e-filtro-em-metros.md)) |
| Filtro em metros (F2) | `src/main.py --metric` | Pronto; limite físico de 20 m/s ([013](013-limites-fisicos-no-f2.md)); F2 ≥ F1 em acerto, com velocidade plausível |
| Pipeline | `src/main.py` (`--scorer`, `--metric`, `--field`) | Arquivo ou câmera |
| Experimentos | `experiments/sweep_tracker.py`, `experiments/candidate_features.py`, `experiments/track_diagnostics.py` (régua, [011](011-regua-de-diagnostico-da-trilha.md)), `experiments/replay_tracker.py` (trilha sobre candidatos em cache, [013](013-limites-fisicos-no-f2.md)), `experiments/sigma_m.py` ([004](004-filtro-de-kalman.md)), `experiments/e2_sigma_a.py` (E2, [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)), `experiments/skin_check.py` ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)), `experiments/e1_raw_vs_filtered.py` (E1, [016](016-e1-trajetoria-crua-x-filtrada.md)), `experiments/e3_occlusion.py` (E3, [017](017-e3-oclusao.md)) | Prontos |
| Testes | `tests/` | 66 passando |
| Verdade de campo | `data/annotations/` | **Os dois vídeos completos**: lateral 810 quadros (510 com a bola visível), centro 727 (599) |

Em relação ao plano de trabalho: **T03–T11, T17 (via calibração do Gabriel + f na cena), T18, T19, T20, T21, T22, T24 e T25** estão feitos.

**Faltam:**

- **Entrega:** relatório, vídeo e README final. Os experimentos obrigatórios estão prontos: E1 ([016](016-e1-trajetoria-crua-x-filtrada.md)), E2 ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)), E3 ([017](017-e3-oclusao.md)) e FPS (seção abaixo).

## Métricas de referência

**Histórico (commit `3dea9e4`, antes da limpeza; não remedido com os padrões atuais).** Trilha, % dos quadros com a bola visível em que a estimativa fica a ≤ 10 px da marcação, na **metade de teste** de cada vídeo (lateral: quadros ≥ 2012; centro: ≥ 1820). Parâmetros da trilha da época (σa = 4000, gate 0,99, max_dark 20). **As métricas atuais estão na seção seguinte.**

| Vídeo | Sem score | Modelo do outro vídeo | Modelo do próprio vídeo |
|---|---|---|---|
| Lateral | 14,8% | 62,9% (do centro) | **63,7%** |
| Centro | 29,7% | 53,3% (do lateral) | **66,3%** |

| Outras métricas | Lateral | Centro |
|---|---|---|
| Candidatos: recall do HSV (teste) | 66,7% | 67,7% |
| Candidatos: falsos/quadro sem → com score | 6,61 → 0,14 | 3,42 → 0,10 |
| Pipeline com score (sozinho) | 77 fps | ~80 fps |

Comando de referência:

```bash
python -m src.main videos/<vídeo>.MOV --scorer data/models/ball_scorer_<vídeo>.json
```

### Métricas de referência da trilha, F1 × F2 (régua do [011](011-regua-de-diagnostico-da-trilha.md)) — ATUAIS

**Padrões atuais** (22/11):

- **F1:** σa = 2000 px/s² com manobra (d² > 3 → Σd × 8);
- **F2:** σa = 40 m/s² com manobra (× 16) e `max_speed` = 20 m/s;
- **nos dois:** σm = 1,5 px, gate 0,99, `max_dark` 20;
- **score combinado com `cool`**, modelo do próprio vídeo.

Evolução na metade de teste ("na bola") e no vídeo todo:

| | Lateral F1 | Lateral F2 | Centro F1 | Centro F2 |
|---|---|---|---|---|
| Antes da limpeza (`3dea9e4`), teste / todo | 63,7 / 73,5% | 64,6 / 70,2% | 66,3 / 69,6% | 68,0 / 72,1% |
| + limite de 20 m/s no F2 ([013](013-limites-fisicos-no-f2.md)) | = | 66,2 / 71,6% | = | 68,0 / 72,3% |
| + σa novo e manobra ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)) | 65,0 / 74,3% | 68,8 / 75,1% | 67,7 / 69,4% | 71,1 / 74,0% |
| **+ cor da bola no score ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)) = atual** | **71,7 / 77,8%** | **73,8 / 78,6%** | **68,3 / 73,6%** | **71,1 / 76,8%** |

Régua completa, atual (entre parênteses, antes da limpeza):

| | Lateral F1 | Lateral F2 | Centro F1 | Centro F2 |
|---|---|---|---|---|
| Aceitas com a bola invisível (todo) | 5 (11) | 5 (13) | 0 (9) | 0 (10) |
| Predição no escuro, erro mediano (teste) | 17 px (38) | 15 px (44) | 10 px (47) | 8 px (44) |
| Velocidade p95 | 26 km/h (48) | 23 km/h (62) | 28 km/h (96, implausível) | 27 km/h (49) |
| K da posição em regime (sem manobra) | 0,81 (0,90) | 0,58–0,88 (0,81–0,98) | 0,81 (0,90) | 0,64–0,89 (0,85–0,98) |
| Tremor medição → estimativa | 0,68 → 0,54 px (0,70 → 0,60) | 0,69 → 0,49 (0,70 → 0,63) | 1,00 → 0,77 (1,02 → 0,88) | 1,01 → 0,74 (1,03 → 0,92) |
| Saltos > 20 px | 46 (117) | 60 (221) | 17 (79) | 66 (110) |
| Aceitas na bola / com a bola visível | 329/336 (306/321) | 328/335 (301/320) | 375/378 (367/379) | 389/391 (382/391) |
| Trilhas iniciadas | 40 (59) | 37 (60) | 31 (51) | 23 (48) |
| Escuro recuperado de 10–30 quadros | 11 (12) | 13 (12) | 6 (10) | 8 (10) |

**Conferido no pipeline completo** (`python -m src.main ... [--metric] --save-video --tag <v>_F<n>_t4` e `python -m experiments.track_diagnostics lateral_F1_t4 lateral_F2_t4 centro_F1_t4 centro_F2_t4`): números idênticos aos do replay. **Pipeline com vídeo e minimapa: 76 fps (lateral) e 69–70 fps (centro).** Vídeos em `outputs/<v>_F<n>_t4/tracked.mp4`.

Comandos: `python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_<v>.json [--metric]` e depois `python -m experiments.track_diagnostics <tag>`; para varrer parâmetros sem reprocessar o vídeo, `python -m experiments.replay_tracker videos/<v>.MOV [--metric] --sigma-a ... --max-speed ... --max-dark ...`.

## Reprodução no macOS (23/11)

Os dois originais foram identificados e renomeados de acordo com o [report 001](001-videos-e-resolucao.md). O pipeline completo gerou vídeo e diagnóstico nos dois modos e nos dois vídeos, e E1–E3 foram reproduzidos. A suíte passa com OpenCV 5.0 (66 testes), a versão selecionada na `.venv` local. O OpenCV 5.1 deixou uma falha no teste sintético de estabilização e alterou as métricas no vídeo. A tabela local por versão e os tempos de ponta a ponta estão no [report 018](018-reproducao-no-macos.md).

Da leitura do arquivo até a composição do quadro com minimapa na CPU, o P99 ficou entre 16,59 e 17,18 ms nos primeiros 30 s de cada vídeo. O detector atual gerou zero candidatos corretos em 25 quadros anotados acima da borda da grama por mais de 10 px. Nessa amostra, uma prova de conceito por movimento compensado gerou candidato correto em 23 quadros, com muitos candidatos falsos. A avaliação e a extensão proposta estão no [report 019](019-latencia-cpu-e-bola-aerea.md).

A [ablação em F1](020-ablacao-de-deteccao-aerea.md) encontrou uma proposta correta por diferença temporal em 14 dos 15 quadros acima da borda nas metades de teste. A classificação por movimento e histograma descartou todas as propostas corretas desse recorte e piorou a referência de rastreamento. A extensão continua experimental. O próximo teste deve investigar confirmação temporal antes da recuperação ampla da trilha.

A [confirmação temporal](021-confirmacao-temporal-de-bola-aerea.md) gerou 26 medições corretas em 54 marcações densas de dois chutes, contra zero da referência. Com HSV foram 28. A cobertura geral caiu e houve aumento de falsos, sobretudo no lateral. O prior adicional no ranking aéreo não trouxe ganho. A extensão continua experimental e o próximo ponto a avaliar é a condição de ativação.

A [arbitragem de trilhas](022-protecao-da-trilha-original.md) preservou as estimativas originais e recuperou 21 das 28 medições aéreas nos dois trechos densos. Nas metades de teste, o acerto foi de 73,8% no lateral e 70,8% no centro, ante 73,4% e 70,0% da referência. Restou um falso novo com a bola invisível no lateral. A configuração é experimental e precisa de validação em novos lances.

A [retomada pós-chute](024-retomada-do-kalman-apos-chute.md) forma uma sequência provisória com as propostas já aprovadas no score, antes de iniciar um novo Kalman fora da elipse antiga. A variante com três propostas rápidas recuperou medições em três dos quatro chutes indicados no lateral. No quarto, a variante de duas propostas encontrou a bola em tentativa, sem observação seguinte para confirmar.

Na [ablação de borrão](025-borrao-na-retomada-de-chutes.md), o alívio local do score recuperou mais um quadro em 2:09 e a forma alongada permitiu confirmar a retomada em 1:31. Nas seis janelas com marcações densas, as medições corretas passaram de 2 no original para 26 com retomada e 28 com os ajustes locais. Os 428 acertos de estimativa da retomada foram preservados nas marcações regulares de teste.

Os [blobs de movimento como reserva local](026-blobs-locais-apos-a-retomada.md) acrescentaram dez medições corretas nas seis janelas, chegando a 38. Com continuidade e trilha principal protegida, o acerto regular passou de 428 para 430 em 590 marcações visíveis, preservando os acertos anteriores. O HSV e o prior adicional no ranking não acrescentaram ganhos medidos.

A [execução sob demanda da segunda trilha](027-latencia-da-trilha-protegida.md) manteve todas as posições publicadas e os 13 blobs dos dois vídeos, com 54 atualizações secundárias em 7891 quadros. Na CPU, o P99 da leitura à imagem composta ficou em 25,70 ms no lateral e 27,37 ms no centro. A reserva continua experimental à espera de validação em outras gravações.

O [CSV regular do lateral](028-novas-marcacoes-manuais-do-lateral.md) passou de 810 para 1304 quadros rotulados após a nova revisão manual. Os 494 quadros novos estão entre 2 e 619, antes do corte de teste original (2012). As duas versões acertaram a estimativa em 462 dos 477 quadros novos com bola visível. No teste original permanecem 174/237 acertos da referência e 176/237 da versão final.

Em 24/11, o [lateral chegou à anotação completa](028-novas-marcacoes-manuais-do-lateral.md#lateral-completo-2411). Nos 2651 quadros visíveis, o detector com score acertou 1696, o Kalman original 2046 e a versão com retomada e blobs 2075. No trecho de teste original com rótulos agora completos, o acerto de estimativa passou de 842/1285 para 851/1285. As saídas e os modelos usados na avaliação permanecem congelados.

O [diagnóstico denso do detector](029-diagnostico-do-detector-com-rotulos-densos.md) encontrou 860 quadros sem candidata HSV correta, 94 em que o score cortou a candidata correta e um erro de ranking. O piloto de relaxamento do anel perto da borda recuperou candidatas, ao custo de novas propostas acima do limiar com a bola invisível. Falta avaliar uma reserva local com gate e confirmação temporal e revisar à parte os quadros com centro ambíguo.

Após a revisão humana do fim do lateral, o CSV tem 54 quadros ambíguos. A versão final acertou 2077/2595 (80,0%) no vídeo inteiro e 853/1229 (69,4%) no teste congelado. O [piloto de escala](029-diagnostico-do-detector-com-rotulos-densos.md#revisão-2411--rótulos-revisados-e-bola-perto-da-câmera) recuperou candidatas em 19 quadros errados pela estimativa final ao aumentar só a área máxima. Falta confirmar o ganho após associação e medir em outro vídeo.

A [reserva de área maior](030-reserva-da-bola-grande.md) recuperou um quadro depois da associação, elevando o teste lateral de 853/1229 para 854/1229 e preservando os acertos anteriores. Em 17 dos 19 quadros do piloto nenhuma proposta grande entrou na elipse da trilha ativa. A confirmação em dois quadros reduziu medições erradas frente à variante imediata. O centro ficou igual. A configuração continua experimental.

No [recorte de bola lenta no gramado](031-falhas-com-bola-lenta-no-gramado.md), a referência final acertou 698/787. Em 73 dos 89 erros faltou uma candidata correta. Relaxar apenas a exigência de contraste em brilho elevou o acerto do detector isolado de 1699 para 1810 nos 2595 quadros visíveis do lateral, com seis saídas adicionais entre os invisíveis. Falta medir o efeito no rastreador.

Na [ablação da janela](032-janela-de-busca-no-fim-do-lateral.md), elevar o teto do semieixo da elipse de 60 para 120 px deu 10 acertos líquidos após 2:00 e quatro no lateral inteiro. Alargar a covariância deu até 13 acertos no trecho, com perda líquida no vídeo inteiro. Mantivemos o teto padrão do pipeline.

A [recuperação hierárquica](033-recuperacao-hierarquica-por-aparencia-e-elipse.md) usa a elipse maior apenas quando falta medição preferencial e confirma duas propostas em uma trilha auxiliar. Com componentes grandes da mesma segmentação, passou de 208/490 para 233/490 após 2:00, sem perda de acertos anteriores nas marcações dos dois vídeos e com seis medições erradas adicionais com bola visível no lateral. O histograma extra e a via de candidata abaixo do score tiveram ganho menor. A configuração segue experimental.

Na medição pareada do [033](033-recuperacao-hierarquica-por-aparencia-e-elipse.md), a inclusão dos componentes grandes acrescentou mediana de 0,006 ms no lateral e 0,014 ms no centro sobre a elipse sozinha. Com vídeo e minimapa compostos em CPU, o P95 da combinação foi de 14,72 ms no lateral e 16,94 ms no centro.

A [variante com correção após confirmação](033-recuperacao-hierarquica-por-aparencia-e-elipse.md#revisão-2411--confirmação-seguida-de-correção-pelo-kalman) usa a segunda observação como medição no Kalman auxiliar, preservando o estado previsto. Passou de 208/490 para 222/490 depois de 2:00 e de 853/1229 para 871/1229 no teste lateral, sem perder acertos da referência. É a variante experimental preferida para demonstrar a correção na retomada.

A variante escolhida para avaliar apenas a [elipse sob demanda](034-elipse-sob-demanda-no-quadro-atual.md) eleva o teto quando a covariância e a candidata atual justificam. Corrige a trilha existente no próprio quadro. A referência passa de 208/490 para 218/490 depois de 2:00, de 2077/2595 para 2076/2595 no lateral inteiro e de 454/599 para 463/599 nas marcações do centro. O pipeline padrão continua na referência.

A dupla optou por manter a referência. O [piloto de estampa na faixa da parede](035-estampas-na-faixa-da-parede.md) recuperou 80 acertos do fim do lateral preservando as saídas da referência, mas acrescentou 357 saídas com a bola invisível no lateral inteiro. Uma regra de estabilidade reduziu as saídas extras invisíveis para cinco no lateral e 13 no centro. Com ela, o acerto após 2:00 foi de 208/490 para 262/490 e o acerto total do lateral foi de 2077/2595 para 2131/2595. A reserva continua experimental.

A [máscara complementar com branco no disco](036-mascara-complementar-com-branco-local.md) acrescentou 34 acertos após 2:00 no lateral e cinco nas marcações do centro, com zero saída errada adicional nos quadros rotulados. A configuração segue experimental e preserva a referência.

Com a [máscara complementar e o minimapa](036-mascara-complementar-com-branco-local.md#revisão-2411--tempo-do-pipeline-completo), a latência média em CPU foi de 13,13 ms no lateral e 13,21 ms no centro. O P99 ficou em 25,67 ms e 28,55 ms nos vídeos inteiros. Houve 23 de 7891 quadros acima de 33,33 ms, dos quais 18 com a reserva ativa.

A configuração estável escolhida é a [referência F1 com retomada e blobs sob demanda](027-latencia-da-trilha-protegida.md#revisão-2411--configuração-estável-escolhida), usada nos vídeos completos já exportados. As variações de abertura da elipse e as máscaras adicionais permanecem como resultados de investigação.

## Mudança de base (06/12)

O `campo_centro` sai da análise. Entram dois vídeos novos da lateral: `lateral_b` (4K, 60 fps, 7976 quadros) e `lateral_c` (1080p, 30 fps, 3715 quadros). Os dois serão marcados em todos os quadros, na taxa original. A configuração estável roda neles sem reajuste. O `lateral_b` será analisado a 60 fps e subamostrado para 30 fps (quadros pares). Mesma bola e mesma posição de câmera do `campo_lateral`. Pendências: marcar os dois vídeos, implementar a leitura com passo de quadros e conferir se a calibração do lateral serve. Detalhes (incluindo `max_dark` em quadros a 60 fps) no [report 037](037-novos-videos-da-lateral.md).

**Validação no `lateral_c` (06/12, [038](038-validacao-no-lateral-c.md)).** Marcado nos 3715 quadros (3204 com a bola visível). Rodado sem ajuste nenhum (score do `campo_lateral`). A referência F1 e a configuração estável dão os mesmos **2067/3204 (64,5%)**, contra 77–80% no `campo_lateral`, com 19 aceitas com a bola invisível. A perda vem do score: ele corta a bola em 12,5% dos quadros visíveis (2,8% no teste do `campo_lateral`), porque o `cool` da bola caiu de 0,43 para 0,15. O `lateral_b` (4K/60) não foi marcado: são 7976 quadros.

**Diagnóstico `lateral_c` × `campo_lateral` (06/12, [039](039-por-que-o-lateral-c-e-pior.md)).** O `lateral_b` fica de fora por enquanto. Com a mesma referência: 79,0% × 64,5% na bola. Não é limiar: com os mesmos falsos por quadro, a bola passa no score em 66,8% × 54,2% dos quadros, e nem retreinar o score no `lateral_c` muda isso. Causas: o `cool` mede o tom do branco da bola, que saiu azulado num vídeo (matiz 119) e amarelado no outro (38); e a cena tem tênis brancos e a base da rede como falsos parecidos com a bola.

**`cool` com balanço de branco (06/12, [040](040-cool-com-balanco-de-branco.md)) — referência atual.** O detector mede o `cool` depois de neutralizar os brancos da cena. O score do `campo_lateral` foi retreinado com as marcações completas. Referência F1 (`src.main`, sem campo): `campo_lateral` **79,4%** na bola, com 33 aceitas com a bola invisível; `lateral_c` **64,5%**, com **9** aceitas com a bola invisível (antes, 19). A cobertura não mudou; a diferença entre os vídeos continua. O modelo do centro ficou defasado. Os números de E1–E3 e de 016–038 são anteriores a essa mudança.

**Onde a trilha perde a bola e segmentação (06/12, [041](041-onde-a-trilha-perde-a-bola.md), [042](042-segmentacao-do-branco-nos-dois-videos.md)).** Testes com as marcações como oráculo: tirar todos os falsos rende +0,9 ponto no `lateral_c`; impedir que o score corte a bola rende +11,7. O corte vem da bola segmentada em pedaços (metade na sombra). Baixar o limiar de branco ou crescer a máscara por histerese gera mais a bola, mas a funde com os pés. Com a mesma limpeza, nenhuma variante melhora. O padrão não mudou.

**Detecção guiada e classificadores da disciplina (06/12, [043](043-deteccao-guiada-pelo-kalman.md), [044](044-eigenbolas-pca-e-svm.md)).** A busca local por NCC na elipse do Kalman acerta a bola em 93–96% das medições locais, mas a estimativa sobe menos de 1 ponto: as perdas estão na retomada, com a trilha morta. Eigenbolas (PCA/DFFS) e SVM linear não separam a bola dos falsos melhor que o score atual. O teto, nos dois vídeos, é a geração de candidatas do detector HSV (64–70%). Padrão inalterado: `campo_lateral` 79,4%, `lateral_c` 64,5%.

**Vários limiares de branco (06/12, [045](045-varios-limiares-de-branco.md)).** Primeira mudança de geração que melhora os dois vídeos. Com offsets de V (40, 30, 20, 10) e a mancha mais redonda em cada lugar, o HSV gera a bola em 80,7% (CL) e 77,5% (LC) dos quadros visíveis, contra 69,1 e 66,8%. Com o score atual, a trilha vai a 81,7% (CL) e 70,6% (LC); as aceitas com a bola invisível sobem de 33 para 53 e de 9 para 16. Implementado com `DetectorParams.white_v_offsets`, ainda desligado: falta a dupla escolher entre a configuração (A) e a (B) do 045.

### Referência atual (06/12, depois do [045](045-varios-limiares-de-branco.md))

Padrão: detector com vários limiares de branco (offsets 40, 30, 20, 10), `cool` com balanço de branco, score `ball_scorer_campo_lateral.json` de 06/12, F1 σa = 2000 com manobra. Vídeos: `campo_lateral` e `lateral_c` (marcação completa); o `campo_centro` saiu.

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa na bola (todo / teste) | **81,7 / 73,1%** | **70,6 / 74,1%** |
| Medição na bola (todo) | 73,0% | 56,1% |
| Cobertura da estimativa | 91,3% | 88,2% |
| Aceitas com a bola invisível | 53 / 1520 | 16 / 511 |
| Tremor medição → estimativa | 0,88 → 0,70 px | 1,01 → 0,78 px |
| E3, N = 10 / 20 / 30, recuperados ≤ 10 px (`max_dark` 20) | 74 / 53 / 34% | 68 / 41 / 33% |
| F2 (CL): estimativa na bola (todo) | 80,3% | — (sem calibração) |
| Pipeline com vídeo | ~65 fps | ~66 fps |

Comandos: `python -m src.main videos/<v>.MOV --scorer data/models/ball_scorer_campo_lateral.json --no-field --save-video`; E1–E3 nas revisões de 06/12 do [016](016-e1-trajetoria-crua-x-filtrada.md), [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md) e [017](017-e3-oclusao.md). 118 testes. Em 07/12, o SVM linear no lugar da logística foi testado e descartado ([046](046-svm-linear-no-score-combinado.md)); a referência não muda.

### Referência atual (07/12, score por SVM, [046](046-svm-linear-no-score-combinado.md))

A dupla adotou o SVM linear no lugar da logística no score (técnica da disciplina). `data/models/ball_scorer_campo_lateral.json` é o SVM; a logística fica em `..._logistica.json`. A tabela de 06/12 acima é a da logística.

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa na bola (todo / teste) | **81,2 / 74,7%** | **71,2 / 67,2%** |
| Medição na bola (todo) | 73,9% | 58,1% |
| Cobertura da estimativa | 94,1% | 94,7% |
| Aceitas com a bola invisível | 114 / 1520 | 67 / 511 |
| Tremor medição → estimativa | 0,97 → 0,77 px | 1,04 → 0,83 px |
| E3, N = 10 / 20 / 30, recuperados ≤ 10 px (`max_dark` 20) | 64 / 46 / 37% | 63 / 41 / 24% |
| F2 (CL): estimativa na bola (todo) | 81,0% | — |
| Pipeline (processamento) | ~78 fps | ~80 fps |

Custo conhecido: o dobro (CL) a 4× (LC) de medições aceitas com a bola invisível, e o E3 5–10 pontos pior. O Kalman não recusa esses falsos porque estão dentro da porta (046). Em 08/12 o pipeline ganhou paralelismo ([048](048-desempenho-paralelismo.md)): ponta a ponta com vídeo, 94,5 fps (CL) e 89,5 fps (LC) neste Mac, resultados idênticos. 86 testes no `main`.

### Referência do relatório (08/12, Windows, [047](047-revisao-windows-oclusao-real-e-relatorio.md))

Mesmo código e mesmos padrões da tabela de 07/12, medidos num só computador (Windows, i5-11400F, OpenCV 5.0). **São estes os números do relatório.** O `lateral_c` fica 4,6 pontos abaixo do macOS (provável diferença na decodificação do HEVC).

| | `campo_lateral` | `lateral_c` |
|---|---:|---:|
| Estimativa na bola (todo / teste) | **81,5 / 73,9%** | **66,6 / 66,0%** |
| Medição na bola (todo) | 74,9% | 54,8% |
| Cobertura da estimativa | 95,5% | 94,9% |
| Aceitas com a bola invisível | 88 / 1520 | 68 / 511 |
| Tremor medição → estimativa | 0,91 → 0,72 px | 1,05 → 0,81 px |
| E3, N = 10 / 20 / 30, recuperados ≤ 10 px (`max_dark` 20) | 59 / 46 / 36% | 66 / 40 / 27% |
| F2 (CL): estimativa na bola (todo) | 82,0% | — |
| Ponta a ponta, 640 / 853 px (paralelo, 048) | 41,8 / 36,9 quadros/s (sequencial: 31,0 / 27,5) | — |

A suíte do `main` tem **82 testes** (89 depois da ferramenta de marcos, 08/12) (os 118 citados acima incluem os do branch `experimentos`, que a dupla deixou de lado em 08/12). Oclusão proposital: com `max_dark` 30 a mesma trilha atravessa os 28 quadros e retoma a correção na volta da bola; o padrão continua 20.

**Entregáveis (08/12):** relatório em `report/relatorio.tex` (6 páginas, modelo SBC; PDF gerado por `pdflatex` + `bibtex`). README final reescrito em 08/12. Falta o vídeo de 1–3 min.

## Próximos passos: obrigatórios × opcionais (23/11)

Comparação do enunciado (`2026.02-Trab.Final.pdf`) com o que existe. Pesos da nota: filtro 30%, integração e falhas de detecção 20%, **experimentos e análise quantitativa 30%**, clareza do relatório, do vídeo e do código 20%. Cronograma: resultados fechados em 27/11, code freeze em 30/11, entrega em 01/12.

**Obrigatórios (o enunciado exige):**

| Passo | Situação |
|---|---|
| E1: trajetória crua × filtrada | **Pronto** ([016](016-e1-trajetoria-crua-x-filtrada.md)): cobertura 68 → 91% e na bola 66 → 78% (lateral F1, vídeo todo); tremor −25%; erro contra a marcação igual (~2,4 px, é a precisão da marcação); atraso ~0,1–0,2 quadro |
| E2: três Σd, com a discussão elefante × peixinho-dourado | Pronto ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md)); a discussão vai no relatório |
| E3: oclusão de 10–30 quadros (quadros recuperados, erro na oclusão, reaceitação) | **Pronto** ([017](017-e3-oclusao.md)). Oclusão simulada de 10/20/30 quadros, com 20–28 repetições por duração e vídeo. A oclusão proposital já gravada no lateral, em torno de 1:52,6, dura cerca de 25 quadros. É um recorte para o vídeo de entrega. |
| E9: FPS ≥ 15 a 640 px | Medido (69–76 fps). Processamos a 640×360 (vídeo 16:9); em 853×480 (mais pixels que 640×480): 41–43 fps de ponta a ponta (revisão de 06/12 do [001](001-videos-e-resolucao.md)) |
| Relatório em PDF (4–6 páginas) | A fazer: introdução, fundamentação (x, D, M, Σd, Σm justificados), fluxograma, imagens dos passos intermediários, tabelas, limitações, conclusão, divisão de tarefas, justificativa do teto de 60 px na região de busca |
| Vídeo de 1–3 min com trecho de oclusão | A fazer. Recortar a oclusão do lateral em torno de 1:52,6, editar e legendar. |
| README final | A fazer: como reproduzir cada experimento; conferir se o link do Drive abre sem conta (o repositório já é público) |
| Revisão cruzada do código | Em andamento pela dupla (fora do escopo das sessões de código) |
| Documento de uso de IA | Tratado pela dupla |

**Opcionais (polimento), do melhor custo-benefício para o pior:**

1. E6: F1 × F2 (os números já estão nas tabelas acima);
2. E7: gating ligado × desligado (barato com o `replay_tracker`; fala com o critério de falhas de detecção);
3. tabela da evolução do pipeline (sem score → score → `cool` → manobra), para contar as decisões no relatório;
4. ~~erro da predição k quadros à frente~~: sai do E3 (erro em k = 5/10/20/30 e `e3_erro_k.png`, [017](017-e3-oclusao.md));
5. km/h e mapa de calor no vídeo de demonstração;
6. limpeza do código (ver se `sweep_tracker.py` ainda serve; comentários);
7. E5: velocidade estimada × medida (sem gravação de referência, só contra a velocidade das marcações);
8. ferramenta de marcos (Tarefa 6), tamanho pela geometria, gravação "limpa": viram trabalhos futuros, a menos que se grave o clipe de oclusão.

**Não vale agora:** mexer mais no detector ou nos parâmetros do filtro.

## Próximos passos (versão de 22/11, depois da limpeza do filtro: [011](011-regua-de-diagnostico-da-trilha.md)–[015](015-falsos-positivos-de-pele-e-cor-da-bola.md))

**Base:** vídeos de teste ([008](008-videos-de-teste-como-base.md)). Ordem proposta:

1. ~~**Limpar o comportamento do filtro**~~ ([010](010-diagnostico-do-kalman-no-video.md), bloco A; plano em `atividadeFinal/plano_limpeza_kalman.md`): feito.
   - régua ([011](011-regua-de-diagnostico-da-trilha.md));
   - visualização honesta ([012](012-visualizacao-honesta-da-predicao.md));
   - limite de 20 m/s no F2 ([013](013-limites-fisicos-no-f2.md));
   - σm medido (revisão do [004](004-filtro-de-kalman.md));
   - E2 e manobra ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md));
   - cor da bola no score ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)).
2. **Experimentos obrigatórios** nos vídeos de teste, com script, tabelas e gráficos:
   - **E1:** trajetória crua × filtrada. O erro contra a marcação não separa crua e filtrada (~2,4 px, a precisão da marcação); usar o tremor e os gráficos do `e2_sigma_a.py`;
   - ~~**E2:**~~ pronto ([014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md): tabela, gráficos, resposta ao chute);
   - **E3:** oclusões naturais de 10–30 quadros (6–13 recuperadas por vídeo e filtro; listar com `track_diagnostics`), mais oclusão simulada.
3. **Ferramenta interativa de marcos** (`tools/pick_field_points.py`, Tarefa 6 do plano, opcional); se der, medir a distância linha do gol → muro do fundo.
4. **Tamanho esperado da bola pela geometria** no score combinado; depois, modelo de score conjunto.
5. **Entregáveis:** relatório (fundamentação e metodologia a partir dos reports), vídeo de 1–3 min (com minimapa e oclusão), README final.
6. **Opcional:** gravação "limpa" de 1–2 min (tripé, bola colorida, campo limpo, bola rasteira, oclusões propositais), para E1–E3 "de livro" e para o vídeo de demonstração ([010](010-diagnostico-do-kalman-no-video.md), bloco B). Com outra bola, o atributo `cool` precisa ser redefinido ([015](015-falsos-positivos-de-pele-e-cor-da-bola.md)).

## Pendências de dados

- Nenhuma obrigatória.
- **Opcionais:**
  - distância da linha do gol ao muro do fundo e altura do travessão, para firmar a calibração do centro;

**Calibração do `lateral_c` (08/12, revisão do [009](009-geometria-do-campo-e-filtro-em-metros.md)).** Os marcos foram feitos com `tools/mark_landmarks.py`, mais as medidas dos pilares da parede: 0,30 m de largura, 2,50 m de vão entre o pilar 2 e o 3, e 2,75 m do canto ao pilar 2. Resultado: rms 2,44 px, f 1731 px, h 2,13 m e câmera a 1,14 m de altura, coerente com o `campo_lateral`. O `lateral_c` ganha minimapa e F2 (70,0% na bola, contra 71,2% no F1).
