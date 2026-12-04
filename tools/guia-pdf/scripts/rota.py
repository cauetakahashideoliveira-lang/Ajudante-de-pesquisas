#!/usr/bin/env python3
"""Monta as rotas de visita de cada área, com distância a pé pelas ruas do OpenStreetMap.
Cada área tem um ou mais blocos de horário; cada alvo vai para o último bloco em que dá para visitá-lo
(assim o bloco da manhã fica com quem fecha ao meio-dia). Restaurante que só abre no almoço vai para o bloco
"almoco", quando a área tem um. Em cada bloco: todos os A que cabem, mais os B que ficam no caminho, sem passar
do fim da janela. Os demais viram "reserva", com a parada mais próxima.
Uso: python3 -I rota.py <sel.json> <osm.json> <saida.json>"""
import json, math, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ruas

sel = json.load(open(sys.argv[1]))
G = ruas.Grafo(sys.argv[2])
VEL = 4.5 / 60      # km por minuto a pé
T_VISITA = {"A": 7, "B": 4}
# blocos do dia, em ordem: (área, nome, início, fim em horas do sábado, desvio máximo em km para encaixar um B)
# O Parque Atheneu abre o dia (perto de casa e com bons alvos que fecham ao meio-dia), o Pedro Ludovico fica
# com o fim da manhã (a maioria fecha entre 12h e 14h), e o resto do dia volta para o Parque Atheneu.
BLOCOS_DIA = [("atheneu", "manha", 8.0, 9.42, 0.9), ("pedro", "manha", 9.83, 13.0, 0.30),
              ("atheneu", "almoco", 13.33, 14.35, 1.5), ("atheneu", "tarde", 15.5, 19.75, 0.35)]
# no bloco do almoço a primeira parada é onde vocês almoçam: 30 min antes de seguir
PRIMEIRA_LONGA = {"almoco": 30}
_primeira = 0
BLOCOS = {}
for _ar, _n, _i, _f, _d in BLOCOS_DIA:
    BLOCOS.setdefault(_ar, []).append((_n, _i, _f, _d))
ALMOCO = re.compile(r"restaurante|self-service|marmit", re.I)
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
        t += _primeira if (_primeira and prev is None) else T_VISITA[a["classe"]]
        prev = a
    custo += dist / VEL + max(0, t - fim * 60) * 4
    return custo, dist, etas, t


def otimiza(rota, M, ini, fim, iters=50000, seed=11):
    n = len(rota)
    if n <= 1:
        return rota
    if n == 2:
        return min((rota, rota[::-1]), key=lambda o: simula(o, M, ini, fim)[0])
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


def sem_pico_almoco(iv):
    """restaurante: nada de visita entre 11h e 14h (o dono está no balcão ou na cozinha)"""
    out = []
    for a, b in iv:
        if b <= 11 or a >= 14:
            out.append((a, b)); continue
        if a < 11:
            out.append((a, 11.0))
        if b > 14:
            out.append((14.0, b))
    return out or iv


def visitavel(a, ini, fim):
    """dá para chegar com o lugar aberto (pelo menos 20 min antes de fechar) dentro da janela?"""
    if not a["iv"]:
        return True
    return any(x[1] - 0.34 >= ini + 0.1 and x[0] <= fim - 0.15 for x in a["iv"])


def monta_bloco(cand, M, ini, fim, desvio):
    """A primeiro (ordem otimizada), depois B no caminho; o que não couber vira reserva."""
    rota = otimiza([a for a in cand if a["classe"] == "A"], M, ini, fim)
    sobra = []
    # se os A passam do fim da janela, o de menor nota sai para a reserva
    while len(rota) > 1 and simula(rota, M, ini, fim)[3] > fim * 60 + 5:
        pior = min(rota, key=lambda a: a["score"])
        rota.remove(pior); sobra.append(pior)
        rota = otimiza(rota, M, ini, fim)
    for b in sorted([a for a in cand if a["classe"] == "B"], key=lambda a: -a["score"]):
        base = simula(rota, M, ini, fim)
        melhor = None
        for pos in range(len(rota) + 1):
            r2 = rota[:pos] + [b] + rota[pos:]
            s_ = simula(r2, M, ini, fim)
            extra = s_[1] - base[1]
            atraso_novo = s_[0] - base[0] - extra / VEL
            if (extra <= desvio or not rota) and s_[3] <= fim * 60 and atraso_novo < T_VISITA["B"] * 1.5 + 1:
                if melhor is None or s_[0] < melhor[0]:
                    melhor = (s_[0], pos)
        if melhor:
            rota.insert(melhor[1], b)
        else:
            sobra.append(b)
    if len(rota) > 2:
        rota = otimiza(rota, M, ini, fim, iters=80000)
    return rota, sobra


out = {}
for area, v in sel.items():
    blocos = BLOCOS[area]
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
    por_bloco = {b[0]: [] for b in blocos}
    fora = []
    nomes_bl = [b[0] for b in blocos]
    for a in todos:
        a["iv"] = intervalos(a["sab_txt"])
        a["horario_presumido"] = False
        if not a["iv"] and a["bloco"] == "noite":
            a["iv"] = [(18.0, 23.5)]; a["horario_presumido"] = True
        elif not a["iv"]:
            a["iv"] = [(8.0, 17.5)]; a["horario_presumido"] = True
        so_almoco = (not a["horario_presumido"] and ALMOCO.search(a["categoria"]) and a["iv"][0][0] >= 10.5
                     and a["iv"][-1][1] <= 15.84)
        if so_almoco and "almoco" in nomes_bl:
            por_bloco["almoco"].append(a); continue
        if ALMOCO.search(a["categoria"]) and not so_almoco:
            a["iv"] = sem_pico_almoco(a["iv"])
        ok = [b for b in blocos if b[0] != "almoco" and visitavel(a, b[1], b[2])]
        if so_almoco:
            ok = []   # restaurante de almoço sem bloco de almoço na área: fica para outro dia
        if not ok:
            if all(x[1] - 0.34 < blocos[0][1] + 0.25 for x in a["iv"]):
                a["motivo_fora"] = "fecha antes de vocês chegarem ao bairro"
            elif so_almoco:
                a["motivo_fora"] = "só abre no almoço"
            else:
                a["motivo_fora"] = "abre depois do horário da rota" if a["iv"][0][0] > blocos[-1][2] - 0.2 or a["bloco"] == "noite" else "não abre no horário da rota"
            fora.append(a); continue
        por_bloco[ok[-1][0]].append(a)
    rota_total, reserva, res_bl, seq, dist_total = [], [], [], 0, 0.0
    info_bl = []
    for nome, ini, fim, desvio in blocos:
        _primeira = PRIMEIRA_LONGA.get(nome, 0)
        rota, sobra = monta_bloco(por_bloco[nome], M, ini, fim, desvio)
        if not rota:
            reserva.extend(sobra); continue
        custo, dist, etas, tfim = simula(rota, M, ini, fim)
        prev = None
        for a, t in zip(rota, etas):
            a["bloco_rota"] = nome
            a["eta_min"] = round(t)
            a["dist_ant_m"] = int(round(M[prev["k"]][a["k"]] * 1000, -1)) if prev else 0
            a["trecho"] = G.caminho(PREV[prev["k"]], prev["no"], a["no"]) if prev else None
            if a["trecho"]:
                a["trecho"] = [[prev["lat"], prev["lng"]]] + [list(p) for p in a["trecho"]] + [[a["lat"], a["lng"]]]
            prev = a
        for b in sobra:
            j = min(rota, key=lambda r: M[r["k"]][b["k"]])
            b["perto_de_k"] = j["k"]
            b["perto_m"] = int(round(M[j["k"]][b["k"]] * 1000, -1))
            b["bloco_rota"] = nome
        reserva.extend(sobra)
        rota_total.extend(rota)
        dist_total += dist
        info_bl.append({"nome": nome, "janela": [ini, fim], "n": len(rota), "nA": sum(1 for a in rota if a["classe"] == "A"),
                        "dist_km": round(dist, 2), "ini_min": round(etas[0]), "fim_min": round(tfim)})
    for a in todos:
        a.pop("no", None)
    out[area] = {**{k: v[k] for k in ("titulo", "centro", "total_candidatos", "n_independentes", "aval_ind", "pontos_ind")},
                 "janela": [blocos[0][1], blocos[-1][2]], "blocos": info_bl, "rota": rota_total, "reserva": reserva, "fora": fora,
                 "dist_km": round(dist_total, 2), "fim_min": info_bl[-1]["fim_min"],
                 "min_av": v.get("min_av"), "n_20mais": v.get("n_20mais")}
# numeração única no dia inteiro, na ordem dos blocos
seq = 0
for ar, nome, *_ in BLOCOS_DIA:
    for a in out[ar]["rota"]:
        if a["bloco_rota"] == nome:
            seq += 1
            a["seq"] = seq
for ar, v in list(out.items()):
    por_k = {a["k"]: a for a in v["rota"]}
    for b in v["reserva"]:
        b["perto_de"] = por_k[b.pop("perto_de_k")]["seq"]
    v["reserva"].sort(key=lambda b: (b["perto_de"], b["perto_m"]))
    v["rota"].sort(key=lambda a: a["seq"])
    for b in v["blocos"]:
        sq = [a["seq"] for a in v["rota"] if a["bloco_rota"] == b["nome"]]
        b["seq_ini"], b["seq_fim"] = min(sq), max(sq)
for area in out:
    rota_total, reserva, fora, info_bl, dist_total = (out[area][k] for k in ("rota", "reserva", "fora", "blocos", "dist_km"))
    na = sum(1 for a in rota_total if a["classe"] == "A")
    print(area, len(rota_total), "paradas (", na, "A )", round(dist_total, 2), "km a pé | reserva", len(reserva), "| fora", len(fora))
    for b in info_bl:
        print(f'  bloco {b["nome"]}: {b["n"]} paradas ({b["nA"]} A), {b["dist_km"]} km, {b["ini_min"]//60}h{b["ini_min"]%60:02d}–{b["fim_min"]//60}h{b["fim_min"]%60:02d}')
    for a in rota_total:
        t = a["eta_min"]
        print(f'   {a["seq"]:2} {a["bloco_rota"][:5]} {a["classe"]} {t//60}h{t%60:02d} +{a["dist_ant_m"]:4}m {a["nome"][:34]:34} {a["sab_txt"]}{" (presumido)" if a["horario_presumido"] else ""}')
    for a in fora:
        print("   fora:", a["nome"][:34], "|", a["sab_txt"], "|", a["motivo_fora"])
out["blocos_dia"] = [{"area": ar, "nome": n, "janela": [i, f]} for ar, n, i, f, _ in BLOCOS_DIA]
json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False)
