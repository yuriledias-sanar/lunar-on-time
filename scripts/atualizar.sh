#!/usr/bin/env bash
# Atualiza o index.html com os dados do Metabase, com proteções:
# o index.html atual só é substituído se TODAS as verificações passarem.
# Variáveis: METABASE_URL, METABASE_API_KEY (obrigatórias); CARD_ID (padrão 18505).
set -euo pipefail

: "${METABASE_URL:?Falta o secret METABASE_URL}"
: "${METABASE_API_KEY:?Falta o secret METABASE_API_KEY}"
CARD_ID="${CARD_ID:-18505}"
DATA="$(TZ=America/Sao_Paulo date +%d/%m/%Y)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "1/4 Baixando a consulta (card ${CARD_ID}) do Metabase..."
HTTP="$(curl -sS -m 1500 -o "$TMP/catalogo.csv" -w '%{http_code}' -X POST \
  -H "x-api-key: ${METABASE_API_KEY}" --data 'format_rows=false' \
  "${METABASE_URL%/}/api/card/${CARD_ID}/query/csv" || true)"
if [ "$HTTP" != "200" ]; then
  echo "ERRO: o Metabase respondeu HTTP ${HTTP:-sem resposta}. Nada foi alterado."
  head -c 300 "$TMP/catalogo.csv" 2>/dev/null || true; echo
  exit 1
fi
echo "    $(wc -l < "$TMP/catalogo.csv") linhas, $(du -h "$TMP/catalogo.csv" | cut -f1)"

echo "2/4 Gerando a página nova (com conferências)..."
python3 gerar_pagina.py "$TMP/catalogo.csv" --modelo index.html --saida "$TMP/index.html" --data "$DATA" --proteger

echo "3/4 Testando a página nova no navegador..."
node testar_pagina.js "$TMP/index.html"

echo "4/4 Tudo certo, instalando a página nova."
cp "$TMP/index.html" index.html
