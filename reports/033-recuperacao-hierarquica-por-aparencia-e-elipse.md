# 033 — Recuperação hierárquica por aparência e elipse

**Data** 24/11/2026

## Método

O [032](032-janela-de-busca-no-fim-do-lateral.md) mostrou ganhos localizados com a janela maior e regressões quando ela altera a trilha principal. Nesta rodada, a versão com retomada e blobs sob demanda continua a publicar qualquer medição que aceite. Quando ela fica sem medição, consultamos as propostas do mesmo detector. A distância de Mahalanobis mantém o centro e a forma da elipse prevista e permite considerar até o dobro dos semieixos, limitado a 120 px. O candidato precisa passar pelo score de aparência existente. A recuperação exige dois quadros consecutivos com propostas compatíveis e abre uma trilha auxiliar com velocidade inicial dada pelo deslocamento observado. A medição preferencial encerra a trilha auxiliar.

O detector passou a separar, na mesma segmentação, os componentes usuais dos componentes de área maior. A opção é usada só no experimento. O score das propostas grandes é calculado sob demanda, quando não há candidata normal elegível na etapa de recuperação. Na ablação de aparência, um banco com 24 histogramas de branco, vermelho, verde, azul e outros foi construído nas primeiras metades originais, com o limiar de similaridade de Bhattacharyya de 0,9826 calibrado em oito recortes separados do treino. Testamos esse histograma como verificação extra. A segunda via testa componentes que quase passam no score original, exigindo centro dentro de metade dos semieixos originais e confirmação HSV. Ela depende de uma candidata segmentada e não cobre ainda os quadros sem componente.

## Resultados

| Variante | Lateral após 2:00 (490) | Lateral teste (1229) | Lateral inteiro (2595) | Centro teste (353) | Centro, todas as marcações visíveis (599) |
|---|---:|---:|---:|---:|---:|
| Referência | 208 | 853 | 2077 | 254 | 454 |
| Elipse maior sob demanda, candidatas normais | 217 | 866 | 2090 | 257 | 463 |
| Também admite componentes grandes | 233 | 882 | 2108 | 257 | 463 |
| Também exige o histograma HSV extra | 215 | 864 | 2090 | 257 | 462 |
| Também confere de perto a candidata abaixo do score | 215 | 864 | 2090 | 257 | 462 |

A melhor configuração ganhou 25 quadros após 2:00, de 42,4% para 47,6%. No lateral inteiro ganhou 31 e no centro ganhou nove nas marcações disponíveis. Preservou todos os acertos da referência nas marcações dos dois vídeos. No lateral inteiro houve seis medições erradas adicionais com bola visível (20 para 26). As medições aceitas com a bola invisível ficaram em 31 no lateral e zero no centro. Uma medição auxiliar do lateral ocorreu com rótulo ambíguo e foi excluída da tabela. O centro segue rotulado por amostragem.

A verificação extra por HSV reduziu de seis para cinco o número de medições erradas adicionais no lateral inteiro, mas barrou 18 acertos da estimativa que a versão anterior ganhava. A via de candidata abaixo do score iniciou cinco sequências no lateral e 20 no centro e nenhuma chegou à publicação. Esses resultados valem para os histogramas, limiar e recortes testados.

Os arquivos quadro a quadro coincidiram entre as implementações com duas segmentações e com segmentação compartilhada para todas as variantes executadas nas duas rodadas. O P95 do trecho adicional medido no ensaio compartilhado ficou em 0,73 ms no lateral e 0,34 ms no centro. Esse relógio começa após a detecção e o passo de referência, agrupa as variantes do ensaio e serve para conferir o custo da recuperação. Não mede a latência até a imagem com minimapa.

## Decisão

A elipse maior sob demanda com o score existente, os componentes grandes da mesma segmentação e dois quadros de confirmação é a configuração experimental preferida. O ganho na parte final veio tanto de candidatas normais quanto de candidatas grandes. A recuperação mais ampla acrescentou medições erradas com bola visível, e a validação ainda usa os mesmos dois vídeos. O pipeline principal continua usando a configuração de referência.

```bash
.venv/bin/python -m experiments.hierarchical_recovery videos/campo_lateral.MOV videos/campo_centro.MOV
.venv/bin/python -m pytest -q
```

A suíte passou com 97 testes. Os CSVs estão em `outputs/experiments/recuperacao_hierarquica/`.

## Revisão (24/11) — Custo por variante com minimapa

Medimos de forma pareada a referência, a elipse sob demanda e a elipse com componentes grandes. As três receberam o mesmo quadro decodificado e a mesma homografia. Cada variante executou detecção, rastreamento e renderização do vídeo com minimapa em memória, em ordem alternada a cada quadro. Somamos o tempo comum de leitura e estabilização ao de cada variante. As saídas de posição e as marcações de reserva coincidiram com os CSVs da ablação nos 7891 quadros. A medição usa CPU e deixa de fora a captura por câmera, a apresentação em tela e a codificação.

| Variante | P95 lateral | P95 centro | P99 lateral | P99 centro |
|---|---:|---:|---:|---:|
| Referência | 14,65 ms | 16,99 ms | 18,53 ms | 23,17 ms |
| Elipse maior sob demanda | 14,69 ms | 17,02 ms | 18,88 ms | 22,64 ms |
| Elipse maior e componentes grandes | 14,72 ms | 16,94 ms | 18,36 ms | 22,12 ms |

O custo mediano pareado dos componentes grandes sobre a elipse sozinha foi de 0,006 ms no lateral e 0,014 ms no centro. O ensaio não mostrou aumento relevante no tempo de processamento completo. A configuração com área excedeu o orçamento de 33,33 ms em sete dos 7891 quadros. Houve diferença de ordem e carga entre os quadros, por isso o resultado não estabelece aceleração da variante.

Para o trecho após 2:00, incluir os componentes grandes recupera 16 quadros além dos nove da abertura de elipse sozinha, com quatro medições erradas adicionais com bola visível. No centro, as duas variantes têm os mesmos acertos nas marcações. A combinação continua como escolha experimental quando o objetivo é ampliar a cobertura do lateral. A elipse sozinha faz menos associações erradas nessa amostra.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/recuperacao_hierarquica/latencia/medir.py
```

## Revisão (24/11) — Confirmação seguida de correção pelo Kalman

A primeira implementação inicializava o estado da trilha auxiliar na segunda posição observada e atribuía sua velocidade pelo deslocamento. As medições seguintes já passavam pela correção de Kalman. Testamos uma variante que mantém um estado previsto disponível e usa a segunda observação apenas como medição `z`. O primeiro quadro guarda a hipótese e copia o estado da trilha após a predição sem medição. No segundo quadro consecutivo, se a proposta for compatível, a cópia faz sua própria predição e chama a correção normal do Kalman. Se a trilha principal tiver perdido seu estado antes de iniciar a confirmação, a variante fica sem recuperação por essa via.

A ampliação afeta apenas a associação. O cálculo do ganho e a atualização usam a covariância de predição e o ruído de medição originais. Mantemos a prioridade da medição da trilha principal, o filtro auxiliar independente e a distinção entre posição medida e estimativa corrigida.

| Configuração | Lateral após 2:00 (490) | Lateral teste (1229) | Lateral inteiro (2595) | Centro, teste (353) | Centro, todas as marcações visíveis (599) |
|---|---:|---:|---:|---:|---:|
| Referência | 208 | 853 | 2077 | 254 | 454 |
| Inicialização na segunda observação | 233 | 882 | 2108 | 257 | 463 |
| Correção de Kalman na segunda observação | 222 | 871 | 2097 | 257 | 463 |

A variante com correção recuperou 14 quadros depois de 2:00 e 18 no teste do lateral, sem perda de acertos da referência. No lateral inteiro, as medições erradas com bola visível foram 20 na referência, 26 na inicialização e 25 na variante com correção. As medidas aceitas com bola invisível ficaram em 31 nas três. As versões anteriores reproduziram os respectivos CSVs por quadro. A suíte passou com 99 testes. Esta rodada não repetiu a medição de latência com minimapa.

Para a atividade, a variante que corrige o estado previsto é a configuração experimental preferida quando o requisito é demonstrar a separação entre detector e correção do Kalman também no primeiro quadro recuperado. A inicialização anterior é preservada na ablação como estratégia de reinício. O pipeline principal permanece na referência.

```bash
.venv/bin/python -m experiments.hierarchical_recovery videos/campo_lateral.MOV videos/campo_centro.MOV --out outputs/experiments/recuperacao_hierarquica_correcao
.venv/bin/python -m pytest -q
```
