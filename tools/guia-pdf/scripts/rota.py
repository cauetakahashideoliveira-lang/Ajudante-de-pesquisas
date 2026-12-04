#!/usr/bin/env python3
"""Monta a rota de visitas de cada área, com distância a pé pelas ruas do OpenStreetMap:
todos os alvos A que cabem no horário de sábado, mais os B que ficam no caminho, sem passar do fim da janela.
Os demais B viram "reserva", com a parada mais próxima.
Uso: python3 -I rota.py <sel.json> <osm.json> <saida.json>"""
import json, math, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ruas

sel = json.load(open(sys.argv[1]))
G = ruas.Grafo(sys.argv[2])
VEL = 4.5 / 60      # km por minuto a pé
T_VISITA = {"A": 7, "B": 4}
JANELA = {"pedro": (7.75, 11.5), "atheneu": (15.5, 19.75)}
DESVIO_MAX_B = 0.30  # km a mais de caminhada para encaixar um B


def intervalos(txt):
    if not txt:
        return None
    if "24 horas" in txt:
        return [(0, 24)]
    h = [int(a) + int(b) / 60 for a, b in re.findall(r"(\d{1,2}):(\d{2})", txt)]
    iv = []
    for i in range(0, len(h) - 1, 2):
        ab, fe = h[i], h[i + 1]
        if fe <= ab:
            fe += 24
        iv.append((ab, fe))
    return iv or None


def simula(ordem, M, ini, fim):
    t = ini * 60
    custo = dist = 0.0
    etas = []
    prev = None
    for a in ordem:
        if prev is not None:
            d = M[prev["k"]][a["k"]]
            dist += d
            t += d / VEL
        iv = a["iv"]
        if iv:
            ok = [x for x in iv if t <= (x[1] - 0.34) * 60]
            if not ok:
                custo += 400
            else:
                ab = ok[0][0] * 60
                if t < ab:
                    custo += (ab - t) * 0.6
                    t = ab
        etas.append(t)
        t += T_VISITA[a["classe"]]
        prev = a
    custo += dist / VEL + max(0, t - fim * 60) * 4
    return custo, dist, etas, t


def otimiza(rota, M, ini, fim, iters=50000, seed=11):
    n = len(rota)
    if n <= 2:
        return rota
    rnd = random.Random(seed)
    best = None
    for s in range(n):
        rest = set(range(n)) - {s}
        o = [s]
        while rest:
            j = min(rest, key=lambda k: M[rota[o[-1]]["k"]][rota[k]["k"]])
            o.append(j); rest.remove(j)
        c = simula([rota[i] for i in o], M, ini, fim)[0]
        if best is None or c < best[0]:
            best = (c, o)
    cur_c, cur = best
    for it in range(iters):
        T = 25.0 * (1 - it / iters) + 0.01
        i, j = sorted(rnd.sample(range(n), 2))
        r = rnd.random()
        if r < 0.5:
            cand = cur[:i] + cur[i:j + 1][::-1] + cur[j + 1:]
        elif r < 0.85:
            x = cur[i]; cand = cur[:i] + cur[i + 1:]; cand.insert(j, x)
        else:
            cand = cur[:]; cand[i], cand[j] = cand[j], cand[i]
        c = simula([rota[k] for k in cand], M, ini, fim)[0]
        if c < cur_c or rnd.random() < math.exp((cur_c - c) / T):
            cur, cur_c = cand, c
            if c < best[0]:
                best = (c, cand[:])
    return [rota[i] for i in best[1]]


out = {}
for area, v in sel.items():
    ini, fim = JANELA[area]
    todos = [dict(a) for a in v["alvos"]]
    # matriz de distâncias a pé entre todos os 50 alvos da área
    nos = []
    for k, a in enumerate(todos):
        a["k"] = k
        n, dsnap = G.mais_proximo(a["lat"], a["lng"])
        a["no"], a["snap_km"] = n, dsnap
        nos.append(n)
    M = [[0.0] * len(todos) for _ in todos]
    PREV = {}
    for i, a in enumerate(todos):
        dist, prev = G.dijkstra(a["no"], set(nos), limite=9.0)
        PREV[i] = prev
        for j, b in enumerate(todos):
            if i != j:
                dd = dist.get(b["no"])
                M[i][j] = (dd + a["snap_km"] + b["snap_km"]) if dd is not None else ruas.hav((a["lat"], a["lng"]), (b["lat"], b["lng"])) * 1.4
    cand, fora = [], []
    for a in todos:
        a["iv"] = intervalos(a["sab_txt"])
        a["horario_presumido"] = False
        if not a["iv"] and a["bloco"] == "noite" and area == "atheneu":
            a["iv"] = [(18.0, 23.5)]; a["horario_presumido"] = True
        elif not a["iv"] and a["bloco"] == "dia":
            a["iv"] = [(8.0, 17.5)]; a["horario_presumido"] = True
        if a["iv"] and all(x[1] - 0.34 < ini + 0.25 for x in a["iv"]):
            a["motivo_fora"] = "fecha antes de vocês chegarem ao bairro"
            fora.append(a); continue
        if a["iv"] and all(x[0] > fim - 0.1 for x in a["iv"]):
            a["motivo_fora"] = "abre depois do fim da janela"
            fora.append(a); continue
        if area == "pedro" and a["bloco"] == "noite" and not a["iv"]:
            a["motivo_fora"] = "costuma abrir à noite"
            fora.append(a); continue
        cand.append(a)
    rota = otimiza([a for a in cand if a["classe"] == "A"], M, ini, fim)
    reserva = []
    for b in sorted([a for a in cand if a["classe"] == "B"], key=lambda a: -a["score"]):
        base = simula(rota, M, ini, fim)
        melhor = None
        for pos in range(len(rota) + 1):
            r2 = rota[:pos] + [b] + rota[pos:]
            s = simula(r2, M, ini, fim)
            extra = s[1] - base[1]
            atraso_novo = s[0] - base[0] - extra / VEL
            if extra <= DESVIO_MAX_B and s[3] <= fim * 60 and atraso_novo < T_VISITA["B"] * 1.5 + 1:
                if melhor is None or s[0] < melhor[0]:
                    melhor = (s[0], pos)
        if melhor:
            rota.insert(melhor[1], b)
        else:
            reserva.append(b)
    rota = otimiza(rota, M, ini, fim, iters=80000)
    custo, dist, etas, tfim = simula(rota, M, ini, fim)
    prev = None
    for k, (a, t) in enumerate(zip(rota, etas), 1):
        a["seq"] = k
        a["eta_min"] = round(t)
        a["dist_ant_m"] = int(round(M[prev["k"]][a["k"]] * 1000, -1)) if prev else 0
        a["trecho"] = G.caminho(PREV[prev["k"]], prev["no"], a["no"]) if prev else None
        if a["trecho"]:
            a["trecho"] = [[prev["lat"], prev["lng"]]] + [list(p) for p in a["trecho"]] + [[a["lat"], a["lng"]]]
        prev = a
    for b in reserva:
        j = min(rota, key=lambda r: M[r["k"]][b["k"]])
        b["perto_de"] = j["seq"]
        b["perto_m"] = int(round(M[j["k"]][b["k"]] * 1000, -1))
    reserva.sort(key=lambda b: (b["perto_de"], b["perto_m"]))
    for a in todos:
        a.pop("no", None)
    out[area] = {**{k: v[k] for k in ("titulo", "centro", "total_candidatos", "n_independentes", "aval_ind", "pontos_ind")},
                 "janela": [ini, fim], "rota": rota, "reserva": reserva, "fora": fora, "dist_km": round(dist, 2),
                 "fim_min": round(tfim)}
    na = sum(1 for a in rota if a["classe"] == "A")
    print(area, len(rota), "paradas (", na, "A )", round(dist, 2), "km a pé; fim", f"{int(tfim//60)}h{int(tfim%60):02d}",
          "| reserva", len(reserva), "| fora", len(fora))
    for a in rota:
        t = a["eta_min"]
        print(f'   {a["seq"]:2} {a["classe"]} {t//60}h{t%60:02d} +{a["dist_ant_m"]:4}m {a["nome"][:34]:34} {a["sab_txt"]}{" (presumido)" if a["horario_presumido"] else ""}')
json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False)
