# Lunar On Time

Catálogo de pacotes no LUNAR (consulta de 18/11/2026): cursos, reaproveitamento de aulas e divergências por trilha.

Página estática única (`index.html`), sem build e sem servidor. Os dados ficam embutidos no próprio arquivo.

## Ver online (GitHub Pages)

`https://yuriledias-sanar.github.io/lunar-on-time/`

## Ver localmente

Abra o `index.html` no navegador.

## Atualizar os dados

1. No Metabase, rode a consulta mestra do catálogo e exporte o resultado em CSV (pode ser zipado).
2. Gere a página nova:

```bash
python3 gerar_pagina.py caminho/do/catalogo.csv
```

O script troca só os dados embutidos e o carimbo de data no `index.html`.
Precisa apenas de Python 3, sem bibliotecas extras.
