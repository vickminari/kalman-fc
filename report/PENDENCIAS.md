# Pendências finais do relatório (José Victor)

Estado em 08/12, depois da revisão do Gabriel. O relatório tem 7 páginas, e o enunciado pede de 4 a 6. Apagar este arquivo quando tudo estiver resolvido.

## 1. Link do vídeo de demonstração

O relatório só tem o link do repositório (Materiais e métodos, parágrafo "Vídeos e marcações"). O vídeo já está no README, então o README pode bastar. Se quiser no PDF, uma linha junto do link do GitHub resolve.

## 2. Causa da queda de acerto no `lateral_c` (alinhar ou não)

- **Conclusão:** "com outra iluminação e outro balanço de branco, o acerto caiu de 81,5% para 66,6%".
- **4.5, Limitações:** "o acerto cai de 81,5% para 66,6%, principalmente porque a bola, meio na sombra, é segmentada em pedaços".

As duas versões não se contradizem, mas dão causas diferentes. Decidir se uma delas muda.

## 3. Filtro em metros (F2)

A frase sobre o F2 saiu quando o campo virtual foi reescrito. Ela dizia que o filtro também roda em metros, com Σm propagado pelo jacobiano da homografia. Hoje o relatório fala só do minimapa. Decidir se o F2 volta, em uma frase no parágrafo "Campo virtual" de Materiais e métodos. Números no report 009.

## 4. Conferir o erro mediano em 4.1

Em 4.1 (Trajetória crua × filtrada), o texto diz que o erro mediano da estimativa e o da medição são quase iguais: 2,14 e 2,17 px no `campo_lateral`, 2,55 e 2,53 px no `lateral_c`. Não achei nos reports qual valor é de qual. Se os valores estiverem na saída do E1, dá para dizer qual é qual, por exemplo "2,14 px na medição e 2,17 px na estimativa".

## 5. Refazer no Windows os números do campo virtual

Os números abaixo foram medidos no Mac (ARM). O resto do relatório usa os do Windows (x86). O relatório **não** avisa dessa diferença, então é preciso trocar os números pelos do Windows.

**Comandos** (a partir da raiz do repositório):

```bash
python -m src.main videos/lateral_c.MOV --scorer data/models/ball_scorer_campo_lateral.json --save-video --tag fig_minimapa
python -m report.figuras minimapa
```

O segundo comando regrava `report/figs/minimapa.jpg` e imprime:
- `velocidade nos quadros com medição: mediana X km/h, p95 Y km/h`;
- `desenho do minimapa: Z ms por quadro`.

**Trechos do `report/relatorio.tex` para atualizar:**

| Onde | Texto atual (Mac) | Trocar por |
|---|---|---|
| 4.4 Campo virtual | "mediana de 4,7~km/h e percentil 95 de 24~km/h" | mediana X e p95 Y |
| 4.5 Desempenho e limitações | "o desenho do minimapa, cerca de 0,6~ms (medido à parte)" | Z |
| Figura 5 | quadro 961 do `lateral_c` | conferir se, no Windows, o quadro 961 ainda mostra a bola rastreada com o rastro. Se não mostrar, mudar o parâmetro `quadro` de `minimapa()` em `report/figuras.py` e o número na legenda |

Os valores da calibração em 4.4 (2,4 px, 2,13 m, 1,14 m e 0,30 m) vêm só dos marcos e não dependem da máquina.

Depois, atualizar a revisão de 08/12 do `reports/009` com os números do Windows.

## 6. Atualizar o README

- "Relatório (PDF, 6 páginas)": corrigir o número de páginas se a entrega for com 7.
- Na seção de figuras do relatório, acrescentar `python -m report.figuras minimapa`, que depende da rodada `--tag fig_minimapa` do item 5.
- Conferir se o link do vídeo (item 1) está como deve.

## Para gerar o PDF

```bash
cd report && pdflatex relatorio && bibtex relatorio && pdflatex relatorio && pdflatex relatorio
```
