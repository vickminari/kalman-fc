# 023 — Onde a medição falha nas mudanças de direção

**Data** 23/11/2026

## Contexto

A perda de interesse é a mudança brusca de direção após um chute ou toque. A marca azul no pipeline representa a medição **aceita** pelo rastreador. O ponto pode desaparecer porque o detector não gerou uma proposta, porque o score a descartou ou porque ela ficou fora da região de busca. Assim, a falta de marca azul não localiza a falha por si só.

## Método e evidência

Usamos o replay F1 com OpenCV 5.0 e o detector padrão dos dois vídeos. Nas marcações com bola visível nas metades de teste, excluímos os quadros mais de 10 px acima da borda da grama. Nos 575 restantes, comparamos três níveis. Um candidato correto tem o centro a até 10 px da marcação na imagem de 640×360. O detector antes do score vem de `outputs/macos_chute_{lateral,centro}.csv` ([report 019](019-latencia-cpu-e-bola-aerea.md)). Os candidatos após o score e os estados vêm de `experiments.replay_tracker.collect` e `replay(..., steps_out=...)`. Para os candidatos corretos após o score, calculamos Mahalanobis² com a previsão e a covariância daquele quadro, usando a mesma elipse do rastreador.

| Primeira etapa que perde a bola naquele quadro | Lateral (231) | Centro (344) | Total |
|---|---:|---:|---:|
| Medição correta aceita | 150 | 193 | 343 |
| Detector sem candidato correto | 72 | 106 | 178 |
| Candidato correto descartado pelo score | 5 | 32 | 37 |
| Candidato correto fora do gate | 4 | 13 | 17 |

Para localizar mudanças bruscas, usamos triplas de marcações visíveis consecutivas, todas fora do recorte superior, com intervalos de 3–7 quadros. Transformamos as posições para o referencial estabilizado. Selecionamos rotação dos vetores de velocidade de pelo menos 70°, velocidade de pelo menos 2 px/quadro em cada trecho e diferença entre os vetores de pelo menos 5 px/quadro. Avaliamos a última marcação do trio na metade de teste. São **13 mudanças**, com **6 medições corretas, 4 perdas no detector, 1 no score e 2 no gate**. O critério identifica mudanças aparentes na imagem, incluindo toques e quiques. A amostra é pequena e as marcações espaçadas não determinam o quadro exato da mudança.

Nos **quatro quadros** em que o detector perdeu o candidato nesse recorte, a ablação anterior com `DetectorParams(ring_grass_min=0)` recupera um candidato correto. Não se alteraram as demais regras do detector nessa comparação. Trata-se de recuperação na geração de candidatos, antes do score e da associação.

### Casos inspecionados no original

- **Centro, quadro 3497, em 1:56,6.** A previsão ficou a 1,3 px da marcação. A bola aparece junto ao pé. O componente tem circularidade 0,44 e fração de grama no anel de **0,41**, abaixo de **0,50**. Sem esse teste, surge uma proposta a 3,6 px da marcação.
- **Lateral, quadro 3834, em 2:07,8.** A bola aparece junto ao calção. O componente a 8,9 px da marcação tem só **0,32** de grama no anel.
- **Lateral, quadro 3884, em 2:09,5.** Há uma proposta do detector a 8,9 px da bola borrada. O score combinado é **−1,05** para um limiar de **−0,81**.
- **Lateral, quadro 2744, em 1:31,5.** O candidato fica a 2,1 px da marcação e passa no score, mas tem **Mahalanobis² = 194,1** para o limite **9,21**. A previsão está a cerca de 244 px da marcação.

O ruído de manobra padrão é aumentado depois de uma medição aceita com resíduo alto. Um candidato fora da elipse já foi descartado quando esse critério é avaliado. Por isso o mecanismo não recupera por si só a primeira medição fora da elipse num chute.

## Continuidade

Priorizar as mudanças bruscas de direção, inclusive nas transições junto ao pé, na próxima avaliação. O primeiro teste de detecção deve recuperar propostas com pouca grama no anel apenas em busca local, com aparência e movimento para avaliar os falsos. Separadamente, quando a proposta passa no score mas sai do gate, testar a recuperação por uma hipótese de manobra com confirmação temporal. Medir a etapa que ganhou recall e quantos falsos passaram antes de alterar os padrões do pipeline.

## Revisão (23/11) — quatro chutes indicados no lateral

As posições foram conferidas nas marcações do original e nos candidatos do cache F1. Os tempos são do vídeo de origem. Os casos mostram três falhas distintas mesmo quando a bola aparece sobre a grama.

| Lance | Evidência nos quadros marcados |
|---|---|
| **0:36** | Em 1100 e 1105 (36,67 e 36,84 s) os candidatos do HSV estavam a 1,8 e 3,6 px da bola. As frações de grama eram 0,77 e 0,98. Ambos passaram no score e foram rejeitados pelo gate (`d²` 14,37 e 85,59 para limite 9,21). Em 1110 (37,01 s), a proposta existia antes do score e foi descartada nele. |
| **1:06** | Em 1995 (66,51 s), o componente borrado estava a 1,6 px da marcação, com razão de aspecto 2,08 para limite 2,0 e grama no anel de 0,46 para limite 0,50. Retirar só um dos critérios não recuperou a proposta. Em 2000, 2005 e 2010 (66,68–67,01 s), o candidato voltou a passar no score e ficou fora da elipse. A medição correta foi aceita novamente em 2015 (67,18 s). |
| **1:31** | Em 2744 (91,48 s), candidato a 2,1 px da bola, grama no anel de 0,87 e score acima do corte. A previsão está cerca de 244 px da marcação e o candidato fica fora da elipse (`d²` 194,1). |
| **2:09** | Em 3884 (129,49 s), candidato a 8,9 px da bola borrada, grama no anel de 0,73 e score de −1,05, abaixo do corte de −0,81. Na marcação seguinte, a bola já aparece acima da borda estimada da grama. |

Para reproduzir a leitura do detector, `BallDetector.detect(frame, keep_masks=True)` retorna a máscara morfológica em `masks['candidates']`. `cv2.connectedComponentsWithStats` nessa máscara retorna área, centroide e dimensões antes da seleção. Repetir a detecção de 1995 com `DetectorParams(aspect_max=3.5, ring_grass_min=0)` recupera o candidato do borrão. Nos outros casos a etapa que falha já está depois da geração de candidatos.

Também rodamos `replay(data, TrackerParams(fps=data['fps'], maneuver_in_dark=True), None, False)` sobre o cache lateral. A variante mantém as mesmas recusas nos quadros citados e os mesmos resultados no teste de 73,4% para estimativa, 63,3% para medição e duas aceitas com bola invisível. A região prevista continua sujeita ao teto configurado de 60 px.

Para a próxima ablação, separar o alívio local de forma e contexto do mecanismo de retomada de um candidato já válido após a manobra. Manter o Kalman implementado pela dupla, com as matrizes declaradas, região de busca derivada da covariância e limite de predição sem medição. Uma hipótese nova com confirmação temporal pode testar a retomada sem aceitar diretamente uma candidata fora da elipse da trilha antiga.
