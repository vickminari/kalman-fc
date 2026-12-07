# 037 — Novos vídeos da lateral (`lateral_b`, `lateral_c`) e saída do `campo_centro`

**Data:** 06/12/2026

## Contexto

A configuração estável ([027](027-latencia-da-trilha-protegida.md), revisão de 24/11) foi escolhida e avaliada em `campo_lateral` e `campo_centro`. Todas as ablações de 028–036 ajustaram limiares nesses mesmos dois vídeos. Isso deixava em aberto a validação em lances novos. Em 06/12 o Gabriel gravou dois vídeos novos na posição lateral ([001](001-videos-e-resolucao.md), revisão de 06/12):

- `lateral_b.MOV`: 4K, ~60 fps, 7976 quadros;
- `lateral_c.MOV`: 1080p, ~30 fps, 3715 quadros.

## Decisão

1. **O `campo_centro` sai da análise.** A base passa a ser só a posição lateral: `campo_lateral` (com marcação completa, [028](028-novas-marcacoes-manuais-do-lateral.md)), `lateral_b` e `lateral_c`. Os números do centro nos reports anteriores ficam como histórico.
2. **Mesmo algoritmo nos vídeos novos.** A configuração estável roda sem reajuste. Os vídeos novos servem para validar o que foi escolhido nos antigos.
3. **Marcação de todos os quadros, na taxa original.** No `lateral_b` isso vale para os 7976 quadros a 60 fps. O CSV usa o índice do quadro original e coordenadas em px do 4K, como nos outros vídeos (`tools/annotate.py` já faz isso).
4. **60 fps × 30 fps é escolha da análise, não da marcação.** O `lateral_b` será analisado a 60 fps e com subamostragem para 30 fps. Nos dois casos o arquivo original é lido e mantém-se 1 de cada 2 quadros, sem recodificar. O quadro `k` dos 30 fps é o quadro `2k` do original. Assim a mesma marcação serve às duas taxas. O `dt` do filtro vem do fps efetivo (`TrackerParams.fps`). Esse modo de leitura ainda não existe no `src.main`.

## Alternativas

- **Recodificar o 4K para 1080p ou 30 fps antes de marcar:** descartada. A marcação ficaria presa à cópia (outra largura e outra numeração), e a recodificação acrescenta perda. Não há `ffmpeg` instalado no Mac.
- **Marcar só os quadros pares do `lateral_b`:** descartada como alvo final, porque a análise a 60 fps precisa de todos. Mesmo assim, é a ordem recomendada de trabalho: `--every 2` primeiro (equivale ao vídeo a 30 fps) e `--missing-only` depois, para completar os ímpares.

## Evidência

- Leitura com OpenCV 5.0 (tabela no [001](001-videos-e-resolucao.md)).
- Detector padrão (`DetectorParams()`) em 12 quadros espaçados de cada vídeo, a 640 px: 4–10 candidatas por quadro no `lateral_b` e 2–13 no `lateral_c`. Nos quadros conferidos à vista, a bola aparece entre as candidatas. Não é medida de recall: falta marcação.

## Consequências

- **Mesma bola e mesma posição da câmera** que no `campo_lateral`. O score combinado, incluindo `cool` e o prior de tamanho, deve valer sem mudança. A marcação vai confirmar isso.
- **F2 e minimapa:** a posição é a mesma, mas a câmera é segurada na mão. Antes de reaproveitar `data/calib/campo_lateral_field.json`, é preciso conferir se os marcos caem no lugar. A diferença de resolução se resolve pela escala. Até lá, a análise é em F1.
- **A taxa a 60 fps muda o `dt`.** σa está em px/s² e não depende do fps. Já `max_dark` é contado em quadros: 20 quadros valem 0,67 s a 30 fps e 0,33 s a 60 fps. Isso precisa ser decidido antes do E3 a 60 fps.
- **Custo:** o 4K decodifica a ~108 quadros/s em CPU. Isso cabe no requisito de 15 fps, mas o tempo de ponta a ponta precisa ser medido de novo.
