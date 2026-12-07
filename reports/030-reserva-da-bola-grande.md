# 030 — Reserva de área para bolas grandes

**Data** 24/11/2026

## Método

O [piloto de escala](029-diagnostico-do-detector-com-rotulos-densos.md) indicou 19 quadros com candidata correta ao ampliar só a área máxima. Testamos a reserva em F1 nos 7891 quadros dos dois vídeos. Ela usa componentes entre 900 e 3600 px², com os mesmos filtros de forma, branco e anel de grama. O score e seu limiar permanecem congelados. O detector calcula componentes no quadro e a elipse prevista pela covariância limita quais podem ser associados.

A medição da referência com retomada e blobs sob demanda tem prioridade, inclusive quando vem da própria reserva de blobs. Quando falta essa medição, a candidata grande precisa estar dentro da elipse de uma trilha confirmada. Testamos publicação imediata e publicação após dois quadros consecutivos com propostas compatíveis. A atualização fica numa cópia do Kalman e é descartada se faltar nova medição de reserva ou voltar a medição da referência. Conferimos a igualdade da referência reexecutada com o CSV publicado no [027](027-latencia-da-trilha-protegida.md) em cada quadro. As ambiguidades são excluídas e o teste usa os cortes originais.

## Resultados

| Recorte | Visíveis | Estimativa da referência | Uma proposta | Duas consecutivas |
|---|---:|---:|---:|---:|
| Lateral completo | 2595 | 2077 | 2078 | 2078 |
| Lateral, teste | 1229 | 853 | 854 | 854 |
| Lateral, depois do início da revisão em 2:00 | 490 | 208 | 209 | 209 |
| Centro, marcações regulares | 599 | 454 | 454 | 454 |
| Centro, teste | 353 | 254 | 254 | 254 |

No teste lateral, a estimativa vai de 69,41% para 69,49%. As duas variantes recuperam o mesmo quadro, 3715 (123,86 s), e preservam todos os acertos da referência. A de duas propostas publicou quatro medidas de reserva no lateral, duas corretas e duas fora do raio de 10 px, com bola visível. Dessas quatro propostas, três ocorreram no teste. A versão de uma proposta publicou sete medidas de reserva, três corretas e quatro fora do raio. As duas mantiveram as medições aceitas com bola invisível em 31 no lateral inteiro e 21 no teste. No centro, nenhuma reserva foi publicada.

Dos 19 quadros do piloto de escala, **17 não tinham candidata grande dentro do gate vigente** nas duas variantes. Em um, a medição preferencial já ocupava a trilha e ficou fora do raio de avaliação. O quadro restante foi a recuperação em 3715. Em vários dos 17 quadros, a previsão anterior estava a mais de 100 px do rótulo, com teto de 60 px no eixo maior do gate.

As duas variantes compartilharam a mesma busca de candidatas quando chamadas no mesmo quadro. Essa busca rodou 906 vezes no lateral e 777 no centro. O P95 da busca isolada ficou em 2,43 ms e 2,02 ms, respectivamente. O experimento usou as homografias existentes e não mediu renderização, captura nem a latência total.

## Decisão

Manter a reserva de área como experimento. A configuração com duas propostas reduziu medições erradas frente à variante imediata, mas o ganho sobre a referência se limita a um quadro de teste. O limite observado está na associação com uma trilha que já se afastou, além da geração para a bola muito próxima. A hipótese seguinte é usar as candidatas grandes na confirmação de uma nova trajetória, com o mesmo princípio da [retomada pós-chute](024-retomada-do-kalman-apos-chute.md). A trilha antiga continua com sua região de busca pela covariância. A hipótese de retomada deve ser testada à parte do ajuste da elipse, medindo retomadas erradas no lateral e no centro.

```bash
.venv/bin/python -m experiments.large_ball_reserve videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

A suíte passou com 93 testes. Logs por quadro, contagem de buscas e resumo em `outputs/experiments/bola_grande/`.
