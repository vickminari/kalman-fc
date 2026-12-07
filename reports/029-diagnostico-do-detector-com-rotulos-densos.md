# 029 — Diagnóstico do detector com rótulos densos do lateral

**Data** 24/11/2026

## Método

Usamos os 2651 quadros do lateral rotulados com bola visível e raio de 10 px a 640 de largura. Reexecutamos a geração HSV com a homografia e o score originais. Os candidatos que passam no limiar foram conferidos contra o cache. Separamos a geração de componentes, o corte do score e a escolha do candidato de maior score. Comparamos cada estágio com a medição e a estimativa já publicadas pela [trilha sob demanda](027-latencia-da-trilha-protegida.md).

Nos quadros sem candidata, reconstituímos os filtros de componentes a partir das máscaras do detector. Para componentes com centro a até 10 px do rótulo, registramos o último estágio alcançado entre os componentes próximos e o filtro que o rejeitou. Na ausência de componente próximo, inspecionamos a máscara de branco e a do campo num disco de raio 5 px ao redor do rótulo. Esse procedimento localiza o gargalo aparente da geração. Um componente que sobrevive à remoção de um filtro ainda pode ser descartado nas etapas seguintes.

## Evidência

| Etapa no detector original | Quadros |
|---|---:|
| Nenhuma candidata a até 10 px | 860 |
| Havia candidata correta, mas ficou abaixo do limiar | 94 |
| Havia candidata correta apta, mas outra ganhou no score | 1 |
| Melhor candidata correta | 1696 |

Dos 576 erros de estimativa na versão final, 510 coincidem com uma falha de geração do detector original, 38 com corte no score, 1 com erro de ranking e 27 com a melhor candidata correta no detector original. Entre os 860 casos sem candidata, foram 332 no anel de grama, 211 sem componente próximo apesar do branco local dentro do campo, 131 em forma, 86 com branco local excluído pela máscara do campo, 47 em área, 47 sem branco local e 6 em brancura residual. Dentro da faixa de 12 px abaixo da borda estimada, o anel foi o ponto de corte em 204 quadros.

De cerca de 2:00 até o fim, a estimativa acertou 205/545 (37,6%), ante 1870/2106 (88,8%) antes do trecho. O trecho reúne 340 dos 576 erros finais. A checagem visual mostra a bola junto à parede ou à trave e perto do pé, uma bola grande junto de um jogador (126,53 s) e quadros que podem precisar de revisão de visibilidade (132,53 s e 134,03 s). Estar acima da borda estimada da grama pode significar mudança de fundo, inclusive com a bola no chão.

## Piloto e decisão

O piloto reduziu a exigência de grama no anel de 50% para 25% para candidatas nos 12 px abaixo da borda, com o score original congelado. Surgiu uma candidata correta em 202 dos 860 quadros sem candidata original. Em 181 quadros do vídeo inteiro ela passou no score e preencheu a ausência de uma candidata correta apta. Entre os quadros de teste, houve 38 ganhos potenciais de candidata apta, dos quais 14 em quadros nos quais a estimativa final também errou. Houve pelo menos uma proposta adicional acima do limiar em 54 dos 872 quadros invisíveis de teste (66 dos 1518 no vídeo inteiro). São propostas, sem replay do filtro e sem mudança nas métricas do pipeline.

O relaxamento da borda fica como candidato a um teste local: conservar a prioridade da medição normal e usar a medição adicional somente dentro do gate já calculado pela covariância, com confirmação temporal antes de publicar a recuperação. Para perdas longas ou bola acima da máscara, avaliar separadamente a geração de candidatos por movimento compensado e contraste local, seguida de confirmação por sequência para reiniciar a trilha. Uma trilha ativa pode fornecer a região de busca. Após a perda, a confirmação de uma nova trajetória precisa de evidência do detector.

As marcações parciais devem indicar se o centro é localizável no quadro. Uma oclusão parcial com centro identificável pode entrar na métrica e receber uma marca de dificuldade. Se falta evidência visual para estimar o centro, convém marcar como ambíguo e publicar o resultado desse recorte separadamente. Quadros sem bola visível servem para avaliar medições indevidas e recuperação após a oclusão. Nenhum rótulo foi alterado nesta análise.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_denso/medir.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_denso/piloto_anel.py
```

Os CSVs por quadro e a montagem de revisão ficam na mesma pasta.

## Revisão (24/11) — Rótulo ambíguo no anotador

A tecla `x` registra visibilidade `-1` e deixa as coordenadas vazias. O leitor de rótulos usado na avaliação e no ajuste do score descarta essas linhas. Marcadores visíveis e invisíveis continuam com códigos 1 e 0. Revisar os quadros já rotulados exige abrir o anotador no modo regular, com `--every 1`. A opção `--hide-candidates` inicia a revisão sem as sugestões do detector.

```bash
.venv/bin/python -m tools.annotate videos/campo_lateral.MOV --every 1 --start 120 --hide-candidates
.venv/bin/python -m pytest -q tests/test_annotate.py
```

## Revisão (24/11) — Rótulos revisados e bola perto da câmera

A revisão humana começou no quadro 3599. O lateral agora tem 2595 quadros visíveis, 1520 invisíveis e 54 ambíguos. No intervalo 3958–4116, antes inteiramente visível, ficaram 106 visíveis, 17 invisíveis e 36 ambíguos. A versão final segue sem acertar os 106 quadros visíveis desse intervalo. Do quadro 3600 (cerca de 2:00) até o fim, a estimativa final mudou de 205/545 (37,6%) para 207/489 (42,3%) usando as mesmas saídas. No vídeo inteiro, o original acertou 2049/2595 (79,0%), e a versão final acertou 2077/2595 (80,0%). Na parte de teste congelada, a comparação ficou em 845/1229 (68,8%) e 853/1229 (69,4%).

A observação de que a bola perto da câmera ocupa boa parte da janela motivou um piloto de área, forma e anel. De 2:00 até cerca de 2:10, houve 127 quadros visíveis sem candidata correta. Em 70 havia branco dentro da região de campo perto do rótulo, mas nenhum componente com centro a até 10 px. Em 22 havia um componente próximo rejeitado por área. Uma bola cortada ou fundida com o fundo pode deslocar o centro do componente mesmo que o branco seja reconhecido.

Mantivemos a máscara, o modelo de score e o limiar originais. O piloto testa cada filtro isoladamente e os três juntos entre o quadro 3599 e o fim. A tabela conta quadros com proposta nova acima do limiar. A coluna de propostas fora da bola conta qualquer proposta adicional a mais de 10 px do rótulo nos quadros visíveis. Os 54 quadros ambíguos foram excluídos.

| Mudança | Nova candidata correta onde faltava candidata apta | Desses, a versão final errou | Quadro visível com proposta nova fora da bola | Quadro invisível com proposta nova |
|---|---:|---:|---:|---:|
| Área máxima de 900 para 3600 px² | 19 | 19 | 6 | 0 |
| Razão de aspecto de 2 para 4 e circularidade de 0,40 para 0,20 | 4 | 0 | 13 | 0 |
| Grama no anel de 50% para 25% | 31 | 14 | 75 | 3 |
| Três mudanças juntas | 56 | 34 | 160 | 7 |

O piloto favorece testar primeiro uma reserva de **área maior** quando falta a medida normal. A reserva deve entrar apenas no entorno previsto pela covariância de uma trilha ativa, com confirmação temporal. Os 19 quadros recuperados por área ficam entre os quadros 3715 e 3871. Outros casos, em que a bola só deixa parte do contorno ou preenche a janela local, exigem outra fonte para localizar o centro. Um teste posterior pode usar bordas ou movimento compensado para propor o centro e branco mais estampas coloridas para verificar sua aparência. Um histograma de uma janela preenchida pela bola pode indicar sua presença, mas não localizar o centro sozinho. O piloto só mediu candidatas e foi explorado no mesmo vídeo.

```bash
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_revisado/medir.py
PYTHONPATH="$PWD" .venv/bin/python outputs/experiments/detector_lateral_revisado/piloto_escala.py
```

Os valores agregados anteriores foram preservados neste relatório. O CSV anterior com o diagnóstico quadro a quadro foi sobrescrito durante o recálculo. O arquivo atual está em `outputs/experiments/detector_lateral_revisado/diagnostico.csv`.
