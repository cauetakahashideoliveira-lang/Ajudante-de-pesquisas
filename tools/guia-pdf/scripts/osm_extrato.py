#!/usr/bin/env python3
"""Recorta ruas, rios e áreas verdes de um extrato .osm.pbf e grava no mesmo formato do Overpass ('out geom').
Alternativa quando os servidores do Overpass não respondem: o extrato de Goiás fica em
https://download.openstreetmap.fr/extracts/south-america/brazil/central-west/goias-latest.osm.pbf
Uso: python3 -I osm_extrato.py <arquivo.osm.pbf> <saida.json> [sul oeste norte leste]"""
import json, re, sys
import osmium

pbf, saida = sys.argv[1:3]
S, W, N, E = map(float, sys.argv[3:7]) if len(sys.argv) >= 7 else (-16.790, -49.285, -16.680, -49.170)
HW = re.compile(r"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|pedestrian)(_link)?$")


def interessa(t):
    if HW.match(t.get("highway", "")):
        return True
    if "waterway" in t:
        return True
    if t.get("leisure") in ("park", "garden") or t.get("landuse") in ("forest", "grass", "recreation_ground"):
        return True
    return t.get("natural") in ("wood", "water")


elems = []
fp = (osmium.FileProcessor(pbf).with_locations()
      .with_filter(osmium.filter.KeyFilter("highway", "waterway", "leisure", "landuse", "natural")))
for o in fp:
    if not isinstance(o, osmium.osm.Way):
        continue
    t = dict(o.tags)
    if not interessa(t):
        continue
    nos, geo = [], []
    dentro = False
    for n in o.nodes:
        if not n.location.valid():
            continue
        la, lo = n.location.lat, n.location.lon
        nos.append(n.ref)
        geo.append({"lat": round(la, 7), "lon": round(lo, 7)})
        if S <= la <= N and W <= lo <= E:
            dentro = True
    if dentro and len(geo) >= 2:
        elems.append({"type": "way", "id": o.id, "nodes": nos, "geometry": geo, "tags": t})
json.dump({"elements": elems, "osm3s": {"copyright": "© colaboradores do OpenStreetMap, ODbL"}}, open(saida, "w"))
print(len(elems), "vias e áreas no recorte", (S, W, N, E))
