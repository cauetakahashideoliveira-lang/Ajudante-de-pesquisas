#!/usr/bin/env bash
# Refaz os dados do guia de campo e gera o PDF, tudo FORA do repositório (dados de terceiros; o repositório é público).
#
# Uso:  bash tools/guia-pdf/scripts/coleta.sh <pasta_de_trabalho> [etapa ...]
# Etapas, na ordem (sem etapa = todas):
#   listas    20 buscas no Google Maps por área (3 navegadores por área)            ~5 min
#   detalhes  abre cada lugar até 1 km do centro com 8+ avaliações (4 por área)    ~15 min
#   stats     estatísticas por área (alvos_*_stats.json)
#   osm       ruas do OpenStreetMap: extrato de Goiás (openstreetmap.fr) recortado   ~1 min
#   cnpj      base de CNPJ da Receita (nov/2026): baixa e filtra Goiânia/Aparecida   ~15 min
#   selecao   50 alvos por área (15 A + 35 B)
#   rota      rotas a pé pelas ruas, com horário de sábado
#   fotos     foto principal e fachada (Street View) de cada alvo                      ~5 min
#   casar     cruza alvos com o CNPJ (data de abertura, MEI)
#   textos    motivos e abordagem de cada ficha (data/doc.json)
#   clima     previsão hora a hora do sábado (Open-Meteo, sem chave) para a página do roteiro
#   pdf       mede as fichas, pagina e gera out/guia.pdf + prévias em PNG (out/prev/)
#
# Rede necessária: www.google.com, maps.gstatic.com, www.gstatic.com, lh3–lh6.googleusercontent.com,
# download.openstreetmap.fr, arquivos.receitafederal.gov.br, api.open-meteo.com.
# (overpass-api.de e download.geofabrik.de recusaram a conexão a partir da nuvem em 4/12/2026.)
set -euo pipefail
W=$(realpath -m "$1"); shift
ETAPAS=("$@"); [ ${#ETAPAS[@]} -eq 0 ] && ETAPAS=(listas detalhes stats osm cnpj selecao rota fotos casar textos clima pdf)
SC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)          # tools/guia-pdf/scripts
GP=$(dirname "$SC"); RP=$(dirname "$(dirname "$GP")")     # tools/guia-pdf e raiz do repositório
MES=${CNPJ_MES:-2026-11}
DIA=${DIA:-2026-12-05}    # o sábado do guia
CENTRO_pedro="-16.7137,-49.2527"; CENTRO_atheneu="-16.7447,-49.2005"
Q1=("salão de beleza" "barbearia" "clínica de estética" "dentista" "clínica" "academia" "pet shop")
Q2=("restaurante" "lanchonete" "hamburgueria" "açaí" "padaria" "loja de roupas" "ótica")
Q3=("loja de celular" "material de construção" "oficina mecânica" "supermercado" "papelaria" "cosméticos")

mkdir -p "$W"/{coleta,log,cnpj/zip,cnpj/go,osm_pbf} "$W"/pdf/{data,osm,out,img,fachada}
# build.py procura dados em pdf/ (BASE) e na pasta acima (SCR): o código entra por links simbólicos
for x in scripts fonts style.css; do ln -sfn "$GP/$x" "$W/pdf/$x"; done
cd "$W"
py() { python3 -I "$@"; }

roda() {
  case "$1" in
  listas)
    for area in pedro atheneu; do
      c=CENTRO_$area; at="${!c},16"; k=0
      for Q in Q1 Q2 Q3; do
        k=$((k + 1)); eval "qs=(\"\${$Q[@]}\")"
        node "$RP/tools/maps.mjs" --out "$W/coleta/maps_${area}_$k.jsonl" --at "$at" "${qs[@]}" > "$W/log/maps_${area}_$k.log" 2>&1 &
      done
    done
    wait
    py "$SC/junta_maps.py" "$W" ;;
  detalhes)
    for area in pedro atheneu; do
      node "$RP/tools/maps.mjs" --details "$W/coleta/${area}_det_in.jsonl" --out "$W/${area}_det.jsonl" --par 4 > "$W/log/det_$area.log" 2>&1 &
    done
    wait ;;
  stats)
    py "$SC/alvos.py" "$W/pedro_det.jsonl" "$W/coleta/lista_pedro.md" "$W/alvos_pedro_stats.json" -16.7137 -49.2527 "Setor Pedro Ludovico" > /dev/null
    py "$SC/alvos.py" "$W/atheneu_det.jsonl" "$W/coleta/lista_atheneu.md" "$W/alvos_atheneu_stats.json" -16.7447 -49.2005 "Parque Atheneu" > /dev/null ;;
  osm)
    curl -sfL -o "$W/osm_pbf/goias-latest.osm.pbf" https://download.openstreetmap.fr/extracts/south-america/brazil/central-west/goias-latest.osm.pbf
    python3 -c "import osmium" 2>/dev/null || pip install -q osmium
    py "$SC/osm_extrato.py" "$W/osm_pbf/goias-latest.osm.pbf" "$W/pdf/osm/osm.json" ;;
  cnpj)
    py "$RP/tools/cnpj_baixar.py" "$W/cnpj/zip" "$MES" Cnaes.zip Simples.zip $(printf "Estabelecimentos%d.zip " 0 1 2 3 4 5 6 7 8 9) > "$W/log/cnpj_dl.log"
    for i in 0 1 2 3 4 5 6 7 8 9; do
      (unzip -p "$W/cnpj/zip/Estabelecimentos$i.zip" | grep -aE '"GO";"(9373|9227)";' > "$W/cnpj/go/est$i.csv" || true) &
      [ $((i % 4)) -eq 3 ] && wait
    done
    wait
    py "$SC/simples_go.py" "$W/cnpj/zip/Simples.zip" "$W/cnpj/go" ;;
  selecao)
    py "$SC/selecionar.py" "$W" "$W/pdf/data/sel.json" "$W/pdf/data/urls.jsonl" ;;
  rota)
    py "$SC/rota.py" "$W/pdf/data/sel.json" "$W/pdf/osm/osm.json" "$W/pdf/data/rota.json" ;;
  fotos)
    node "$SC/fotos.mjs" "$W/pdf/data/urls.jsonl" "$W/pdf/data/fotos.jsonl" "$W/pdf/img" 2 > "$W/log/fotos.log" 2>&1 &
    node "$SC/fachada.mjs" "$W/pdf/data/urls.jsonl" "$W/pdf/data/fachada.jsonl" "$W/pdf/fachada" 2 > "$W/log/fachada.log" 2>&1 &
    wait ;;
  casar)
    py "$SC/cnpj_match.py" "$W/pdf/data/fotos.jsonl" "$W/cnpj/go" "$W/cnpj/zip/Cnaes.zip" "$W/pdf/data/cnpj.json" 2> "$W/log/cnpj_match.log" ;;
  textos)
    py "$SC/textos.py" "$W/pdf/data/rota.json" "$W/pdf/data/fotos.jsonl" "$W/pdf/data/fachada.jsonl" "$W/pdf/data/cnpj.json" "$W/pdf/data/doc.json" > "$W/log/textos.log" ;;
  clima)
    curl -sf "https://api.open-meteo.com/v1/forecast?latitude=-16.73&longitude=-49.23&hourly=temperature_2m,precipitation_probability,precipitation&daily=sunrise,sunset,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum&timezone=America%2FSao_Paulo&start_date=$DIA&end_date=$DIA" > "$W/pdf/data/clima_bruto.json"
    py -c 'import datetime, json, sys
d = json.load(open(sys.argv[1]))
d["consultado"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).strftime("%d/%m/%Y, %Hh%M")
json.dump(d, open(sys.argv[2], "w"))' "$W/pdf/data/clima_bruto.json" "$W/pdf/data/clima.json" ;;
  pdf)
    rm -rf "$W/pdf/out/img" "$W/pdf/out/prev"; mkdir -p "$W/pdf/out/prev"
    py "$W/pdf/scripts/build.py" measure
    node "$SC/render.mjs" measure "$W/pdf/out/medir.html" "$W/pdf/out/alturas.json"
    py "$W/pdf/scripts/build.py" final
    node "$SC/render.mjs" pdf "$W/pdf/out/guia.html" "$W/pdf/out/guia.pdf"
    pdftoppm -r 80 -png "$W/pdf/out/guia.pdf" "$W/pdf/out/prev/p"
    pdfinfo "$W/pdf/out/guia.pdf" | grep -E "Pages|File size" ;;
  *) echo "etapa desconhecida: $1" >&2; exit 2 ;;
  esac
}

for e in "${ETAPAS[@]}"; do
  echo "== $e ($(date +%H:%M:%S))"
  roda "$e"
done
