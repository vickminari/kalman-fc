# 028 — Novas marcações manuais do lateral

**Data** 23/11/2026

O CSV regular do lateral passou de 810 para 1304 quadros rotulados. Em relação ao commit `3405e91`, há 494 quadros novos (entre 2 e 619), 115 revisões nas coordenadas ou na visibilidade de quadros que já tinham rótulo e nenhuma remoção. As novas marcações foram feitas pelo usuário.

Comparamos as saídas F1 já exportadas, com os mesmos modelos e raio de 10 px a 640 px de largura. O log protegido coincide em posições e uso de blob com a execução sob demanda. Mantivemos o corte de teste no quadro 2012, também registrado no JSON do modelo. Recalcular o corte pela mediana do CSV expandido jogaria o início do teste para o quadro 777, dentro da faixa usada originalmente para ajustar o score.

| Amostra | Visíveis | Estimativas corretas original / final | Medições corretas original / final | Medições com bola invisível original / final |
|---|---:|---:|---:|---:|
| Só os quadros novos | 477 | 462 / 462 | 393 / 393 | 5 / 5 |
| Todas as marcações regulares anteriores | 510 | 413 / 419 | 340 / 345 | 4 / 3 |
| Todas as marcações regulares atuais | 986 | 875 / 881 | 733 / 738 | 9 / 8 |
| Teste original e atualizado (corte em 2012) | 237 | 174 / 176 | 150 / 152 | 2 / 1 |

Os 494 quadros novos ficam antes do corte e fora das janelas densas já anotadas. Nenhum mudou de acerto para erro ou de erro para acerto entre o original e a versão final. Com a amostra regular ampliada, o acerto descritivo da versão final subiu de 82,2% para 89,4%, enquanto o original subiu de 81,0% para 88,7%. O resultado de teste continua em 73,4% no original e 74,3% na versão final. As métricas dos chutes e do centro continuam separadas. Os modelos não foram retreinados e a amostra ampliada não foi usada para declarar ganho em teste.

Para reproduzir a comparação com os CSVs congelados dos [relatórios 025](025-borrao-na-retomada-de-chutes.md) e [026](026-blobs-locais-apos-a-retomada.md):

```bash
.venv/bin/python - <<'PY'
from io import BytesIO
from pathlib import Path
from subprocess import check_output

import pandas as pd

from experiments.track_diagnostics import split_frame
from src.evaluation import evaluate_track, load_annotations

path = Path("data/annotations/campo_lateral.csv")
old = pd.read_csv(BytesIO(check_output(["git", "show", f"3405e91:{path}"])))
old = old.assign(gx=old.x / 3, gy=old.y / 3)
current = load_annotations(path, 640 / 1920)
split = split_frame(old)
samples = {
    "novos": current[~current.frame.isin(old.frame)],
    "todos antes": old,
    "todos agora": current,
    "teste antes": old[old.frame >= split],
    "teste agora": current[current.frame >= split],
}
logs = {
    "original": "kick_blur/campo_lateral_original.csv",
    "final": "kick_motion/campo_lateral_blob_protegido.csv",
}
for name, source in logs.items():
    log = pd.read_csv(Path("outputs/experiments") / source)
    for sample, labels in samples.items():
        print(name, sample, evaluate_track(log, labels))
PY
```

## Revisão (24/11) — Preenchimento de lacunas

O anotador ganhou o modo `--missing-only` para continuar a marcação humana no CSV regular. Ele começa na primeira lacuna e avança para a próxima a cada clique, incluindo quadros fora do passo da amostragem anterior. O modo protege os rótulos existentes de edições acidentais e inicia com as sugestões do detector desligadas. Usa como referência o CSV indicado no anotador. As marcações complementares permanecem nos arquivos já usados nos experimentos.

```bash
.venv/bin/python -m tools.annotate videos/campo_lateral.MOV --missing-only
.venv/bin/python -m pytest -q tests/test_annotate.py
```

### Lateral completo (24/11)

A marcação pelo usuário chegou aos 4169 quadros, 2651 com bola visível e 1518 com bola invisível. A série de índices cobre de 0 a 4168, sem lacunas ou duplicatas. As coordenadas dos rótulos visíveis estão dentro da imagem e as dos invisíveis estão vazias. A avaliação usa o CSV regular completo e as mesmas saídas congeladas. O corte do teste continua no quadro 2012.

| Amostra | Visíveis | Detector original com score | Medição aceita no original | Estimativa original | Estimativa com retomada e ajustes locais | Medição aceita na versão final | Estimativa da versão final |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vídeo completo | 2651 | 1696 | 1651 | 2046 | 2072 | 1679 | 2075 |
| Teste original, agora com rótulos densos | 1285 | 741 | 718 | 842 | 848 | 729 | 851 |
| Quatro janelas de chute de 15 quadros | 56 | 22 | 0 | 1 | 23 | 22 | 26 |

No vídeo completo, o detector isolado acertou 64,0%, o Kalman original 77,2% e a variante final 78,3%. A comparação pareada entre as duas versões com filtro tem 29 ganhos e nenhuma perda de acerto. Na versão final, 397 estimativas acertaram sem medição aceita, e uma estimativa ficou fora do raio apesar de a medição estar dentro. O acerto de 89,4% registrado na amostra de 986 quadros visíveis refletia a composição daquela amostra. As saídas do rastreador e os modelos são os mesmos.

Os quatro recortes de chute começam em 1100, 1992, 2740 e 3880. Usamos os rótulos humanos novos também nos quadros omitidos antes por ambiguidade, conforme os rótulos registrados. Os recortes contêm 25 dos 29 acertos extras de estimativa. No teste com corte fixo, o ganho da versão final foi de 9 quadros (65,5% para 66,2%). Nas 1518 marcações de bola invisível, as medições aceitas baixaram de 34 para 32, e as saídas de estimativa passaram de 304 para 314. Uma saída de estimativa nesses momentos indica que a trilha segue prevendo ou mantém uma posição. Ela não tem uma posição de referência para medir acerto.

Para reproduzir a tabela, use o comando da [revisão do E1](016-e1-trajetoria-crua-x-filtrada.md#revisão-2311--f1-com-retomada-e-blobs-sob-demanda) com as seguintes seleções, mantendo apenas o vídeo lateral. Para a coluna da retomada com ajustes locais, inclua o log `kick_blur/campo_lateral_score_e_forma.csv` com prefixo `est` na lista de saídas avaliadas.

```python
visible = ann[ann.visible.eq(1)]
samples = {
    "vídeo completo": visible,
    "teste original": visible[visible.frame >= split],
    "chutes": visible[visible.frame.map(
        lambda frame: any(start <= frame < start + 15 for start in (1100, 1992, 2740, 3880))
    )],
}
```
