# 020 — Ablação da detecção de bola aérea

**Data** 23/11/2026

## Contexto

O [report 019](019-latencia-cpu-e-bola-aerea.md) encontrou um candidato correto por diferença temporal em 23 de 25 quadros anotados acima da borda da grama. O volume de candidatos falsos exige verificar se esse ganho chega à trilha. O experimento testa cada hipótese em sequência, em F1, usando os candidatos e as homografias da referência com OpenCV 5.0.0.93.

## Plano e critérios

| Passo | Comparação | Critério de decisão |
|---|---|---|
| 1. Propostas | Candidatos do pipeline atual e blobs da diferença de fundo compensada | A bola precisa aparecer entre as propostas nos chutes. Registrar falsos e custo antes de acoplar à trilha. |
| 2. Aparência | Intensidade de movimento versus movimento mais histograma HSV | Comparar com o mesmo orçamento de falsos no treino. Só avançar a configuração se mantiver candidatos reais em chutes de teste e se sustentar nas outras partes do vídeo. |
| 3. Associação | Mesmas propostas e mesmo gate. Dentro da elipse, ordenar pela aparência ou pela combinação com Mahalanobis | Investigar associação quando há propostas corretas e concorrentes elegíveis. Registrar se a escolha muda e se a trilha termina com mais acertos ou mais falsos. |

O histograma tem cinco faixas grosseiras: branco por saturação e valor, vermelho, verde, azul e outros. As frações entram numa regressão logística regularizada, sem exigir a presença simultânea das cores. Essa comparação testa a informação de cor usando o mesmo classificador nos dois casos. SIFT, k-means e KNN ficam condicionados a um problema demonstrado que o descritor simples deixe em aberto.

## Método

Os dois vídeos completos são percorridos em ordem. A previsão do fundo usa só quadros anteriores. Ajustamos os classificadores em conjunto com as primeiras metades anotadas de cada vídeo (cortes em 2012 e 1820). Os limiares admitem até 0,25 candidato falso adicional por quadro marcado de treino. As segundas metades são avaliadas por vídeo. A contagem de quadros com bola a mais de 10 px acima da borda estimada da grama é um recorte operacional, baseado na imagem. As marcações de teste servem para medir acerto. A distância limite é 10 px em 640×360.

A busca de movimento gera candidatos na região acima da grama, independentemente do estado do rastreador. O gate da trilha limita a seleção durante o rastreamento. Quando a trilha está ausente, vale o score de aparência. O detector original tem prioridade quando fornece um candidato elegível. A configuração sem prior remove a distância de Mahalanobis da ordenação dos candidatos aéreos dentro da elipse e conserva o gate. Isso isola a ordenação e a escolha, sem alterar a região de busca.

```bash
.venv/bin/python -m experiments.aerial_ablation videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

O experimento grava resumo, contagem de candidatos, funil por quadro, episódios e trilhas em `outputs/experiments/aerial_ablation/`. A coluna de retomada em episódios indica a primeira **marcação** com medição correta nos 30 quadros seguintes. A frequência das marcações limita a precisão temporal dessa leitura.

## Evidência

### Propostas e aparência

| Teste | Lateral, 6 quadros | Centro, 9 quadros |
|---|---:|---:|
| Propostas corretas do detector atual | 0 | 0 |
| Propostas corretas da diferença temporal, antes do classificador | 6 | 8 |
| Quadros com proposta correta após o corte, apenas movimento | 0 | 0 |
| Quadros com proposta correta após o corte, movimento + cor | 0 | 0 |

No conjunto de quadros marcados de teste, as propostas brutas adicionam 8,56 e 11,19 falsos por quadro, respectivamente. Depois do corte, o movimento adiciona 0,33 e 0,17 falsos por quadro. Movimento mais cor adiciona 0,39 e 0,27. O classificador foi treinado com 32 candidatos positivos, incluindo candidatos junto à margem do campo. Um candidato positivo é um blob cujo centro cai a até 10 px da marcação. A contagem de candidatos não equivale a uma contagem de lances independentes.

Nos 14 quadros de teste com uma proposta correta, a cor melhorou a posição mediana da melhor proposta correta de **3ª para 2ª**, e a colocou em primeiro lugar em **5 quadros**, contra **2** só com movimento. Mesmo assim, todas ficaram abaixo dos limiares ajustados no treino. A cor tem algum sinal para ordenação, insuficiente para sustentar este corte ou generalizar ao lateral. Os 15 quadros do recorte de teste formam quatro grupos quando marcações separadas por até 15 quadros são agrupadas.

### Trilhas

| Variante | Lateral, acerto no teste | Centro, acerto no teste | Falsas medições adicionais do detector aéreo, lateral / centro |
|---|---:|---:|---:|
| Referência | 73,4% | 70,0% | 0 / 0 |
| Acrescentar movimento | 62,0% | 63,2% | 20 / 15 |
| Acrescentar movimento + cor | 59,5% | 69,7% | 36 / 7 |
| Mesmas propostas, ordenação aérea só por score | 59,5% | 69,7% | 36 / 7 |

Nenhuma variante tomou uma medição correta nos 15 quadros acima da borda. A variante com cor chegou a uma estimativa dentro de 10 px em um quadro do centro, sem medição correta nesse quadro. No lateral, as medições aceitas com a bola invisível foram 2 na referência, 16 com movimento e 23 com movimento mais cor. No centro foram 0, 1 e 0. Isso mostra que a proposta aérea chegou a iniciar ou sustentar trilhas falsas. A melhora da cor sobre movimento no centro não se repetiu no lateral.

No diagnóstico contrafactual com a trilha de referência, entre os 14 quadros com proposta correta bruta, **2** tinham uma proposta correta dentro do gate, **5** tinham a proposta fora e **7** estavam sem elipse por falta de trilha ativa. Ordenar as propostas dentro da elipse mudou a trilha em 39 quadros de teste do lateral e em nenhum do centro, sem mudar as métricas sobre as marcações. Isso limita o benefício que uma troca de ordenação, sozinha, poderia trazer ao recorte.

O custo adicional de gerar propostas e descritores, medido com a homografia em memória e sem I/O, teve P99 de 2,59 ms no lateral e 2,83 ms no centro. O P99 aproximado de geração sem a etapa de histograma foi 2,36 e 2,53 ms, respectivamente. Esses valores são o custo isolado da experiência, sem medição integrada do tempo da captura à tela.

## Decisão e continuidade

O componente vale como **gerador experimental de propostas**. A classificação elimina todas as propostas corretas do recorte de teste antes que a associação possa ajudar, e os falsos que passam pioram a trilha. A próxima ablação deve discriminar candidatos **ao longo de vários quadros**, mantendo hipóteses de curto prazo após a perda e exigindo evidência temporal antes de iniciar nova trilha, especialmente na busca mais ampla. Comparar a confirmação temporal com e sem cor. Uma regra de aparência ou de associação mais elaborada passa a fazer sentido quando sobrarem decisões ambíguas em lances mantidos fora do treino.

Para avaliar o próximo passo, separar clipes por chute, reservar lances inteiros para teste e marcar a bola com maior frequência nesses recortes. Usar os vídeos atuais como primeira referência e incluir mais lances aéreos antes de usar as mesmas metades para escolher novos limiares. Manter como condições de êxito a recuperação de medições aéreas corretas e a preservação da trilha fora dos chutes e dos falsos quando a bola está invisível. Se a trilha superar a referência, medir a latência integrada em F1, incluindo sobreposições e minimapa.

## Revisão (23/11) — densidade das marcações e uso do prior

As metades de teste somam 4059 quadros processados. O intervalo mediano entre as marcações é de cinco quadros. Agrupando as marcações acima da borda com separação de até 15 quadros, os intervalos entre a primeira e a última marcação de cada grupo somam **59 quadros no teste** e **96 nos dois vídeos completos**. São intervalos para revisão visual. A contagem de quadros efetivamente aéreos exige rótulos mais densos e deve incluir a bola no ar que aparece sobre o fundo do gramado.

Sem o limiar de aparência, a bola aparece entre as **cinco primeiras propostas em 13 dos 15 quadros de teste** com cor, ante **10 dos 15** usando só movimento. A contagem é obtida nas colunas `color_rank` e `movement_rank` dos arquivos `*_funil.csv`, com `test=True`. Esse resultado sustenta testar o histograma como ordenação inicial de várias hipóteses, com confirmação temporal antes de aceitar uma nova medição, em lances reservados para teste.

Para a próxima ablação, verificar a contribuição do prior do Kalman separadamente nos casos com trilha confirmada e nos casos de recuperação. Na primeira situação, a previsão com covariância pode pontuar as propostas. Durante a recuperação, deixar as hipóteses aéreas acumularem evidência temporal também fora da elipse da trilha antiga. Depois que uma hipótese se confirma, ela pode inicializar uma nova trilha. A comparação deve usar as mesmas propostas e variar apenas o uso do prior na decisão.
