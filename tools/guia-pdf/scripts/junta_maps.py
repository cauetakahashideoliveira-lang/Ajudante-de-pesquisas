#!/usr/bin/env python3
"""Junta as listas do Google Maps de cada área (um registro por lugar) e monta a entrada da etapa de detalhes:
lugares até 1 km do centro da área com 8 ou mais avaliações (o mesmo recorte das tabelas do relatório).
Uso: python3 -I junta_maps.py <pasta_de_trabalho>   (lê coleta/maps_<area>_*.jsonl; grava maps_<area>.jsonl e coleta/<area>_det_in.jsonl)"""
import glob, json, math, sys

W = sys.argv[1]
CENTROS = {"pedro": (-16.7137, -49.2527), "atheneu": (-16.7447, -49.2005)}


def dist(r, c):
    dy = (r["lat"] - c[0]) * 111.32
    dx = (r["lng"] - c[1]) * 111.32 * math.cos(math.radians(c[0]))
    return math.hypot(dx, dy)


for area, c in CENTROS.items():
    rows = {}
    for p in sorted(glob.glob(f"{W}/coleta/maps_{area}_*.jsonl")):
        for l in open(p):
            r = json.loads(l)
            if r.get("lat") is None or not r.get("url"):
                continue
            old = rows.get(r["url"])
            if old is None or (r.get("avaliacoes") or 0) > (old.get("avaliacoes") or 0):
                rows[r["url"]] = r
    u = list(rows.values())
    with open(f"{W}/maps_{area}.jsonl", "w") as f:
        for r in u:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    det = [r for r in u if dist(r, c) <= 1.0 and (r.get("avaliacoes") or 0) >= 8]
    with open(f"{W}/coleta/{area}_det_in.jsonl", "w") as f:
        for r in det:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(area, "lugares", len(u), "| a detalhar (até 1 km, 8+ avaliações)", len(det),
          "| 20+ avaliações até 600 m", sum(1 for r in u if dist(r, c) <= 0.6 and (r.get("avaliacoes") or 0) >= 20),
          "| até 1 km", sum(1 for r in u if dist(r, c) <= 1.0 and (r.get("avaliacoes") or 0) >= 20))
