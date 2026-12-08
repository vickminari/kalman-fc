# Registro de decisões — Kalman FC

Decisões técnicas tomadas durante o desenvolvimento, com o contexto, as alternativas consideradas e a evidência (números medidos) que levou a cada escolha. Servem de base para o relatório final (fundamentação, metodologia e discussão) e para os dois integrantes explicarem qualquer parte do código.

> Esta pasta entra no repositório desde 22/11/2026, para os dois integrantes trabalharem com o mesmo registro. Alguns reports citam arquivos que **não** estão no repositório: os planos da dupla (`plano_de_trabalho.md`, `plano_limpeza_kalman.md`, na pasta de fora do repositório), as saídas em `outputs/` e os vídeos em `videos/` (ignorados pelo git; os vídeos estão no Drive, link no README). As saídas citadas se regeneram com os comandos indicados em cada report.

> **Código dos experimentos de chute e bola aérea (reports 019–027 e 030–036):** os scripts (`experiments/aerial_*`, `kick_*`, `large_ball_reserve`, `on_demand_gate`, `hierarchical_recovery`, `validate_new_video`), os testes deles e `data/annotations_aerial/` ficam no branch **`experimentos`**. Nenhum entrou no pipeline; o `main` guarda só os reports, como registro do que foi tentado.

## Formato

Cada arquivo segue o mesmo esqueleto:

- **Contexto:** o problema e o que se sabia na hora.
- **Decisão:** o que foi feito.
- **Alternativas:** o que foi considerado ou testado e descartado, e por quê.
- **Evidência:** números, com o comando ou script que os gerou.
- **Consequências:** o que a decisão implica para o resto do trabalho, incluindo as limitações.

As medidas em pixels são na **resolução de processamento** (640 px de largura, ou seja, 640×360 para vídeo 16:9), salvo indicação contrária.

## Índice

| # | Decisão | Data |
|---|---|---|
| [001](001-videos-e-resolucao.md) | Vídeos originais (.MOV 1080p) e processamento em 640 px | 21/11/2026 |
| [002](002-detector.md) | Detector da bola: branco sobre a grama, sem subtração de fundo | 21/11/2026 |
| [003](003-camera-na-mao-estabilizacao.md) | Manter a câmera na mão e compensar com estabilização por homografia | 21/11/2026 |
| [004](004-filtro-de-kalman.md) | Filtro de Kalman: velocidade constante, Σd de aceleração aleatória, validação contra o OpenCV. Revisão de 22/11: σm medido (0,1–0,5 px); 1,5 px fica como ruído efetivo | 21/11/2026 |
| [005](005-gating-e-trilha.md) | Gating, associação e lógica de trilha (incluindo os experimentos de ajuste) | 21/11/2026 |
| [006](006-estado-atual-e-proximos-passos.md) | Estado atual, métricas de referência e próximos passos | 21/11/2026 |
| [007](007-candidatos-falsos-e-detectores.md) | Candidatos falsos: blob, LoG e LSS comparados; score combinado (movimento + LSS + tamanho) | 21/11/2026 |
| [008](008-videos-de-teste-como-base.md) | Os vídeos de teste viram a base; oclusão natural como a proposital; gravação definitiva adiada | 22/11/2026 |
| [009](009-geometria-do-campo-e-filtro-em-metros.md) | Geometria do campo (pose por marcos + K do iPhone 15), filtro em metros (F2) e minimapa | 22/11/2026 |
| [010](010-diagnostico-do-kalman-no-video.md) | O que o Kalman faz no vídeo (K = 0,9: associação e predição, pouca suavização) e de onde vêm as trajetórias estranhas | 22/11/2026 |
| [011](011-regua-de-diagnostico-da-trilha.md) | Régua de diagnóstico da trilha (`experiments/track_diagnostics.py`): K em regime, saltos classificados, associação, episódios no escuro | 22/11/2026 |
| [012](012-visualizacao-honesta-da-predicao.md) | Visualização honesta da predição no escuro: rastro sólido só com medição, predição tracejada e esmaecida por até 10 quadros | 22/11/2026 |
| [013](013-limites-fisicos-no-f2.md) | Limites físicos no F2: velocidade máxima de 20 m/s; `max_dark` fica 20 (E3); replay da trilha sobre candidatos em cache | 22/11/2026 |
| [014](014-e2-sigma-a-e-ruido-de-processo-adaptativo.md) | E2 (três σa) e ruído de processo adaptativo; padrões novos: F1 σa = 2000 e F2 σa = 40 m/s², com detecção de manobra | 22/11/2026 |
| [015](015-falsos-positivos-de-pele-e-cor-da-bola.md) | Falsos positivos de pele medidos; a cor da bola (`cool`, matiz fria) entra no score combinado; modelos retreinados. Revisão de 06/12: `cool` com balanço de branco ([040](040-cool-com-balanco-de-branco.md)) | 22/11/2026 |
| [016](016-e1-trajetoria-crua-x-filtrada.md) | E1: detector bruto × medição aceita × estimativa; o filtro cobre as falhas (+7–12 pontos na bola) e tira ~25% do tremor | 23/11/2026 |
| [017](017-e3-oclusao.md) | E3: oclusão simulada de 10/20/30 quadros e oclusões naturais; região de busca pela covariância com teto de 60 px; `max_dark` 20 confirmado | 23/11/2026 |
| [018](018-reproducao-no-macos.md) | Reprodução no macOS com os dois vídeos originais e comparação entre OpenCV 5.0 e 5.1 | 23/11/2026 |
| [019](019-latencia-cpu-e-bola-aerea.md) | Tempo de renderização na CPU e prova de conceito de candidatos por movimento para chutes aéreos | 23/11/2026 |
| [020](020-ablacao-de-deteccao-aerea.md) | Ablação de propostas por movimento, histograma HSV e associação de bola aérea | 23/11/2026 |
| [021](021-confirmacao-temporal-de-bola-aerea.md) | Confirmação temporal, HSV e prior do Kalman com dois chutes revistos quadro a quadro | 23/11/2026 |
| [022](022-protecao-da-trilha-original.md) | Arbitragem que preserva a trilha original e limita os falsos da recuperação aérea | 23/11/2026 |
| [023](023-medicao-em-mudancas-de-direcao.md) | Diagnóstico do detector, score e gate nas mudanças bruscas de direção | 23/11/2026 |
| [024](024-retomada-do-kalman-apos-chute.md) | Retomada do Kalman com uma sequência de candidatas após o chute | 23/11/2026 |
| [025](025-borrao-na-retomada-de-chutes.md) | Score e forma locais para recuperar medições borradas nos chutes | 23/11/2026 |
| [026](026-blobs-locais-apos-a-retomada.md) | Blobs, HSV e prior como reserva local depois da retomada | 23/11/2026 |
| [027](027-latencia-da-trilha-protegida.md) | Latência com minimapa e execução sob demanda da segunda trilha | 23/11/2026 |
| [028](028-novas-marcacoes-manuais-do-lateral.md) | Avaliação das 494 novas marcações manuais do lateral com as saídas fixas | 23/11/2026 |
| [029](029-diagnostico-do-detector-com-rotulos-densos.md) | Diagnóstico das falhas de geração do detector com o lateral completo | 24/11/2026 |
| [030](030-reserva-da-bola-grande.md) | Reserva de área maior com associação dentro da elipse e confirmação temporal | 24/11/2026 |
| [031](031-falhas-com-bola-lenta-no-gramado.md) | Erros com bola lenta no gramado e piloto de contraste e morfologia | 24/11/2026 |
| [032](032-janela-de-busca-no-fim-do-lateral.md) | Efeito do tamanho da elipse de busca no trecho após 2:00 | 24/11/2026 |
| [033](033-recuperacao-hierarquica-por-aparencia-e-elipse.md) | Recuperação sob demanda com janela maior, área e verificação de aparência | 24/11/2026 |
| [034](034-elipse-sob-demanda-no-quadro-atual.md) | Elipse sob demanda e correção com a medição do quadro atual | 24/11/2026 |
| [035](035-estampas-na-faixa-da-parede.md) | Falhas depois de 2:00 e proposta por contraste de estampa perto da parede | 24/11/2026 |
| [036](036-mascara-complementar-com-branco-local.md) | Máscara complementar com estampa mais seletiva e branco no entorno imediato | 24/11/2026 |
| [037](037-novos-videos-da-lateral.md) | Novos vídeos da lateral (`lateral_b` 4K/60 fps, `lateral_c` 1080p/30 fps), marcação de todos os quadros e saída do `campo_centro` | 06/12/2026 |
| [038](038-validacao-no-lateral-c.md) | Validação no `lateral_c` (marcado inteiro, sem ajuste): 64,5% na bola contra 77–80% no `campo_lateral`; o score corta a bola por causa do `cool` mais baixo | 06/12/2026 |
| [039](039-por-que-o-lateral-c-e-pior.md) | Por que o `lateral_c` é pior: não é limiar; o `cool` mede o tom do branco (balanço de branco automático) e a cena tem pés calçados e a base da rede como falsos | 06/12/2026 |
| [040](040-cool-com-balanco-de-branco.md) | `cool` com balanço de branco por quadro; "só pixels saturados" descartado; score do lateral retreinado (aceitas com bola invisível no `lateral_c`: 20 → 9; cobertura igual) | 06/12/2026 |
| [041](041-onde-a-trilha-perde-a-bola.md) | Onde a trilha perde a bola (oráculos): sem falsos +0,9 ponto; sem corte da bola pelo score +11,7 no `lateral_c`; a causa é a segmentação parcial da bola | 06/12/2026 |
| [042](042-segmentacao-do-branco-nos-dois-videos.md) | Segmentação do branco (limiar mais baixo e histerese) nos dois vídeos: gera mais a bola, mas a funde com os pés; com a mesma limpeza, nenhuma variante melhora (resultado negativo) | 06/12/2026 |
| [043](043-deteccao-guiada-pelo-kalman.md) | Detecção guiada pelo Kalman (busca local por NCC na elipse e retomada tolerante): medição na bola +4–7 pontos, estimativa < +1; o gargalo é a retomada pelo detector global | 06/12/2026 |
| [044](044-eigenbolas-pca-e-svm.md) | Eigenbolas (PCA/DFFS) e SVM linear para separar bola × falsos: não superam o score atual de forma relevante (±2–4 pontos); o teto continua sendo a geração | 06/12/2026 |
| [045](045-varios-limiares-de-branco.md) | Vários limiares de branco (fica a mancha mais redonda): geração 69 → 81% (CL) e 67 → 78% (LC); trilha CL 79,4 → 81,7 e LC 64,5 → 70,6 | 06/12/2026 |
| [046](046-svm-linear-no-score-combinado.md) | SVM linear no lugar da logística no score: AUC um pouco maior, mas 3× mais falsos com a mesma recall; no pipeline empata (81,2 × 81,7 CL; 71,2 × 70,6 LC) aceitando 2–4× mais medições erradas. O Kalman não recusa os pés (estão dentro da porta). **Adotado em 07/12** por ser técnica da disciplina | 07/12/2026 |
| [047](047-revisao-windows-oclusao-real-e-relatorio.md) | Revisão no Windows: E1–E3 refeitos numa só máquina (CL 81,5%, LC 66,6% na bola); `max_dark` fica 20, e a oclusão proposital (28 quadros) é mostrada com 30, quando a mesma trilha retoma a correção; desempenho 30,5 / 24,4 quadros/s de ponta a ponta (640 / 853 px); relatório em `report/` | 08/12/2026 |
| [048](048-desempenho-paralelismo.md) | Desempenho: medianas da grama uma vez por quadro, balanço de branco só nos recortes, e leitura, estabilização, detector, Lab e gravação em paralelo. Ponta a ponta 72 → 95 fps (CL) e 65 → 90 fps (LC) neste Mac, com resultado idêntico | 08/12/2026 |

## Decisões de planejamento (fora do código)

Registradas no plano de trabalho (`atividadeFinal/plano_de_trabalho.md`, fora do repositório):

- **Prazo:** entrega no SIGAA em 01/12/2026, adiada para **10/12/2026**.
- **Base de dados (22/11):** os vídeos de teste viram a base do trabalho; a gravação definitiva fica adiada ([008](008-videos-de-teste-como-base.md)).
- **Enquadramento:** só metade do campo (meio-campo → gol), porque não foi possível enquadrar o campo inteiro. Posição preferencial na lateral, alternativa no meio-campo olhando o gol; os dois cenários foram gravados nos vídeos de teste.
- **Escopo:**
  - mínimo do enunciado até 27/11;
  - versão completa (F2 em metros e minimapa) se o MVP estiver pronto até 24/11;
  - extras só se sobrar tempo.
