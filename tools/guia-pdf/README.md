# Guia de campo em PDF (prospecção Goiânia, 5/12/2026) — trabalho em andamento

Só o código está aqui. Dados, fotos e o PDF ficam fora (repositório público: nomes e endereços de terceiros).
Para regenerar, recrie `data/` (sel.json, rota.json, fotos.jsonl, fachada.jsonl, cnpj.json), `img/`, `fachada/`, `osm/osm.json`
com os scripts (selecionar.py, rota.py, fotos.mjs, fachada.mjs, cnpj_match.py) e `tools/maps.mjs`.
`build.py` espera os arquivos `alvos_*_stats.json` e `maps_*.jsonl` na pasta acima de `pdf/`.

Build:
    python3 -I scripts/textos.py data/rota.json data/fotos.jsonl data/fachada.jsonl data/cnpj.json data/doc.json
    python3 -I scripts/build.py measure && node scripts/render.mjs measure out/medir.html out/alturas.json
    python3 -I scripts/build.py final && node scripts/render.mjs pdf out/guia.html out/guia.pdf
    pdftoppm -r 90 -png out/guia.pdf probe/p   # conferir

## Feito nesta rodada (ainda não revisado visualmente; última renderização: 34 páginas)
Fichas A redesenhadas (3 faixas, ~80 mm, 3 por página), B compactas; mapas das rotas menores com itinerário cabendo;
capa com rótulos abaixo dos grupos e distância real do almoço (7,5 km); linha do tempo até 22h; tabela dos seis bairros;
contraste do painel escuro; referências de conversão; escada de oferta menor; glossário (p. 07) e checklist (p. 08).

## Falta
1. Revisar todas as páginas renderizadas (fichas: 3 A por página sem estourar; reservas: aproveitamento; p. 03 tabela vs. rodapé de fontes).
2. Enviar o PDF ao usuário (não commitar o PDF).
