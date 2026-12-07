# 022 — Proteção da trilha original e recuperação aérea

**Data** 23/11/2026

## Contexto

Na [ablação temporal](021-confirmacao-temporal-de-bola-aerea.md), uma medição aérea falsa podia deslocar a trilha e causar vários erros de predição. Testamos a arbitragem de duas saídas causais em paralelo. O Kalman original continua recebendo só as medições originais. A hipótese aérea pode preencher um quadro sem atualizar esse filtro. O replay aéreo usa a variante com HSV sem penalização adicional pela predição anterior.

## Alternativas e método

1. Proteger as medições originais. A saída aérea fica disponível quando o original só tem predição ou está ausente.
2. Preencher exclusivamente lacunas. Preservar qualquer estimativa original, inclusive uma predição sem medição.
3. Confirmar persistência. Exigir que a extensão tenha aceitado medições aéreas em três dos quatro últimos quadros, incluindo o atual.
4. Limitar a recuperação a 45 quadros após a última medição confirmada da trilha original, cerca de 1,5 s. A duração foi avaliada depois de identificar que os falsos residuais ocorriam principalmente na ausência prolongada da bola.
5. Testar também uma âncora espacial. Extrapolar para trás o trecho aéreo curto e exigir proximidade com a última medição original confirmada, com tolerância crescente e a mesma idade máxima.

Os critérios de acerto são os mesmos do [report 021](021-confirmacao-temporal-de-bola-aerea.md). A avaliação geral usa as 590 marcações visíveis das metades de teste. Os chutes usam as 54 marcações densas já revisadas. A arbitragem usa os mesmos conjuntos avaliados nas etapas anteriores. A janela escolhida ainda precisa de validação em novos lances. A regra de preenchimento preserva cada estimativa da referência por construção.

```bash
.venv/bin/python -m experiments.aerial_temporal \
  videos/campo_lateral.MOV videos/campo_centro.MOV \
  --dense data/annotations_aerial/long_flights.csv
.venv/bin/python -m experiments.aerial_guard
.venv/bin/python -m pytest -q
```

## Evidência

| Variante | Medições corretas nos chutes, lateral / centro | Acerto estimado no teste, lateral / centro | Medições com bola invisível, lateral / centro |
|---|---:|---:|---:|
| Referência | 0 / 0 | 73,4% / 70,0% | 2 / 0 |
| Extensão integrada | 6 / 22 | 55,7% / 59,5% | 42 / 1 |
| Proteger as medições originais | 6 / 22 | 72,6% / 70,0% | 42 / 1 |
| Preencher só lacunas | 4 / 20 | 73,8% / 71,4% | 32 / 1 |
| Lacuna + persistência | 4 / 18 | 73,8% / 71,4% | 11 / 0 |
| Lacuna + persistência + medição original recente | 4 / 17 | **73,8% / 70,8%** | **3 / 0** |
| Lacuna + âncora espacial | 0 / 1 | 73,4% / 70,0% | 2 / 0 |

A configuração com persistência e medição recente ganhou uma estimativa correta nas marcações regulares do lateral e três no centro. As variantes que preenchem exclusivamente lacunas preservaram os acertos da referência. Na versão com medição recente, o número de estimativas visíveis fora de 10 px também ficou igual ao da referência, 45 por vídeo. As 21 medições corretas nos chutes preservam 75% das 28 da extensão integrada. A classificação geral mede marcas regulares, e a contagem densa mede dois clipes em separado.

No lateral, a regra de persistência sem idade máxima tinha nove falsos novos quando a bola estava invisível. Oito ocorreram de 2075 a 2120, quando a última medição original confirmada tinha de 60 a 105 quadros. A janela deixou um falso novo no quadro 2040, em torno de 1:08, na cabeça do jogador de amarelo. A âncora espacial rejeitou esse falso e recuperou apenas um quadro nos dois trechos aéreos.

## Decisão

Manter a proteção da trilha original como configuração experimental preferida. A janela com persistência recuperou parte substancial do ganho nos chutes sem suprimir estimativas da referência. O falso restante evidencia que movimento persistente e idade recente podem ocorrer numa pessoa. Antes de ativar no pipeline principal, avaliar a janela em chutes completos reservados para teste e medir a latência de executar as duas trilhas. As saídas desta ablação estão em `outputs/experiments/aerial_guard/`.
