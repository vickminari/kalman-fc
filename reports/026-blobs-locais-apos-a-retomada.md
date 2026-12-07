# 026 — Blobs de movimento como reserva após a retomada

**Data** 23/11/2026

## Contexto e método

A [retomada com ajustes de score e forma](025-borrao-na-retomada-de-chutes.md) reabre a trilha após o chute, mas ainda fica sem propostas em quadros seguintes. Testamos os blobs de movimento como reserva local para preencher essas falhas.

- A busca só abre nos seis quadros seguintes a uma retomada, quando falta uma medição do detector principal ou da reserva de score já usada. Essas medições têm prioridade.
- O recorte é delimitado pela elipse prevista da nova trilha, com 18 px de margem para o componente. Calculamos a diferença para a mediana de três quadros anteriores alinhados e extraímos os blobs. A busca admite grama e fundo de outros tipos. O centro do blob ainda precisa estar dentro da elipse para corrigir o Kalman. As matrizes, o gate e o limite de predição permanecem iguais.
- O ranking compara intensidade de movimento, movimento mais histograma HSV e a combinação com penalização adicional `d²/2` dentro do gate. A regressão das duas aparências usa exclusivamente as primeiras metades, com 240 propostas positivas entre 15.157. O teste adicional de veto usa o percentil 5 dos scores positivos de treino. O score logístico e o termo de posição são evidências para ordenar candidatas, sem calibração como posterior conjunto.
- Depois de observar um falso que entrou após um quadro sem medição, testamos uma regra mais restritiva. O blob só prolonga uma sequência que tinha medição no quadro imediatamente anterior. Uma falha interrompe a reserva até que o detector principal volte a medir.
- A referência reproduz exatamente as coordenadas de medição e estimativa do report 025. As versões são comparadas nas 590 marcações regulares visíveis e nas seis janelas densas, com 83 quadros visíveis e quatro invisíveis. O critério de acerto é 10 px. Os mesmos lances motivaram e avaliaram esta extensão.

```bash
.venv/bin/python -m experiments.kick_motion videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

## Resultados

| Variante | Medições corretas nas janelas (83) | Medições erradas nas janelas | Estimativas corretas no teste (590) | Medições corretas no teste |
|---|---:|---:|---:|---:|
| Retomada + ajustes locais, referência | 28 | 0 | 428 | 350 |
| + blobs, ranking por movimento | 38 | 2 | 431 | 351 |
| + histograma HSV no ranking | 38 | 2 | 431 | 351 |
| + peso adicional da previsão no ranking HSV | 38 | 2 | 431 | 351 |
| Movimento + HSV, com corte de aparência | 38 | 2 | 431 | 351 |
| + blobs, somente em sequência contínua | 38 | 1 | 431 | 351 |
| + blobs contínuos, com trilha principal protegida | 38 | 1 | 430 | **352** |

Os blobs acrescentam quatro medições corretas em 1:31 no lateral, duas no chute do quadro 3137 e quatro no do 3634 no centro. No lateral, acrescentaram também medições visualmente corretas em 2016 e 2017, fora da respectiva janela densa. O HSV como ranking ou veto manteve as mesmas escolhas do movimento. O peso da previsão só mudou a escolha em 2751, sem mudar as contagens. Das 20 buscas da versão básica com blobs, seis ficaram sem candidato dentro da elipse, onze ficaram com um, e três ficaram com mais de um. A oportunidade de desempate foi pequena.

Em 2:09, a busca não encontrou blob em 3885. Em 3886, quando a bola estava escondida, a versão básica aceitou um falso. A exigência de continuidade bloqueou esse quadro e preservou as dez medições corretas adicionais da amostra densa. O erro restante é uma proposta a 10,25 px da marcação revisada em 2749. A mesma proposta está a 3,16 px da marcação regular nesse quadro. A contagem densa mantém o critério de 10 px e o ponto revisado, conforme definido antes do teste.

A continuidade ainda pode alterar a trilha. Em 2769, após a saída da bola e seu retorno perto da lateral, a referência aceitou a medição certa e o filtro atualizado pelos blobs não a aceitou. Testamos publicar apenas as **medições** da trilha paralela nos quadros sem medição principal. A trilha protegida continua a rodar com seu próprio estado. Essa arbitragem preservou todos os acertos de estimativa nas marcações regulares e acrescentou dois, um por vídeo. As medições incorretas visíveis continuaram em 7 e as medições com a bola invisível em 1 nas marcações regulares. Na amostra densa, as 38 medições corretas foram mantidas. Houve 16 chamadas da busca local na variante contínua e a mediana do custo da chamada isolada foi 0,14 ms. Falta medir a latência com as duas trilhas e a renderização em execução contínua.

## Decisão

Manter a variante com **blobs locais contínuos e trilha principal protegida** como configuração experimental preferida. O ganho desta rodada veio da geração de novas propostas pelo movimento, e o histograma e o termo adicional de prior não justificaram uso na reserva diante desses dados. O gate baseado na covariância continua fazendo parte de todas as variantes. A regra de continuidade foi escolhida após observar o falso e precisa ser validada em outros lances. As saídas estão em `outputs/experiments/kick_motion/`. A suíte passou com 86 testes.
