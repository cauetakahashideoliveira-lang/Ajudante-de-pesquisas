# Executado dentro de build.py (modo final): compõe todas as páginas.
import datetime as _dt
import math as _m
import ruas as _R

MM = 96 / 25.4   # px por mm
TL = {}          # marcadores de seção -> página (para o sumário)
BRT = _dt.timezone(_dt.timedelta(hours=-3))
HOJE = _dt.datetime.now(BRT)


def marca(nome):
    TL[nome] = len(PAGES) + 1


def ac_style(area):
    a = AREA[area]
    return f'--ac:{a["ac"]};--acl:{a["acl"]};--acd:{a["acd"]}'


def hhmm(m):
    m = int(round(m / 5) * 5)
    return f"{m // 60}h{m % 60:02d}"


def eta_min(it):
    if it.get("eta_min") is not None:
        return it["eta_min"]
    h, m = it["eta"].split("h")
    return int(h) * 60 + int(m)


def fim_visita(it):
    return eta_min(it) + (7 if it["classe"] == "A" else 4)


def nf(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def num(n):
    return f"{n:,}".replace(",", ".")


def end_curto(it):
    e = it["endereco"].split(" - ")[0].strip()
    return e if len(e) <= 46 else e[:44].rsplit(" ", 1)[0] + "…"


def dist_txt(m):
    return f"{m} m" if m < 1000 else f"{nf(m / 1000)} km"


# =============== BLOCOS DO DIA ===============
NOME_BL = {("atheneu", "manha"): "Manhã", ("pedro", "manha"): "Fim da manhã", ("atheneu", "almoco"): "Almoço",
           ("atheneu", "tarde"): "Tarde e noite"}
INFO = {(a, b["nome"]): b for a in AREA for b in D[a]["blocos"]}
BL_ORD = [(b["area"], b["nome"]) for b in D["blocos_dia"] if (b["area"], b["nome"]) in INFO]


def rota_bl(k):
    return [i for i in ROTA[k[0]] if i.get("bloco_rota") == k[1]]


def res_bl(k):
    return [i for i in RES[k[0]] if i.get("bloco_rota") == k[1]]


def ini_bl(k):
    return INFO[k]["ini_min"]


def fim_bl(k):
    """fim da última visita do bloco"""
    return INFO[k]["fim_min"]


_GR = _R.Grafo(f"{BASE}/osm/osm.json")


def km_ruas(a, b):
    na, da = _GR.mais_proximo(a["lat"], a["lng"])
    nb, db = _GR.mais_proximo(b["lat"], b["lng"])
    dist, _ = _GR.dijkstra(na, [nb], limite=30)
    return (dist.get(nb) or _R.hav((a["lat"], a["lng"]), (b["lat"], b["lng"])) * 1.4) + da + db


TRANSF = {}
for _k1, _k2 in zip(BL_ORD, BL_ORD[1:]):
    TRANSF[(_k1, _k2)] = km_ruas(rota_bl(_k1)[-1], rota_bl(_k2)[0])


def min_carro(km):
    return int(5 * round((km / 24 * 60 + 4) / 5))   # ~24 km/h na cidade + estacionar


ROTA_DIA = sorted([i for a in AREA for i in ROTA[a]], key=lambda i: i["seq"])
N_A = sum(1 for i in ROTA_DIA if i["classe"] == "A")
N_ROTA = len(ROTA_DIA)
N_B = N_ROTA - N_A
KM = D["pedro"]["dist_km"] + D["atheneu"]["dist_km"]
TARDE = rota_bl(("atheneu", "tarde"))
NOITE_AT = [i for i in TARDE if eta_min(i) >= 17 * 60 + 50]
DIA_AT = [i for i in TARDE if eta_min(i) < 17 * 60 + 50]

# modelo do funil (o mesmo da página de volume): A e B têm taxas diferentes
TX = {"A": (0.6, 0.45), "B": (0.4, 0.25)}
FALA = N_A * TX["A"][0] + N_B * TX["B"][0]
DIAG = N_A * TX["A"][0] * TX["A"][1] + N_B * TX["B"][0] * TX["B"][1]
REUN = DIAG * 0.49
VENDA = REUN * 0.30
SO_A = N_A * TX["A"][0] * TX["A"][1] * 0.49 * 0.30
SEM_FILTRO = N_ROTA * 0.35 * 0.117 * 0.49 * 0.25

# previsão do tempo (etapa "clima" de coleta.sh)
CLIMA = json.load(open(f"{BASE}/data/clima.json")) if os.path.exists(f"{BASE}/data/clima.json") else None
if CLIMA:
    _h = CLIMA["hourly"]
    HORA = {int(t[11:13]): (te, pp, pr) for t, te, pp, pr in zip(_h["time"], _h["temperature_2m"], _h["precipitation_probability"], _h["precipitation"])}
    POR_SOL = CLIMA["daily"]["sunset"][0][11:16].replace(":", "h")
    TMIN, TMAX = CLIMA["daily"]["temperature_2m_min"][0], CLIMA["daily"]["temperature_2m_max"][0]
    CHUVA_H = [h for h in range(8, 21) if HORA[h][1] >= 70]
    H_TMAX = max(range(7, 22), key=lambda h: HORA[h][0])
else:
    HORA, POR_SOL, CHUVA_H = {}, "18h40", []

SEG_CURTO = {"otica": "óticas", "saude": "clínicas", "estetica": "estética", "pet": "pet shops e veterinárias", "academia": "academias",
             "beleza": "barbearias e salões", "noite": "lanchonetes", "padaria": "padarias", "restaurante": "restaurantes",
             "celular": "celular e informática", "construcao": "oficinas e autopeças", "mercado": "mercados", "varejo": "lojas",
             "outro": "outros"}


def segs_txt(its, n=4):
    c = {}
    for i in its:
        c[i["seg"]] = c.get(i["seg"], 0) + 1
    ks = sorted(c, key=lambda k: -c[k])[:n]
    t = [SEG_CURTO[k] for k in ks]
    if len(t) < 2:
        return t[0] if t else ""
    if any(" e " in x for x in t):    # rótulo composto: só vírgulas, para não virar "a e b e c"
        return ", ".join(t)
    return ", ".join(t[:-1]) + " e " + t[-1]


# =============== MAPAS ===============
def pontos_maps():
    vistos, pts = set(), []
    for f in ("maps_atheneu.jsonl", "maps_pedro.jsonl"):
        for l in open(f"{SCR}/{f}"):
            r = json.loads(l)
            if r.get("lat") and r["url"] not in vistos:
                vistos.add(r["url"]); pts.append((r["lat"], r["lng"]))
    return pts


PTS_MAPS = pontos_maps()


def densidade(area, raio=0.6, min_av=20):
    c = D[area]["centro"]
    vistos, n = set(), 0
    for l in open(f"{SCR}/maps_{area}.jsonl"):
        r = json.loads(l)
        if not r.get("lat") or r["url"] in vistos:
            continue
        vistos.add(r["url"])
        if (r.get("avaliacoes") or 0) >= min_av and _R.hav(c, (r["lat"], r["lng"])) <= raio:
            n += 1
    return n


def bbox_de(latlngs, pad=0.12):
    la = [p[0] for p in latlngs]; lo = [p[1] for p in latlngs]
    s, n, w_, e = min(la), max(la), min(lo), max(lo)
    dy, dx = (n - s) * pad, (e - w_) * pad
    return (s - dy, w_ - dx, n + dy, e + dx)


def mapa_rota(rota, res, hexa, uid, w=680, h=520):
    pts = [(i["lat"], i["lng"]) for i in rota + [r for r in res if (r.get("perto_m") or 0) <= 700]]
    P = MP.Proj(bbox_de(pts, 0.07), w, h)
    res = [r for r in res if 8 <= P(r["lat"], r["lng"])[0] <= w - 8 and 8 <= P(r["lat"], r["lng"])[1] <= h - 8]
    estilo = {"parque": "#e4eadb", "agua": "#c8dce8", "agua_w": 1.8,
              3: ("#e3dfd5", 1.1), 2: ("#d6d0c3", 2.0), 1: ("#cbc4b4", 3.0), 0: ("#bfb7a5", 3.6)}
    s = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="width:180mm;height:{h / MM:.1f}mm">',
         f'<rect width="{w}" height="{h}" fill="#f6f4ee"/>', MP.ruas_svg(WAYS, P, w, h, estilo)]
    for cor, larg, op in (("#fff", 5.4, .9), (hexa, 2.4, .85)):
        for it in rota:
            if it.get("trecho"):
                d = "M" + "L".join(f"{P(a, b)[0]:.1f},{P(a, b)[1]:.1f}" for a, b in it["trecho"])
                s.append(f'<path d="{d}" fill="none" stroke="{cor}" stroke-width="{larg}" stroke-linecap="round" stroke-linejoin="round" opacity="{op}"/>')
    rp = [P(i["lat"], i["lng"]) for i in res]
    xy = [P(i["lat"], i["lng"]) for i in rota]
    raio = [10.5 if i["classe"] == "A" else 8.6 for i in rota]
    pos = MP.espalha(xy + rp, raio + [4.0] * len(rp))
    evitar = [((x, y), r + 7) for (x, y), r in zip(pos, raio + [4.0] * len(rp))]
    rot, _ = MP.rotulos_ruas(WAYS, P, w, h, evitar, "#8a8477", tam=8.4, maxn=11, uid=uid)
    s.append(rot)
    for (x, y) in pos[len(rota):]:
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.4" fill="#fff" stroke="#9e998e" stroke-width="1.3"/>')
    for it, (x, y), (x0, y0), r in zip(rota, pos, xy, raio):
        if _m.dist((x, y), (x0, y0)) > 3:
            s.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="#5f5c57" stroke-width=".8"/><circle cx="{x0:.1f}" cy="{y0:.1f}" r="1.8" fill="#5f5c57"/>')
        fs = 10 if it["seq"] < 10 else 9
        if it["classe"] == "A":
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{hexa}" stroke="#fff" stroke-width="2"/>'
                     f'<text x="{x:.1f}" y="{y + .4:.1f}" font-size="{fs}" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central" style="font-family:\'Instrument Sans\'">{it["seq"]}</text>')
        else:
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" stroke="{hexa}" stroke-width="2.2"/>'
                     f'<text x="{x:.1f}" y="{y + .4:.1f}" font-size="{fs - 1}" font-weight="700" fill="#1a1a1a" text-anchor="middle" dominant-baseline="central" style="font-family:\'Instrument Sans\'">{it["seq"]}</text>')
    for it, txt in ((rota[0], "início " + rota[0]["eta"]), (rota[-1], "fim ≈ " + hhmm(fim_visita(rota[-1])))):
        x, y = pos[rota.index(it)]
        anc, dx = ("end", -14) if x > w - 120 else ("start", 14)
        s.append(f'<text x="{x + dx:.1f}" y="{y - 10:.1f}" text-anchor="{anc}" font-size="8.6" font-weight="600" fill="#1a1a1a" style="font-family:\'JetBrains Mono\';letter-spacing:.06em;text-transform:uppercase;paint-order:stroke;stroke:#f6f4ee;stroke-width:3px">{txt.upper()}</text>')
    mpp = P.m_por_px(); L = 200 / mpp
    s.append(f'<g transform="translate(16,{h - 22})"><rect x="-6" y="-12" width="{L + 46:.0f}" height="22" rx="4" fill="#f6f4ee" opacity=".85"/><line x1="0" x2="{L:.1f}" y1="0" y2="0" stroke="#1a1a1a" stroke-width="1.4"/>'
             f'<line x1="0" x2="0" y1="-3" y2="3" stroke="#1a1a1a" stroke-width="1.4"/><line x1="{L:.1f}" x2="{L:.1f}" y1="-3" y2="3" stroke="#1a1a1a" stroke-width="1.4"/>'
             f'<text x="{L + 6:.1f}" y="0" font-size="8.4" dominant-baseline="central" style="font-family:\'JetBrains Mono\'" fill="#1a1a1a">200 m</text></g>')
    s.append(f'<g transform="translate({w - 22},24)"><path d="M0,-12 L5,4 L0,1 L-5,4 Z" fill="#1a1a1a"/><text x="0" y="14" font-size="8" text-anchor="middle" style="font-family:\'JetBrains Mono\'" fill="#1a1a1a">N</text></g>')
    s.append("</svg>")
    return "".join(s)


def mapa_capa(w=794, h=741):
    todos = [(i["lat"], i["lng"]) for a in AREA for i in D[a]["itens"]]
    s0, w0, n0, e0 = bbox_de(todos, 0.10)
    dy = (n0 - s0) * 0.22
    P0 = MP.Proj((s0 - dy, w0, n0 + dy * 0.2, e0), w, h)
    ty = 18
    P = lambda la, lo: (P0(la, lo)[0], P0(la, lo)[1] + ty)
    P.m_por_px = P0.m_por_px
    estilo = {"parque": "#151a17", "agua": "#1b2a35", "agua_w": 1.4,
              3: ("#22252b", .7), 2: ("#2b2e35", 1.1), 1: ("#383b43", 1.6), 0: ("#41444c", 2.1)}
    s = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="width:210mm;height:196mm"><rect width="{w}" height="{h}" fill="#121316"/>',
         MP.ruas_svg(WAYS, P, w, h, estilo)]
    dots = []
    for la, lo in PTS_MAPS:
        x, y = P(la, lo)
        if 0 <= x <= w and 0 <= y <= h:
            dots.append(f"M{x:.1f},{y:.1f}h.01")
    s.append(f'<path d="{"".join(dots)}" stroke="#6b6e76" stroke-width="2.1" stroke-linecap="round" opacity=".75"/>')
    for a in AREA:
        hexa = AREA[a]["hexa"]
        for it in ROTA[a]:
            if it.get("trecho"):
                d = "M" + "L".join(f"{P(x, y)[0]:.1f},{P(x, y)[1]:.1f}" for x, y in it["trecho"])
                s.append(f'<path d="{d}" fill="none" stroke="{hexa}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>')
        for it in RES[a]:
            x, y = P(it["lat"], it["lng"])
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2" fill="none" stroke="{hexa}" stroke-width="1" opacity=".8"/>')
        for it in ROTA[a]:
            x, y = P(it["lat"], it["lng"])
            r = 4.2 if it["classe"] == "A" else 3
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{hexa}" stroke="#121316" stroke-width="1.4"/>')
    # ida e volta entre os bairros (curva) e rótulo no meio
    pedro = rota_bl(("pedro", "manha"))
    pa = P(pedro[0]["lat"], pedro[0]["lng"]); pb = P(ROTA["atheneu"][0]["lat"], ROTA["atheneu"][0]["lng"])
    cx_, cy_ = (pa[0] + pb[0]) / 2 + 40, (pa[1] + pb[1]) / 2 - 70
    mx, my = .25 * pa[0] + .5 * cx_ + .25 * pb[0], .25 * pa[1] + .5 * cy_ + .25 * pb[1]
    km_ida = TRANSF.get((("atheneu", "manha"), ("pedro", "manha")), 7.0)
    s.append(f'<path d="M{pa[0]:.1f},{pa[1]:.1f} Q{cx_:.1f},{cy_:.1f} {pb[0]:.1f},{pb[1]:.1f}" fill="none" stroke="#9a968c" stroke-width="1" stroke-dasharray="2 4" stroke-linecap="round"/>')
    s.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="2.4" fill="#9a968c"/>')
    s.append(f'<text x="{mx + 10:.1f}" y="{my + 3:.1f}" font-size="9" fill="#b3afa6" style="font-family:\'JetBrains Mono\';letter-spacing:.08em">IDA ÀS {hhmm(fim_bl(("atheneu", "manha"))).upper()} E VOLTA ÀS {hhmm(fim_bl(("pedro", "manha"))).upper()} · ≈ {nf(km_ida)} KM</text>')
    s.append(f'<defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#121316" stop-opacity="0"/><stop offset="1" stop-color="#121316" stop-opacity="1"/></linearGradient></defs>'
             f'<rect x="0" y="{h - 150}" width="{w}" height="150" fill="url(#fade)"/>')

    def rot(area, ancora, turno, janela):
        xy = [P(i["lat"], i["lng"]) for i in ROTA[area] + RES[area]]
        x = min(p[0] for p in xy) if ancora == "start" else max(p[0] for p in xy)
        y = max(p[1] for p in xy) + 40
        hexa = AREA[area]["hexa"]; a = AREA[area]
        return (f'<text x="{x:.1f}" y="{y - 20:.1f}" font-size="9.5" fill="{hexa}" text-anchor="{ancora}" style="font-family:\'JetBrains Mono\';letter-spacing:.12em;font-weight:600">{turno.upper()} · {janela}</text>'
                f'<text x="{x:.1f}" y="{y + 2:.1f}" font-size="22" fill="#f1efe9" text-anchor="{ancora}" style="font-family:\'Instrument Serif\'">{a["curto"]}</text>')
    kp = ("pedro", "manha")
    s.append(rot("pedro", "start", "Fim da manhã", f'{hhmm(ini_bl(kp))}–{hhmm(fim_bl(kp))}'))
    s.append(rot("atheneu", "end", "Manhã, tarde e noite", f'{ROTA["atheneu"][0]["eta"]}–{hhmm(fim_bl(("atheneu", "tarde")))}'))
    s.append("</svg>")
    return "".join(s)


# =============== CAPA ===============
pagina(f'''<div class="map">{mapa_capa()}</div>
<div class="cred">Preparado em {HOJE.day}/{HOJE.month}/{HOJE.year}<br>Google Maps · Receita Federal · OpenStreetMap · Sebrae · Open-Meteo</div>
<div class="title"><div class="eyebrow">Guia de campo · prospecção de comércio local</div>
<h1 style="margin-top:3mm">Sábado de<br><em>prospecção</em></h1>
<div class="sub">Goiânia, sábado, 5 de dezembro de 2026. O Parque Atheneu abre e fecha o dia; o Pedro Ludovico entra no fim da manhã.</div></div>
<div class="stats">
<div><div class="v">{N_ROTA}</div><div class="l">paradas em quatro blocos a pé, com horário previsto</div></div>
<div><div class="v">{N_A}</div><div class="l">alvos A: clientela, lacuna no Google e segmento que paga</div></div>
<div><div class="v">{nf(KM)} km</div><div class="l">de caminhada pelas ruas, somando os blocos</div></div>
<div><div class="v">{G.esc(num(len(PTS_MAPS)))}</div><div class="l">comércios mapeados; 100 viraram ficha neste guia</div></div>
</div>''', cls="cover")

# =============== 01 O PLANO ===============
marca("O plano")
t0, t1 = 7 * 60 + 30, 22 * 60 + 15


def bx(a, b):
    return f"left:{100 * (a - t0) / (t1 - t0):.2f}%;width:{100 * (b - a) / (t1 - t0):.2f}%"


kA, kP, kL, kT = ("atheneu", "manha"), ("pedro", "manha"), ("atheneu", "almoco"), ("atheneu", "tarde")
fA, fP, fL = fim_bl(kA), fim_bl(kP), fim_bl(kL)
iniN, fimN = eta_min(NOITE_AT[0]) if NOITE_AT else 18 * 60, fim_visita(NOITE_AT[-1]) if NOITE_AT else 19 * 60 + 40
fimT = fim_visita(DIA_AT[-1]) if DIA_AT else 17 * 60
ticks = "".join(f'<div class="tick" style="left:{100 * (h * 60 - t0) / (t1 - t0):.2f}%">{h}h</div>' for h in range(8, 23, 2))
cinza = "background:var(--panel2);color:var(--ink2)"
tl = f'''<div class="tl">
<div class="lbl" style="left:0">Parque Atheneu</div><div class="lbl" style="{bx(ini_bl(kP), ini_bl(kP) + 30)}">Pedro Ludovico</div>
<div class="lbl" style="{bx(ini_bl(kL), ini_bl(kL) + 30)}">Parque Atheneu</div>
<div class="blk" style="{bx(ini_bl(kA), fA)};background:var(--blue);color:#fff;padding:1.8mm 1.4mm"><b>Manhã</b>{INFO[kA]['n']} paradas</div>
<div class="blk" style="{bx(fA + 2, ini_bl(kP) - 2)};{cinza};padding:0"></div>
<div class="blk" style="{bx(ini_bl(kP), fP)};background:var(--orange);color:#fff"><b>Pedro Ludovico</b>{INFO[kP]['n']} paradas · {nf(INFO[kP]['dist_km'])} km</div>
<div class="blk" style="{bx(fP + 2, ini_bl(kL) - 2)};{cinza};padding:0"></div>
<div class="blk" style="{bx(ini_bl(kL), fL)};background:var(--blue-l);color:var(--blue-d);padding:1.8mm .8mm"><b style="font-size:6.6pt">Almoço</b>{INFO[kL]["n"]} alvos</div>
<div class="blk" style="{bx(fL + 3, 15 * 60 + 27)};{cinza};padding:1.8mm 1.4mm"><b>Pausa</b>ajuste</div>
<div class="blk" style="{bx(15 * 60 + 30, fimT)};background:var(--blue);color:#fff"><b>Tarde</b>{len(DIA_AT)} paradas</div>
<div class="blk" style="{bx(iniN, fimN)};background:var(--blue-d);color:#fff"><b>Noite</b>{len(NOITE_AT)} na abertura</div>
<div class="blk" style="{bx(20 * 60, 22 * 60)};background:var(--ink);color:#fff"><b>Diagnósticos</b>enviar até 22h</div>
<div class="axis"></div>{ticks}</div>'''
metas = [(str(N_ROTA), "abordagens: as paradas da rota, A e B"), (str(round(FALA)), "conversas com o dono ou com quem decide"),
         (str(round(DIAG)), "WhatsApps do dono, com permissão"), (str(round(DIAG)), "diagnósticos enviados no mesmo dia, até as 22h"),
         (str(round(REUN)), "conversas marcadas para terça a quinta")]
st_p, st_a = ST["pedro"]["independentes_20mais"], ST["atheneu"]["independentes_20mais"]
DENS = {"pedro": densidade("pedro"), "atheneu": densidade("atheneu")}
VEZES = DENS["pedro"] / max(1, DENS["atheneu"])


def pct_fecha14(st):
    s = st["sabado"]
    abre = s.get("aberto à tarde", 0) + s.get("fecha até 14h", 0) + s.get("abre só a partir das 16h", 0)
    return round(100 * s.get("fecha até 14h", 0) / max(1, abre))


ITENS_AT = D["atheneu"]["itens"]
MANHA_SO = [i for i in ITENS_AT if i.get("bloco_rota") == "manha"]
FECHA_MANHA = max((max(x[1] for x in i["horario_iv"]) for i in MANHA_SO if i.get("horario_iv")), default=14)
pagina(f'''<div class="eyebrow ac">01 · O plano</div>
<h2 class="big" style="margin:3mm 0 4mm">O Parque Atheneu abre e fecha o dia;<br><em>o Pedro Ludovico entra no fim da manhã.</em></h2>
<p class="lead">No Parque Atheneu, <b>{len(MANHA_SO)} dos 50 melhores alvos fecham até as {round(FECHA_MANHA)}h no sábado</b>: o dia começa lá, às 8h. O Pedro Ludovico tem <b>{nf(VEZES)} vezes mais comércio com clientela</b> num raio de 600 m, e {pct_fecha14(st_p)}% dos que abrem no sábado fecham até as 14h: entra das {hhmm(ini_bl(kP))} às 13h. Tarde e noite voltam ao Parque Atheneu, perto de casa. A meta: sair com <b>diagnósticos para mandar no mesmo dia</b> e conversas marcadas.</p>
<div style="margin-top:5mm" class="eyebrow">Sábado, 5/12 · hora a hora na página {{P_ROTEIRO_DIA}}</div>
{tl}
<div class="panel" style="margin-top:3mm;padding:4.5mm 5mm">
<div class="eyebrow" style="margin-bottom:3mm">Metas do sábado</div>
<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:4mm">{''.join(f'<div class="stat"><div class="v">{v}</div><div class="l">{G.esc(l)}</div></div>' for v, l in metas)}</div></div>
<div class="grid2" style="margin-top:4.5mm">
<div><div class="eyebrow" style="margin-bottom:2.5mm">Sexta à noite</div><ol class="num">
<li>Escolher <b>uma</b> oferta para falar: “Google e WhatsApp em ordem” (página {{P_OFERTA}}).</li>
<li>Deixar no celular um antes e depois de perfil do Google, o QR code do WhatsApp de vocês e a planilha (página {{P_DEPOIS}}).</li>
<li>Abrir este guia no celular: os nomes e os QR codes levam direto ao Google Maps de cada lugar.</li>
<li>Treinar a abertura de 30 segundos em voz alta, um para o outro (página {{P_ROTEIRO}}).</li></ol></div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">Regras do dia</div><ul class="dots">
<li><b>Falar com quem decide.</b> Se o dono não estiver, peça o nome e o melhor horário, e siga.</li>
<li><b>Vender o próximo passo, não o serviço:</b> o diagnóstico grátis enviado hoje à noite.</li>
<li><b>Salão e barbearia no sábado:</b> só o WhatsApp do dono e um horário na terça ou quarta.</li>
<li><b>Restaurante:</b> nunca entre 11h e 14h, a não ser no almoço. <b>Hamburgueria e espetinho:</b> na abertura.</li>
<li><b>Em dupla:</b> as cinco primeiras abordagens juntos; depois cada um num lado da rua.</li></ul></div></div>
<div class="hr" style="margin:3mm 0"></div>
<div class="eyebrow" style="margin-bottom:1.6mm">Neste guia</div>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0 6mm;font-size:8pt">{{SUMARIO}}</div>''', sec="O plano")

# =============== 02 ROTEIRO HORA A HORA ===============
marca("Roteiro do sábado, hora a hora")
P_ROTEIRO_DIA = len(PAGES) + 1
lA, lP, lL, lT = rota_bl(kA), rota_bl(kP), rota_bl(kL), rota_bl(kT)
km1 = TRANSF.get((kA, kP), 0); km2 = TRANSF.get((kP, kL), 0); km3 = TRANSF.get((kL, kT), 0)
fecha12 = [i for i in lP if i.get("horario_iv") and max(x[1] for x in i["horario_iv"]) <= 12.6]


def nomes(its, n=3):
    t = [i["nome"] for i in its[:n]]
    return ", ".join(t[:-1]) + " e " + t[-1] if len(t) > 1 else (t[0] if t else "")


def faixa(k):
    i = INFO[k]
    return f'{i["seq_ini"]:02d}–{i["seq_fim"]:02d}'


def chuva_txt():
    if not CHUVA_H:
        return "sem chuva forte prevista"
    return f"chuva provável das {CHUVA_H[0]}h às {CHUVA_H[-1] + 1}h"


def clima_h(h):
    if h not in HORA:
        return ""
    te, pp, _ = HORA[h]
    return f"{round(te)} °C, {pp}% de chance de chuva"


L1, L2 = (lL + [None, None])[:2]


def _h(t):
    m = re.match(r"(\d+)h(\d+)?", t or "")
    return int(m.group(1)) + int(m.group(2) or 0) / 60 if m else None


_fm = sorted({x["sab"].split("–")[-1] for x in lA if "–" in x["sab"]}, key=_h)
FECHAM_MANHA = (f"Todos fecham às {_fm[0]}" if len(_fm) == 1 else f"Todos fecham entre {_fm[0]} e {_fm[-1]}") if _fm and all(_h(f) <= 14 for f in _fm) else "Quase todos fecham cedo"
ag = [("7h40", "Saída", "", f"Primeira parada: {lA[0]['nome']}, que abre às {lA[0]['sab'].split('–')[0]}. Confiram a previsão e o kit desta página.", ""),
      (f"{hhmm(ini_bl(kA))}–{hhmm(fA)}", "Parque Atheneu", "var(--blue)",
       f"{INFO[kA]['n']} paradas, {INFO[kA]['nA']} A: {segs_txt(lA)}. {FECHAM_MANHA} no sábado; às 8h o dono está na loja e ainda sem fila.",
       f"{faixa(kA)} · {nf(INFO[kA]['dist_km'])} km"),
      (f"{hhmm(fA)}–{hhmm(ini_bl(kP))}", "Deslocamento", "",
       f"<span class='mv'>{nf(km1)} km pelas ruas até a {lP[0]['nome']}, primeira parada do Pedro Ludovico: ≈ {min_carro(km1)} min de carro ou aplicativo. No caminho, ajustem o discurso.</span>", ""),
      (f"{hhmm(ini_bl(kP))}–{hhmm(fP)}", "Pedro Ludovico", "var(--orange)",
       f"{INFO[kP]['n']} paradas, {INFO[kP]['nA']} A: {segs_txt(lP)}. Quem fecha ao meio-dia vem primeiro ({nomes(fecha12)}); restaurante só antes das 11h.",
       f"{faixa(kP)} · {nf(INFO[kP]['dist_km'])} km"),
      (f"{hhmm(fP)}–{hhmm(ini_bl(kL))}", "Deslocamento", "", f"<span class='mv'>{nf(km2)} km de volta ao Parque Atheneu (≈ {min_carro(km2)} min).</span>", ""),
      (f"{hhmm(ini_bl(kL))}–{hhmm(fL)}", "Almoço no alvo", "var(--blue-l)",
       (f"Almocem no {L1['nome']} (parada {L1['seq']:02d}, fecha às {L1['sab'].split('–')[-1]}) e, no fim do serviço, peçam para falar com o dono. "
        f"Às {hhmm(eta_min(L2) - L2['dist_ant_m'] / 75)} sigam a pé para o {L2['nome']} (parada {L2['seq']:02d}, fecha às {L2['sab'].split('–')[-1]}), a {dist_txt(L2['dist_ant_m'])} dali: chegada por volta das {L2['eta']}.") if L2 else "",
       f"{faixa(kL)} · {nf(INFO[kL]['dist_km'])} km"),
      (f"{hhmm(fL)}–15h30", "Pausa", "", f"Revisem as anotações, separem quem deu o WhatsApp e reponham água e bateria. Às 14h: {clima_h(14)}.", ""),
      (f"15h30–{hhmm(fimT)}", "Parque Atheneu · tarde", "var(--blue)",
       f"{len(DIA_AT)} paradas: {segs_txt(DIA_AT)}. Salão e barbearia estão cheios: peçam só o WhatsApp do dono e um horário na terça.",
       f"{DIA_AT[0]['seq']:02d}–{DIA_AT[-1]['seq']:02d}" if DIA_AT else ""),
      (f"{hhmm(fimT)}–{hhmm(iniN)}", "Intervalo", "", "Lanche rápido. Comecem os diagnósticos da manhã no celular.", ""),
      (f"{hhmm(iniN)}–{hhmm(fimN)}", "Parque Atheneu · noite", "var(--blue-d)",
       f"{len(NOITE_AT)} paradas na abertura de {segs_txt(NOITE_AT, 2)}, antes do movimento. Escurece às {POR_SOL}.",
       f"{NOITE_AT[0]['seq']:02d}–{NOITE_AT[-1]['seq']:02d}" if NOITE_AT else ""),
      ("20h–22h", "Diagnósticos", "var(--ink)", f"Mandem o diagnóstico de 1 página para todos que deram o WhatsApp (modelo na página {{P_OFERTA}}).", "")]
ag_html = ('<div class="ag"><div class="hd">Hora</div><div class="hd">Onde</div><div class="hd">O que fazer</div><div class="hd" style="text-align:right">Paradas · a pé</div>'
           + "".join(f'<div class="h">{h}</div><div class="w">{f"<i style=background:{c}></i>" if c else ""}{E(w)}</div><div>{x}</div><div class="p">{p}</div>'
                     for h, w, c, x, p in ag) + "</div>")


def grafico_clima(w=400, h=100):
    if not HORA:
        return ""
    hs = list(range(7, 22))
    bw = (w - 26) / len(hs)
    s = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block">']
    base = h - 16
    for k, hh in enumerate(hs):
        te, pp, pr = HORA[hh]
        x = 20 + k * bw
        bh = (base - 30) * pp / 100
        cor = "#257de0" if pp >= 70 else ("#9cc3ef" if pp >= 30 else "#d6e6f8")
        s.append(f'<rect x="{x + 2:.1f}" y="{base - bh:.1f}" width="{bw - 4:.1f}" height="{bh:.1f}" rx="2" fill="{cor}"/>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="{base - bh - 4:.1f}" font-size="8" text-anchor="middle" fill="#5f5c57" style="font-family:\'JetBrains Mono\'">{pp}%</text>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="10" font-size="8.4" text-anchor="middle" fill="#1a1a1a" font-weight="600" style="font-family:\'Instrument Sans\'">{round(te)}°</text>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="{h - 3}" font-size="7.6" text-anchor="middle" fill="#8f8b84" style="font-family:\'JetBrains Mono\'">{hh}h</text>')
    s.append(f'<line x1="18" x2="{w}" y1="{base}" y2="{base}" stroke="#c2c2c2" stroke-width=".8"/>')
    s.append("</svg>")
    return "".join(s)


# trecho mais curto da tarde, para esperar a chuva passar
seq_curto, atual = [], []
for i in DIA_AT:
    if atual and (i.get("dist_ant_m") or 0) <= 160:
        atual.append(i)
    else:
        atual = [i]
    if len(atual) > len(seq_curto):
        seq_curto = list(atual)
abrigo = next((i for i in seq_curto if i["seg"] in ("padaria", "mercado")), seq_curto[0] if seq_curto else None)
maior_noite = max(NOITE_AT[1:], key=lambda i: i.get("dist_ant_m") or 0) if len(NOITE_AT) > 1 else None
A_tarde = [i for i in DIA_AT if i["classe"] == "A"]
chuva_li = []
if CHUVA_H:
    pico = max(CHUVA_H, key=lambda hh: HORA[hh][1])
    chuva_li.append(f"A previsão marca <b>{chuva_txt()}</b>, com pico de {HORA[pico][1]}% às {pico}h: a tarde começa na hora da pancada.")
if seq_curto and abrigo:
    chuva_li.append(f"As paradas {seq_curto[0]['seq']:02d} a {seq_curto[-1]['seq']:02d} ficam a até 160 m uma da outra: esperem a pancada na {abrigo['nome']} (parada {abrigo['seq']:02d}) e sigam por elas.")
chuva_li.append("Comércio vazio na chuva é boa hora para conversar com o dono: encurtem os trechos, não cancelem.")
if A_tarde:
    chuva_li.append(f"Se a chuva não parar, façam só os A da tarde ({', '.join(f'{i['seq']:02d}' for i in A_tarde)}) e deixem os B para a semana.")
kit = ["Celular carregado e bateria externa: o guia, os QR codes e o Maps dependem dele.",
       f"Guarda-chuva, água e protetor solar: máxima de {round(TMAX)} °C por volta das {H_TMAX}h." if CLIMA else "Guarda-chuva, água e protetor solar.",
       "O QR code do WhatsApp de vocês, um antes e depois de perfil do Google e a planilha da página {P_DEPOIS}."]
noite_li = f"Escurece às {POR_SOL}. Na rota da noite andem juntos, pelas avenidas iluminadas"
if maior_noite and (maior_noite.get("dist_ant_m") or 0) >= 800:
    noite_li += f", e usem o carro no trecho de {nf(maior_noite['dist_ant_m'] / 1000)} km até a parada {maior_noite['seq']:02d}"
noite_li += "."
pagina(f'''<div class="eyebrow ac" style="--acd:var(--blue-d)">02 · Roteiro do sábado</div>
<h2 class="mid" style="margin:2.5mm 0 4.5mm">Hora a hora: <em>onde estar e o que fazer.</em></h2>
{ag_html}
<div class="wx" style="margin-top:6mm">
<div><div class="chart-t">Previsão para sábado em Goiânia</div>
<div class="chart-s">{f"temperatura e chance de chuva por hora · Open-Meteo, consultada em {CLIMA['consultado']} · {round(TMIN)}–{round(TMAX)} °C, pôr do sol às {POR_SOL}" if CLIMA else "previsão indisponível"}</div>
{grafico_clima()}
<p class="note" style="margin-top:1.5mm">Previsão de dois dias pode mudar: confiram de novo no sábado às 7h.</p>
<div class="eyebrow" style="margin:3.5mm 0 2mm">Levem</div><ul class="dots small" style="color:var(--ink)">{"".join(f"<li>{x}</li>" for x in kit)}</ul></div>
<div class="panel" style="padding:4mm 4.6mm"><div class="eyebrow" style="margin-bottom:2.2mm">Se chover à tarde</div>
<ul class="dots small" style="color:var(--ink)">{"".join(f"<li>{x}</li>" for x in chuva_li)}</ul>
<div class="eyebrow" style="margin:3mm 0 2mm">À noite</div><p class="small" style="color:var(--ink);margin:0">{noite_li}</p></div>
</div>''', sec="Roteiro do sábado")

# =============== 03 ONDE IR ===============
marca("Por que estes dois bairros")
c_dens = G.hbar([("Campinas*", 155, "#00b894"), ("Pedro Ludovico", DENS["pedro"], "#f47230"), ("Parque Atheneu", DENS["atheneu"], "#257de0")],
                largura=330, rot_w=96, barra_h=14, gap=12, vmax=175, ticks=[0, 50, 100, 150])
c_cnpj = G.hbar([("Campinas", 3531, "#00b894"), ("Pedro Ludovico", 2337, "#f47230"), ("Parque Atheneu", 887, "#257de0")], largura=200, rot_w=98, barra_h=12, gap=10, vmax=4400, fmt=lambda v: f"{v:,}".replace(",", "."))
c_mei = G.hbar([("Campinas", 71, "#00b894"), ("Pedro Ludovico", 49, "#f47230"), ("Parque Atheneu", 31, "#257de0")], largura=104, rot_w=0, barra_h=12, gap=10, vmax=95, fmt=lambda v: f"{v}%")

BAIRROS = [("Parque Atheneu", "—", "887", "31%", "18%", "Manhã, tarde e noite deste sábado, perto de casa.", "#257de0"),
           ("Setor Pedro Ludovico", "6,5 km", "2.337", "49%", "18%", "Fim da manhã deste sábado: comércio nas avenidas.", "#f47230"),
           ("Setor Campinas", "12,7 km", "3.531", "71%", "13%", "O mais denso: próximo sábado, depois de medir.", "#00b894"),
           ("Setor Norte Ferroviário (44)", "11,6 km", "2.880", "58%", "12%", "Jan. ou fev., com oferta própria para o atacado.", "#a7a398"),
           ("Jardim Goiás", "6,2 km", "2.805", "70%", "17%", "Prédios e shopping: ruim para porta a porta.", "#a7a398"),
           ("Jardim Novo Mundo", "7,8 km", "2.273", "33%", "20%", "Muito MEI e espalhado.", "#a7a398")]
t_bairros = ('<table class="t bairros"><tr><th>Bairro</th><th class="n">Distância</th><th class="n">Negócios locais</th><th class="n">Não MEI</th><th class="n">Abertos desde dez/25</th><th>Veredito</th></tr>'
             + "".join(f'<tr><td><i class="dot" style="background:{c}"></i>{E(b)}</td><td class="n">{d}</td><td class="n">{n}</td><td class="n">{m}</td><td class="n">{ab}</td><td>{E(v)}</td></tr>'
                       for b, d, n, m, ab, v, c in BAIRROS) + "</table>")
sa, sp = st_a, st_p
ordem = [("fecha até 14h", "Fecham até as 14h", "#f47230", "#ffffff"), ("aberto à tarde", "Abertos à tarde", "#257de0", "#ffffff"),
         ("abre só a partir das 16h", "Só abrem no fim da tarde", "#ee7fac", "#ffffff"), ("fechado no sábado", "Fechados no sábado", "#a7a398", "#ffffff"),
         ("sem horário lido", "Horário não informado", "#d9d5cb", "#1a1a1a")]
c_sab = G.segmentada([("Pedro Ludovico", f"{sp['n']} comércios", [sp["sabado"].get(k, 0) for k, *_ in ordem]),
                      ("Parque Atheneu", f"{sa['n']} comércios", [sa["sabado"].get(k, 0) for k, *_ in ordem])],
                     [(n, c, tc) for _, n, c, tc in ordem], largura=680, rot_w=112)
sem_link_med = round((sp["sem_nenhum_link_pct"] + sa["sem_nenhum_link_pct"]) / 2)
pagina(f'''<div class="eyebrow ac">03 · Onde ir</div>
<h2 class="mid" style="margin:3mm 0 4mm;max-width:170mm">O Pedro Ludovico tem mais comércio com clientela. <em>O Parque Atheneu fica aberto à tarde.</em></h2>
<div class="grid2" style="grid-template-columns:1fr 1.05fr;gap:9mm">
<div><div class="chart-t">Comércios com 20 ou mais avaliações no Google</div><div class="chart-s">a até 600 m do centro de cada área · coleta própria, 3/12/2026</div>{c_dens}
<p class="small" style="margin-top:2mm">*Campinas é o mais denso, mas fica a 12,7 km de casa (contagem da primeira coleta, 3/12). Fica para um próximo sábado, depois de medir a conversão destes dois bairros.</p></div>
<div><div class="chart-t">Negócios locais ativos no bairro inteiro</div><div class="chart-s">Receita Federal, nov/2026 · total e parcela que não é MEI</div>
<div style="display:flex;gap:3mm;align-items:flex-start"><div><div class="mini-h" style="padding-left:98px">Negócios ativos</div>{c_cnpj}</div><div><div class="mini-h">Não são MEI</div>{c_mei}</div></div>
<p class="small" style="margin-top:2mm">Quem não é MEI tende a ter funcionário, mais faturamento e mais orçamento para marketing. No Parque Atheneu, 69% são MEI, muitos com endereço em casa.</p></div></div>
<div class="hr" style="margin:3.5mm 0"></div>
<div class="chart-t">Horário de sábado dos comércios independentes com 20+ avaliações</div><div class="chart-s">a até 1 km do centro · por isso o Pedro Ludovico vai até as 13h e o Parque Atheneu fica com a manhã cedo, a tarde e a noite</div>
{c_sab}{G.legenda([(n, c) for _, n, c, _ in ordem])}
<div class="grid3" style="margin-top:4mm;gap:5mm">
<div class="panel" style="padding:3mm 3.6mm"><div class="stat"><div class="v" style="font-size:16pt">{pct_fecha14(sp)}% e {pct_fecha14(sa)}%</div><div class="l" style="color:var(--ink)">dos que abrem no sábado fecham até as 14h, no Pedro Ludovico e no Parque Atheneu.</div></div></div>
<div class="panel" style="padding:3mm 3.6mm"><div class="stat"><div class="v" style="font-size:16pt">{sp['mediana_avaliacoes']} e {sa['mediana_avaliacoes']}</div><div class="l" style="color:var(--ink)">avaliações na mediana: mais clientela por comércio no Pedro Ludovico.</div></div></div>
<div class="panel" style="padding:3mm 3.6mm"><div class="stat"><div class="v" style="font-size:16pt">≈ {sem_link_med}%</div><div class="l" style="color:var(--ink)">sem site nem Instagram no Google nos dois bairros; {sp['nao_reivindicado_pct']}% e {sa['nao_reivindicado_pct']}% com perfil sem dono.</div></div></div></div>
<div class="hr" style="margin:4mm 0 3mm"></div>
<div style="display:flex;justify-content:space-between;align-items:baseline"><div class="chart-t">Seis bairros comparados</div><div class="chart-s" style="margin:0">Receita Federal, nov/2026 · distância em linha reta a partir do Parque Atheneu</div></div>
{t_bairros}
<div class="src">Fontes: coleta própria no Google Maps (visão pública, 3/12/2026: 20 buscas por área e perfil aberto de cada comércio com 8+ avaliações a até 1 km); base de CNPJ da Receita Federal (nov/2026), com MEI pelo arquivo do Simples. Redes e franquias ficaram fora.</div>''', sec="Onde ir")


# =============== 04 e 05 QUEM ENTROU E POR QUÊ ===============
LAC_COD = {"sem_dono": "s/ dono", "sem_links": "s/ links", "sem_instagram": "s/ Insta", "sem_horario": "s/ horário", "poucas_avaliacoes": "<30 aval."}


def quando(i):
    if i["grupo"] == "rota":
        return f'<b>{i["seq"]:02d}</b> · {i["eta"]}'
    if i["grupo"] == "reserva":
        return f'reserva · {i["perto_de"]:02d}'
    return "outro dia"


def sab_curto(t):
    return "—" if t == "não informado" else re.sub(r"(\d)h–", r"\1–", t)


def corta_t(t, n):
    return t if len(t) <= n else t[:n - 1].rstrip(" -–,(") + "…"


def p_ranking(area, numero):
    a = AREA[area]; v = D[area]
    its = sorted(v["itens"], key=lambda i: i["rank"])
    n_rota = sum(1 for i in its if i["grupo"] == "rota")
    n_res = sum(1 for i in its if i["grupo"] == "reserva")
    n_fora = len(its) - n_rota - n_res
    mx = max(i["score"] for i in its)
    linhas = []
    for i in its:
        pt = i["pontos"]
        barra = "".join(f'<span class="bar" style="width:{max(0, pt[k]) / mx * 12:.1f}mm;background:{c}"></span>'
                        for k, c in (("demanda", "var(--ac)"), ("lacunas", "#c9c4b8"), ("segmento", "#8f8b84")))
        lac = "".join(f'<span class="lc">{LAC_COD[l["k"]]}</span>' for l in i["lacunas"]) or '<span style="color:var(--ink3)">—</span>'
        linhas.append(f'<tr{" class=sepA" if i["rank"] == 15 else ""}><td><span class="cl {i["classe"]}">{i["rank"]}</span></td>'
                      f'<td class="nm"><a href="{E(i["link"])}">{E(corta_t(nome_exib(i), 28))}</a></td><td>{E(corta_t(i["categoria"], 16))}</td>'
                      f'<td class="n">{i["nota_txt"]}</td><td class="n">{i["aval_txt"]}</td><td>{lac}</td><td>{E(sab_curto(i["sab"]))}</td>'
                      f'<td class="qd">{quando(i)}</td><td class="n">{barra} {nf(i["score"])}</td></tr>')
    funil = [(num(v["n_independentes"]), "independentes com 8+ avaliações a até 1 km"),
             (num(v["n_20mais"]), "com 20+ avaliações: clientela comprovada"),
             (num(v["total_candidatos"]), "desses, abrem no sábado"),
             ("50", "maiores notas: 15 A e 35 B"),
             (str(n_rota), f"na rota deste sábado; {n_res} na reserva" + (f", {n_fora} para outro dia" if n_fora else ""))]
    if area == "atheneu":
        destaque = (f" Os {len(MANHA_SO)} que fecham até as {round(FECHA_MANHA)}h vão para a manhã; os restaurantes que só abrem"
                    " no almoço viram o almoço.")
    else:
        destaque = f" O bairro entra das {hhmm(ini_bl(kP))} às 13h: quem só abre no almoço ou à noite fica para outro dia."
    marca(f"{a['curto']}: quem entrou e por quê")
    pagina(f'''<div style="{ac_style(area)}"><div class="eyebrow ac">{numero} · {a['nome']}: quem entrou e por quê</div>
<h2 class="mid" style="margin:2mm 0 1.6mm;font-size:22pt">Os 50 melhores do {a['curto']}, <em>e por quê.</em></h2>
<p class="small" style="color:var(--ink);margin:0">Independentes com clientela comprovada que abrem no sábado. A nota soma três partes, e os 15 primeiros são A.{destaque}</p>
<div class="funil">{"".join(f'<div{" class=on" if k == 4 else ""}><div class="v">{x}</div><div class="l">{G.esc(l)}</div></div>' for k, (x, l) in enumerate(funil))}</div>
<div class="formula" style="margin-bottom:2.4mm"><i class="sw" style="background:var(--ac)"></i><b>Clientela</b> até 3 pelas avaliações (máximo com 400), +0,5 com nota 4,5 ou mais, −0,6 abaixo de 4, −1,5 acima de 1.500 avaliações. <i class="sw" style="background:#c9c4b8"></i><b>Lacunas</b> sem dono 1,2 · sem site nem Instagram 1,0 · Instagram fora do perfil 0,5 · sem horário 0,4. <i class="sw" style="background:#8f8b84"></i><b>Segmento</b> 2,4 clínica, estética, ótica, academia, veterinária, cursos · 1,6 beleza, comida, pet, oficina, celular, moda, construção · 0,8 demais.</div>
<table class="rk"><tr><th>#</th><th>Estabelecimento</th><th>Categoria no Google</th><th class="n">Nota</th><th class="n">Aval.</th><th>Lacunas no Google</th><th>Sábado</th><th>Parada · hora</th><th class="n">Pontos</th></tr>
{"".join(linhas)}</table></div>''', sec=f"{a['curto']} · quem entrou", cor=a["ac"], acd=a["acd"])


p_ranking("atheneu", "04")
p_ranking("pedro", "05")


# =============== 06 A 44 E 07 VOLUME ===============
marca("A 44, volume e qualidade")
_vm = max(1.35, VENDA * 1.22)
c_vend = G.hbar([(f"Só os {N_A} A", SO_A, "#c9c4b8"), ("100 sem filtro", 0.5, "#c9c4b8"), (f"{N_A} A + {N_B} B", VENDA, "#1a1a1a")],
                largura=330, rot_w=104, barra_h=14, gap=12, vmax=_vm, fmt=lambda v: nf(v), ticks=[t for t in (0, 0.5, 1.0, 1.5) if t <= _vm])
fun = [("Abordagens", N_ROTA), ("Falam com quem decide", FALA), ("Aceitam o diagnóstico", DIAG), ("Conversa marcada", REUN), ("Vendas", VENDA)]
c_fun = G.hbar([(n, v, "#1a1a1a") for n, v in fun], largura=340, rot_w=142, barra_h=13, gap=9, vmax=N_ROTA * 1.16,
               fmt=lambda v: f"{round(v)}" if abs(v - round(v)) < .05 else nf(v))
PCT_V = 100 * VENDA / N_ROTA
pagina(f'''<div class="grid2" style="grid-template-columns:.92fr 1.08fr;gap:10mm;height:100%">
<div class="darkp" style="padding:7mm 6.5mm;position:relative">
<div class="eyebrow" style="color:#9d998f">06 · E a Região da 44?</div>
<h2 class="big" style="margin:3mm 0 6mm;color:#f6f3ec">Não neste<br><em>sábado.</em></h2>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">1 milhão</div><div class="l">de compradores esperados na 44 até o fim do ano, com cerca de R$ 1 bilhão em vendas. Quem está no box está vendendo.</div></div>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">50%</div><div class="l">do atacado da região já passa pelo WhatsApp e 5% por marketplaces. A associação prepara um marketplace próprio. Oferta genérica de Instagram não impressiona.</div></div>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">8h–18h</div><div class="l">aos sábados, e desde 29/11 também aos domingos: dezembro inteiro é pico, e lojista atendendo cliente não para para conversar.</div></div>
<div class="stat" style="margin-bottom:7mm"><div class="v" style="font-size:30pt">13–15 mil</div><div class="l">lojas em cerca de 100 galerias e shoppings. A base de CNPJ mostra só 2.880 negócios no bairro: muitos boxes estão registrados em outro endereço.</div></div>
<div class="eyebrow" style="color:#9d998f;margin-bottom:2mm">Quando ir</div>
<p style="font-size:9pt;color:#e6e2d9">Janeiro ou fevereiro, de terça a quinta à tarde, com uma oferta própria: <b style="color:#fff">atendente com IA no WhatsApp do atacado</b> (catálogo, pedido mínimo, frete, status do pedido) e reativação da lista de revendedoras. Confirmem antes, na administração de cada galeria, se é permitido abordar lojistas.</p>
<div class="src" style="color:#8d897f;position:absolute;left:6.5mm;right:6.5mm;bottom:6mm">Diário de Aparecida (19/11/2026); Portal 6 (mai/2026 e ago/2026). A regra das galerias não foi verificada.</div></div>
<div>
<div class="eyebrow ac">07 · Volume ou qualidade</div>
<h2 class="big" style="margin:3mm 0 4mm">Volume<br><em>com filtro.</em></h2>
<p style="font-size:9.6pt">Comecem pelos alvos A de cada bloco e abordem os B no caminho. O híbrido mantém os alvos de maior chance e soma volume barato no trajeto; volume puro gasta tempo com quem não decide ou não pode pagar.</p>
<div class="chart-t" style="margin-top:5mm">Vendas esperadas por sábado, por estratégia</div><div class="chart-s">modelo de planejamento · fechamento suposto de 30% das conversas (25% sem filtro)</div>{c_vend}
<div class="chart-t" style="margin-top:5mm">O funil deste sábado</div><div class="chart-s">{N_A} A (60% falam com o dono, 45% aceitam o diagnóstico) + {N_B} B (40% e 25%)</div>{c_fun}
<div class="panel" style="margin-top:5mm;padding:4mm 4.5mm"><div class="stat"><div class="v" style="font-size:22pt">7×</div><div class="l" style="color:var(--ink)">mais chance de qualificar o interessado para quem respondeu em até 1 hora, num estudo com 2.241 empresas. A alavanca que mais pesa: <b>mandar o diagnóstico no mesmo dia</b>.</div></div></div>
<div class="eyebrow" style="margin:5mm 0 1.5mm">Referências de mercado (fracas, mas apontam o mesmo)</div>
<table class="t bench">
<tr><td class="bn">2–5%</td><td>das abordagens porta a porta viram venda, segundo blogs de empresas do setor (LeadScout).</td></tr>
<tr><td class="bn">8%</td><td>em venda B2B, citado por um agregador sem fonte primária (WorldMetrics).</td></tr>
<tr><td class="bn">2–3</td><td>clientes a cada 20 a 30 conversas, segundo um blog de agência (Ultralize).</td></tr></table>
<p class="small" style="margin-top:2mm;color:var(--ink)">O modelo deste guia ({nf(VENDA)} venda em {N_ROTA} abordagens, {nf(PCT_V)}%) fica {"no piso" if PCT_V < 2.5 else "dentro da faixa"} dessas referências: é uma meta prudente.</p>
<div class="src">Percentuais do modelo são hipóteses, não dados: troquem pelos números reais depois do primeiro sábado. Estudo: Oldroyd e outros, Harvard Business Review, 2011.</div>
</div></div>''', sec="A 44 · volume e qualidade")

# =============== 08 GOIÁS ===============
marca("O que o dono sente em Goiás")
seb = [("Faturamento caiu\n(jul/26 contra jul/25)", 56, 46), ("Maior dificuldade:\nfalta de clientes", 30, 30), ("Não fazem nenhuma\natividade de marketing", 29, 25),
       ("Fazem anúncio\npago online", 13, 14), ("Usam IA no marketing\nregularmente", 30, 27), ("Planejam usar IA\nem breve", 30, 30)]
c_seb = G.agrupado([q for q, _, _ in seb], [("Goiás", "#1a1a1a", [g for _, g, _ in seb]), ("Brasil", "#c9c4b8", [b for _, _, b in seb])], largura=430, rot_w=150, barra_h=12, gap_grp=13, vmax=70)
pagina(f'''<div class="eyebrow ac">08 · O que o dono sente</div>
<h2 class="big" style="margin:3mm 0 4mm">Venda <em>mais clientes,</em><br>não “inteligência artificial”.</h2>
<p class="lead">Em Goiás, mais da metade dos pequenos negócios vendeu menos em julho de 2026 do que um ano antes, e a dificuldade número 1 é a falta de clientes. A IA entra como meio: atendente no WhatsApp, perfil do Google em ordem e anúncio local.</p>
<div class="grid2" style="grid-template-columns:1.2fr .8fr;gap:8mm;margin-top:6mm">
<div><div class="chart-t">Pequenos negócios: Goiás e Brasil</div><div class="chart-s">% dos entrevistados · Sebrae, Pulso dos Pequenos Negócios, 13ª edição (27/07 a 06/08/2026; 299 respostas em GO)</div>{c_seb}
{G.legenda([("Goiás", "#1a1a1a"), ("Brasil", "#c9c4b8")])}</div>
<div style="display:flex;flex-direction:column;gap:4mm">
<div class="panel"><div class="stat"><div class="v">82%</div><div class="l">dos pequenos negócios do país usam o WhatsApp para vender; 57% usam o Instagram (Sebrae, Pulso 12ª ed.).</div></div></div>
<div class="panel"><div class="stat"><div class="v">96%</div><div class="l">dos consumidores leem avaliações no Google antes de escolher uma loja física (Decisão Local 2025).</div></div></div>
<div class="panel"><div class="stat"><div class="v">70%</div><div class="l">mais propensão de visita quando o perfil no Google está completo, segundo o próprio Google.</div></div></div>
<div class="panel"><div class="stat"><div class="v">13%</div><div class="l">de quem usa IA em Goiás usa para atendimento (19% no Brasil): o espaço para o atendente no WhatsApp está aberto.</div></div></div>
</div></div>
<div class="hr"></div>
<div class="grid2"><p class="small" style="color:var(--ink)"><b>Cuidado com o produto “criar perfil no Google”.</b> O App Sebrae já faz isso de graça. O que se vende é <b>cuidar do perfil e trazer resultado</b>: responder avaliações, manter fotos e horário, ligar o perfil ao WhatsApp e medir quantos clientes chegaram.</p>
<p class="small" style="color:var(--ink)"><b>Como usar estes números na conversa.</b> Uma frase, não uma palestra: “Em Goiás, mais da metade dos negócios vendeu menos este ano, e quem aparece bem no Google fica com o cliente do vizinho.”</p></div>
<div class="src" style="position:absolute;bottom:0">Sebrae, Pulso dos Pequenos Negócios 13ª ed. (UF), set/2026; Pulso 12ª ed. citado pelo blog Ravia; Decisão Local 2025 (Reclame Aqui e Harmo) via Novo Varejo; Google, Ajuda do Perfil da Empresa. A margem de erro estadual não foi divulgada.</div>''', sec="O que o dono sente")

# =============== 09 OFERTA ===============
marca("O que oferecer e quanto cobrar")
degraus = [("Isca", "Grátis", "Diagnóstico de 1 página com 3 ajustes, mandado no mesmo dia pelo WhatsApp.", "É o que se vende no sábado.", 58),
           ("Entrada", "R$ 250–450", "“Google e WhatsApp em ordem”: perfil assumido e completo, fotos, horários, links do WhatsApp e do Instagram, cardápio ou catálogo, QR code de avaliação no balcão e resposta fora do horário.", "Pagamento único.", 74),
           ("Mensal 1", "R$ 300–500/mês", "Atendente com IA no WhatsApp: responde preço, horário e agenda na hora, faz follow-up de orçamento e pede avaliação depois do atendimento.", "Mais a ferramenta: BotConversa ≈ R$ 199/mês no plano anual; Blip Go R$ 389/mês (Quasa).", 90),
           ("Mensal 2", "R$ 800–1.500/mês", "Redes sociais e anúncio local num raio de 2 a 3 km.", "Mais a verba de anúncio. Social media iniciante: R$ 800–1.500 por cliente; gestor de tráfego iniciante: R$ 500–1.500.", 106)]
esc_html = "".join(f'''<div class="step" style="height:{hgt}mm"><div class="eyebrow">{n:02d} · {E(t)}</div><div class="p">{E(p)}</div><div class="d">{E(d)}</div><div class="r">{E(r)}</div></div>'''
                   for n, (t, p, d, r, hgt) in enumerate(degraus, 1))
pagina(f'''<div class="eyebrow ac">09 · O que oferecer</div>
<h2 class="big" style="margin:3mm 0 4mm">Comece pelo que<br><em>não exige anúncio.</em></h2>
<p class="lead">Uma escada: o diagnóstico grátis abre a porta, a entrada barata prova o trabalho, e o mensal vem quando o dono vê cliente chegando. No sábado, falem de <b>uma</b> oferta só: “Google e WhatsApp em ordem”.</p>
<div class="steps" style="margin-top:7mm">{esc_html}</div>
<div class="grid2" style="margin-top:8mm">
<div class="panel"><div class="eyebrow" style="margin-bottom:2.5mm">Modelo do diagnóstico de 1 página</div><ol class="num" style="font-size:8.6pt">
<li><b>Como o cliente vê vocês hoje:</b> print do perfil no Maps e a posição na busca “[categoria] perto de mim”.</li>
<li><b>Três ajustes, em ordem de impacto:</b> por exemplo, assumir o perfil, pôr o horário de sábado, o link do WhatsApp e do Instagram, pedir avaliação com QR code no balcão.</li>
<li><b>O que muda para o cliente:</b> uma frase por ajuste, com o número que importa (avaliações, mensagens, pedidos).</li>
<li><b>Próximo passo:</b> 15 minutos na terça ou quarta, no próprio negócio.</li></ol></div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">Preço de lançamento</div>
<p style="font-size:9.2pt">Para os três primeiros clientes, um preço menor em troca de <b>depoimento</b> e de poder mostrar o <b>antes e depois</b>. É o que mais ajuda a vender para o quarto.</p>
<div class="eyebrow" style="margin:4mm 0 2.5mm">O que não prometer</div>
<ul class="dots small" style="color:var(--ink)"><li>Número de clientes ou de vendas.</li><li>Primeira posição no Google.</li><li>Resultado de anúncio antes de testar a verba.</li></ul></div></div>
<div class="src" style="position:absolute;bottom:0">Preços sugeridos a partir de referências de mercado: Quasa (BotConversa e Blip Go), Jamile Fernandes (social media), André Rocha (tráfego pago, 2026). Ajustem depois das primeiras propostas.</div>''', sec="O que oferecer")

# =============== 10 ROTEIRO DE ABORDAGEM ===============
DIC_L = [("Inteligência artificial", "Uma atendente no WhatsApp que responde na hora, até de madrugada."),
         ("Tráfego pago", "Anúncio para quem está a 3 km daqui."),
         ("SEO local, Google Meu Negócio", "Aparecer quando alguém procura “[categoria] perto de mim”."),
         ("Lead", "Quem pediu preço e ainda não voltou."),
         ("Automação", "Mensagem que sai sozinha: lembrete, confirmação, pedido de avaliação."),
         ("Funil de vendas", "De cada dez que perguntam, quantos compram."),
         ("CRM", "A lista dos clientes, com a data da última visita.")]
DIC = "".join(f'<tr><td class="de">{E(a)}</td><td>{E(b)}</td></tr>' for a, b in DIC_L)

marca("Roteiro de abordagem")
pagina(f'''<div class="eyebrow ac">10 · Como abordar</div>
<h2 class="big" style="margin:3mm 0 4.5mm">Trinta segundos, dois minutos,<br><em>um próximo passo.</em></h2>
<div style="display:grid;grid-template-columns:30mm 1fr;gap:4.4mm 6mm">
<div><div class="secnum" style="font-size:38pt">1</div><div class="eyebrow" style="margin-top:2mm">Abertura<br>30 segundos</div></div>
<div class="script">“Oi, tudo bem? Sou o <span class="fill">[nome]</span>, a gente é aqui da região e ajuda comércio do bairro a receber mais clientes pelo Google e pelo WhatsApp. Antes de entrar eu olhei o perfil de vocês: vocês têm <span class="fill">[nota 4,8 e 300 avaliações]</span>, mas <span class="fill">[o perfil está sem dono / não mostra o horário]</span>. Quem cuida disso aqui? Posso te mostrar em dois minutos no celular?”
<div class="note" style="margin-top:2mm;font-family:var(--sans)">Cada ficha traz a frase pronta com os números daquele lugar e o porquê dela funcionar.</div></div>
<div><div class="secnum" style="font-size:38pt">2</div><div class="eyebrow" style="margin-top:2mm">Mostrar<br>2 minutos</div></div>
<div style="font-size:9.6pt"><p>No celular, o perfil deles no Maps ao lado do concorrente mais próximo, e o que o cliente vê quando procura <b>“[categoria] perto de mim”</b> parado na porta. Apontem uma lacuna só: a mais visível.</p></div>
<div><div class="secnum" style="font-size:38pt">3</div><div class="eyebrow" style="margin-top:2mm">Qualificar</div></div>
<div><ul class="dots" style="font-size:9.6pt"><li>“Hoje, de onde vêm os clientes novos?”</li><li>“Quem responde o WhatsApp? E à noite, ou no domingo?”</li><li>“Já pagaram anúncio? Como foi?”</li><li>“Se viessem mais dez clientes por semana, vocês dariam conta?”</li></ul></div>
<div><div class="secnum" style="font-size:38pt">4</div><div class="eyebrow" style="margin-top:2mm">Fechar o<br>próximo passo</div></div>
<div class="script">“Faço um diagnóstico de uma página com três ajustes e te mando hoje à noite no WhatsApp, sem custo. Qual é o seu número? Se fizer sentido, conversamos 15 minutos na terça.”</div>
</div>
<div class="hr" style="margin:4.5mm 0 3.5mm"></div>
<div class="grid3">
<div><div class="eyebrow" style="margin-bottom:2mm">Em dupla</div><p class="small" style="color:var(--ink)">Nas cinco primeiras abordagens, um fala e o outro observa. Depois, um de cada lado da rua; no deslocamento das {hhmm(fA)}, ajustem o discurso.</p></div>
<div><div class="eyebrow" style="margin-bottom:2mm">Anotem na hora</div><p class="small" style="color:var(--ink)">Nome de quem decide, interesse de 0 a 2, objeção principal e se deu o WhatsApp. Trinta segundos depois de cada visita, antes da próxima.</p></div>
<div><div class="eyebrow" style="margin-bottom:2mm">Não façam</div><p class="small" style="color:var(--ink)">Falar de “IA” antes de falar de cliente; deixar panfleto no lugar da conversa; mandar mensagem em massa para números tirados da internet.</p></div></div>
<div class="panel" style="margin-top:4mm;padding:3.6mm 5.5mm 2.6mm">
<div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:2mm"><div class="eyebrow">Fale a língua do dono</div><div class="note">o dono compra o resultado, não o nome da técnica</div></div>
<table class="t dic"><tr><th style="width:52mm">Em vez de</th><th>Diga</th></tr>{DIC}</table></div>''', sec="Como abordar")

# =============== 11 OBJEÇÕES ===============
CHECK_L = [("O preço da entrada", "um número só, sem “depende”."), ("O prazo", "por exemplo, perfil pronto em 5 dias úteis."),
           ("Como recebem", "Pix, metade no início e metade na entrega."), ("Nota fiscal", "se emitem ou não; clínica costuma pedir."),
           ("Um exemplo para mostrar", "antes e depois de um perfil, mesmo que de um conhecido."), ("Quem fala e quem anota", "em cada visita, e quando trocam.")]
CHECK = "".join(f'<div><i></i><b>{E(a)}:</b> {E(b)}</div>' for a, b in CHECK_L)

marca("Objeções")
objs = [("“Tá fraco, não tenho dinheiro.”", "Por isso começamos pelo que não exige anúncio: Google e WhatsApp. Em Goiás, mais da metade dos negócios vendeu menos este ano, e quem aparece bem no Google fica com o cliente do vizinho."),
        ("“Meu sobrinho cuida disso.”", "Ótimo, mando o diagnóstico para ele também. O que falta hoje é [a lacuna da ficha]."),
        ("“Já tenho Instagram.”", "O Instagram é vitrine para quem já te segue. Quem procura “[categoria] perto de mim” cai no Google, e 96% leem as avaliações antes de escolher."),
        ("“Não confio em IA.”", "Ela só responde o básico na hora, como preço, horário e agenda, e passa o resto para você. Cliente que espera resposta vai para o concorrente."),
        ("“Passa outro dia.”", "Claro. Qual dia e horário são melhores? Te mando o diagnóstico antes, para você já olhar."),
        ("“Quanto custa?”", "A arrumação do Google e do WhatsApp fica entre R$ 250 e R$ 450, uma vez só. Mas antes te mando o diagnóstico grátis, para ver se faz sentido."),
        ("“Já paguei anúncio e não deu nada.”", "Acontece muito quando o perfil não está pronto para receber o cliente. Por isso começamos pelo Google e pelo WhatsApp, que não gastam verba.")]
obj_html = "".join(f'<div class="obj"><div class="q">{E(q)}</div><div class="a">{E(a)}</div></div>' for q, a in objs)
pagina(f'''<div class="eyebrow ac">11 · Objeções</div>
<h2 class="big" style="margin:3mm 0 6mm">O que vão dizer,<br><em>e o que responder.</em></h2>
<div class="grid2" style="gap:5.5mm 10mm">{obj_html}
<div class="obj" style="border-top-color:var(--rule)"><div class="q" style="color:var(--ink2)">Regra geral</div><div class="a">Concordar, devolver uma pergunta e voltar ao próximo passo. Ninguém precisa decidir nada no sábado.</div></div></div>
<div class="grid2" style="margin-top:8mm">
<div class="panel"><div class="eyebrow" style="margin-bottom:2.5mm">Sinais para insistir</div><ul class="dots small" style="color:var(--ink)">
<li>O dono está no balcão e reclama de movimento.</li><li>Pergunta preço ou “como funciona”.</li><li>Mostra o próprio celular cheio de mensagens sem resposta.</li><li>Abriu há pouco tempo (a ficha marca “Aberto em …”).</li></ul></div>
<div class="panel"><div class="eyebrow" style="margin-bottom:2.5mm">Sinais para agradecer e seguir</div><ul class="dots small" style="color:var(--ink)">
<li>É franquia ou rede, e o marketing é da matriz.</li><li>Quem atende não decide e não sabe quem decide.</li><li>Já tem agência e está satisfeito.</li><li>Fila no balcão: peçam um horário e voltem depois.</li></ul></div></div>
<div class="darkp" style="margin-top:5mm;padding:5mm 6mm">
<div class="eyebrow" style="color:#9d998f;margin-bottom:3mm">Combinem antes de sábado: a pergunta vai aparecer</div>
<div class="check">{CHECK}</div></div>''', sec="Objeções")

# =============== 12 SEGMENTOS ===============
marca("Ângulos por segmento")
cont = {}
for a in AREA:
    for it in D[a]["itens"]:
        cont.setdefault(it["seg"], {"pedro": 0, "atheneu": 0})[a] += 1
segs = sorted([k for k in cont if k != "outro"], key=lambda k: -(cont[k]["pedro"] + cont[k]["atheneu"]))


def seg_card(k):
    s = SEG[k]; c = cont[k]
    partes = []
    if c["atheneu"]:
        partes.append(f'{c["atheneu"]} no Parque Atheneu')
    if c["pedro"]:
        partes.append(f'{c["pedro"]} no Pedro Ludovico')
    return f'''<div class="seg"><h3>{E(s["rotulo"])}</h3><div class="cnt">{" · ".join(partes)}</div><dl>
<dt>Gancho</dt><dd>{E(s["gancho"])}</dd><dt>Mostrar</dt><dd>{E(s["mostrar"])}</dd><dt>Oferta</dt><dd>{E(s["oferta"])}</dd><dt>Pergunte</dt><dd>{E(s["pergunta"])}</dd></dl></div>'''


pagina(f'''<div class="eyebrow ac">12 · Ângulos por segmento</div>
<h2 class="big" style="margin:3mm 0 6mm">Cada segmento tem<br><em>uma dor diferente em dezembro.</em></h2>
<div class="grid2" style="gap:6mm 9mm">{"".join(seg_card(k) for k in segs[:6])}</div>''', sec="Ângulos por segmento")
pagina(f'''<div class="grid2" style="gap:6mm 9mm">{"".join(seg_card(k) for k in segs[6:])}</div>''', sec="Ângulos por segmento")


# =============== ROTAS E FICHAS, NA ORDEM DO DIA ===============
P_RES = {}


def itin(rota, rotulos):
    rows = []
    for it in rota:
        if it["seq"] in rotulos:
            rows.append(f'<div class="lb">{rotulos[it["seq"]]}</div>')
        d = it.get("dist_ant_m") or 0
        sab = "sem horário no Google" if it["sab"] == "não informado" else it["sab"]
        rows.append(f'<div class="r"><span class="pin {it["classe"]}">{it["seq"]}</span><span class="t">{it["eta"]}</span>'
                    f'<span class="nm">{E(nome_exib(it))}<small>{E(end_curto(it))} · sáb. {E(sab)}</small></span>'
                    f'<span class="d">{("+" + dist_txt(d)) if d else "início"}</span></div>')
    return '<div class="itin end">' + "".join(rows) + "</div>"


def p_mapa(ks, area, numero, turno, h2, sid, rotulos=None):
    a = AREA[area]
    rotulos = rotulos or {}
    rota = [i for k in ks for i in rota_bl(k)]
    res = [i for k in ks for i in res_bl(k)]
    nA = sum(1 for i in rota if i["classe"] == "A")
    km = sum(INFO[k]["dist_km"] for k in ks)
    marca(f"{turno}: {a['curto']}")
    stats = [(str(len(rota)), f"paradas · {nA} A e {len(rota) - nA} B"), (f"{nf(km)} km", "a pé, pelas ruas"),
             (rota[0]["eta"], f"início · fim ≈ {hhmm(fim_visita(rota[-1]))}")]
    st_html = "".join(f'<div class="mst"><div class="v">{v}</div><div class="l">{G.esc(l)}</div></div>' for v, l in stats)
    linhas = _m.ceil((len(rota) + len(rotulos)) / 2)
    h_mm = max(105, min(176, 265 - 31 - 4 - 9 - linhas * 7.9 - 5))
    pagina(f'''<div style="{ac_style(area)}">
<div style="display:flex;justify-content:space-between;align-items:flex-end;gap:6mm">
<div style="max-width:108mm"><div class="eyebrow ac">{numero} · {turno} · {E(a['nome'])}</div>
<h2 class="mid" style="margin:2.5mm 0 0">{h2}</h2></div>
<div class="msts">{st_html}</div></div>
<div class="mapbox" style="margin-top:4mm">{mapa_rota(rota, res, a["hexa"], "r" + sid, h=int(h_mm * MM))}<div class="attr">Mapa: © colaboradores do OpenStreetMap</div></div>
<div class="mleg">
<span><span class="pin A">1</span>alvo A</span>
<span><span class="pin B">2</span>alvo B no caminho</span>
<span><svg width="12" height="12"><circle cx="6" cy="6" r="3.4" fill="#fff" stroke="#9e998e" stroke-width="1.3"/></svg>reserva (página {{P_RES_{sid}}})</span>
<span style="margin-left:auto">Chegada prevista com 7 min por A, 4 min por B e 4,5 km/h a pé.</span></div>
{itin(rota, rotulos)}</div>''', sec=f"{turno} · {a['curto']}", cor=a["ac"], acd=a["acd"])


def fecho(paradas, sec, sobra):
    """Usa o espaço livre da última página da seção: lista das paradas para marcar no campo ou linhas para anotar."""
    alt_ctl = 14 + 6.6 * (len(paradas) + 1)
    if sobra >= alt_ctl + 4:
        linhas = "".join(f'<tr><td><span class="pin {i["classe"]}">{i["seq"]}</span></td><td style="font-weight:500">{E(corta_t(nome_exib(i), 34))}</td>'
                         f'<td style="font-family:var(--mono);font-size:6.8pt;color:var(--ink2)">{i["eta"]}</td>'
                         '<td class="bx"></td><td class="bx"></td><td class="bx"></td><td class="ln"></td></tr>' for i in paradas)
        return (f'<div class="ctl"><div class="res-h" style="margin:0 0 2mm"><h3>Controle do bloco</h3><span class="note">marquem na hora · passem para a planilha à noite</span></div>'
                '<table><colgroup><col style="width:7mm"><col style="width:62mm"><col style="width:13mm"><col style="width:16mm"><col style="width:17mm"><col style="width:19mm"><col></colgroup>'
                '<tr><th></th><th>Estabelecimento</th><th>Hora</th><th>Falou c/ dono</th><th>Deu WhatsApp</th><th>Quer diagnóstico</th><th>Voltar quando · objeção</th></tr>'
                f'{linhas}</table></div>')
    if sobra >= 45:
        return (f'<div class="notas ctl"><div class="res-h" style="margin:0"><h3>Anotações</h3><span class="note">{E(sec)}: quem pediu para voltar, objeções, ideias</span></div>'
                f'<div class="ln" style="height:{sobra - 22:.0f}mm"></div></div>')
    return ""


def p_fluxo(ks, area, sec, sid, extras=()):
    """Fichas da rota na ordem das paradas e, em seguida, a reserva do bloco (e grupos extras), enchendo as páginas."""
    a = AREA[area]
    DISP, GF, GM, HH0, HH1 = 268.0, 6.2, 3.2, 12.5, 16.5
    els = [("f", it, ALT[f"{area}-{it['rank']}"]) for k in ks for it in rota_bl(k)]
    res = sorted([i for k in ks for i in res_bl(k)], key=lambda i: (i["perto_de"], i["perto_m"]))
    for gid, tit, nota, lista in [(sid, "Reserva · perto da rota", "se sobrar tempo, ou para a próxima visita · em ordem de parada", res)] + list(extras):
        if not lista:
            continue
        els.append(("h", (gid, tit, nota), None))
        for j in range(0, len(lista), 2):
            par = lista[j:j + 2]
            els.append(("m", par, max(ALT[f"{i['area']}-{i['rank']}"] for i in par)))
    paginas, pg, usado = [], [], 0.0
    for n, (t, x, h) in enumerate(els):
        ant = pg[-1][0] if pg else None
        if t == "h":
            prox = els[n + 1][2]
            if pg and usado + HH1 + prox > DISP:
                paginas.append(pg); pg, usado = [], 0.0
            usado += HH1 if pg else HH0
        else:
            extra = h + ((GF if t == "f" else GM) if ant == t else 0)
            if pg and usado + extra > DISP:
                paginas.append(pg); pg, usado = [], 0.0; extra = h
            usado += extra
        pg.append((t, x, h))
    if pg:
        paginas.append(pg)
    sobra = DISP - usado
    paradas = [it for k in ks for it in rota_bl(k)]
    for npg, pg in enumerate(paginas):
        partes, bf, bm = [], [], []

        def despeja():
            if bf:
                partes.append('<div class="cards">' + "".join(bf) + "</div>"); bf.clear()
            if bm:
                partes.append('<div class="mini">' + "".join(bm) + "</div>"); bm.clear()
        for t, x, h in pg:
            if t == "f":
                bf.append(ficha_A(x, area) if x["classe"] == "A" else ficha_B(x, area))
            elif t == "h":
                despeja()
                gid, tit, nota = x
                P_RES[gid] = len(PAGES) + 1
                if gid == "fora":
                    TL["Para outro dia"] = len(PAGES) + 1
                partes.append(f'<div class="res-h" style="margin-top:{5 if partes else 1}mm"><h3>{tit}</h3><span class="note">{nota}</span></div>')
            else:
                bm.extend(f'<div style="{ac_style(i["area"])}">{mini(i)}</div>' for i in x)
        despeja()
        if npg == len(paginas) - 1:
            partes.append(fecho(paradas, sec, sobra))
        seqs = [x["seq"] for t, x, h in pg if t == "f"]
        faixa = (f"paradas {seqs[0]:02d}–{seqs[-1]:02d}" if len(seqs) > 1 else f"parada {seqs[0]:02d}") if seqs else "reserva"
        pagina(f'<div style="{ac_style(area)}">{"".join(partes)}</div>', sec=f"{sec} · {faixa}", cor=a["ac"], acd=a["acd"], cls="fichas")


p_mapa([kA], "atheneu", "13", "Manhã", "Às 8h, quem <em>fecha ao meio-dia.</em>", "AM")
p_fluxo([kA], "atheneu", "Manhã · Parque Atheneu", "AM")
p_mapa([kP], "pedro", "14", "Fim da manhã", "Primeiro quem fecha cedo; <em>restaurante antes das 11h.</em>", "PL")
p_fluxo([kP], "pedro", "Fim da manhã · Pedro Ludovico", "PL",
        extras=[("fora", "Para outro dia", "bons alvos fora do horário deste sábado: só abrem no almoço ou à noite",
                 sorted(FORA, key=lambda i: -i["score"]))])
ROT_T = {}
if lL:
    ROT_T[lL[0]["seq"]] = f"Almoço · {lL[0]['eta']}"
if DIA_AT:
    ROT_T[DIA_AT[0]["seq"]] = f"Pausa · tarde a partir das {DIA_AT[0]['eta']}"
if NOITE_AT:
    ROT_T[NOITE_AT[0]["seq"]] = f"Noite · a partir das {NOITE_AT[0]['eta']}"
p_mapa([kL, kT], "atheneu", "15", "Almoço, tarde e noite", "Almoço no alvo, tarde no comércio, <em>noite na abertura.</em>", "PM", ROT_T)
p_fluxo([kL, kT], "atheneu", "Almoço, tarde e noite · Parque Atheneu", "PM")

# =============== 16 DEPOIS ===============
marca("Depois do sábado")
P_DEPOIS = len(PAGES) + 1
cad = [("Sábado, 20h–22h", "Diagnóstico", "Para todos que deram o WhatsApp, com uma pergunta simples: “qual desses três ajustes faz mais sentido?”"),
       ("Segunda", "“Conseguiu ver?”", "Com um exemplo de antes e depois de outro perfil."),
       ("Terça a quinta", "15 minutos", "Conversa no próprio negócio, num horário calmo."),
       ("Dia 7", "Proposta", "Uma página, um preço só, começando pela entrada."),
       ("Dia 14", "Última mensagem", "“Posso encerrar por aqui?” costuma trazer resposta.")]
cols = ["Data", "Negócio", "Área", "Falou c/ dono", "Interesse 0–2", "WhatsApp", "Diagnóstico", "Reunião", "Proposta", "Fechou", "Valor", "Objeção principal"]
larg = [11, 32, 13, 12, 12, 12, 13, 12, 12, 10, 12, 30]
sheet = ('<table class="sheet"><colgroup>' + "".join(f'<col style="width:{w}mm">' for w in larg) + "</colgroup><tr>" + "".join(f"<th>{c}</th>" for c in cols) + "</tr>"
         + "".join("<tr>" + "<td></td>" * len(cols) + "</tr>" for _ in range(12)) + "</table>")
pagina(f'''<div class="eyebrow ac">16 · Depois do sábado</div>
<h2 class="big" style="margin:3mm 0 4mm">A venda vem em uma a três semanas,<br><em>não no sábado.</em></h2>
<p class="lead">Quem decide a venda é o número de conversas com o dono e o acompanhamento nos dias seguintes. Respondam rápido e no mesmo canal.</p>
<div class="cad" style="margin-top:6mm">{"".join(f'<div class="d"><div class="dot"></div><div class="w">{E(w)}</div><div class="t">{E(t)}</div><div class="x">{E(x)}</div></div>' for w, t, x in cad)}</div>
<div class="panel" style="margin-top:7mm;padding:4mm 5mm"><p class="small" style="color:var(--ink);margin:0"><b>Não mandem mensagem em massa</b> para números tirados da internet ou da base de CNPJ: 78% das pessoas já receberam mensagem de empresa a quem não deram o número, metade nem lê e 17% bloqueiam (Opinion Box, via Consumidor Moderno). O WhatsApp também pode banir o número.</p></div>
<div style="margin-top:7mm;display:flex;justify-content:space-between;align-items:baseline"><div class="eyebrow">Planilha de campo · imprimam ou copiem as colunas</div><div class="note">Interesse: 0 = não, 1 = talvez, 2 = quer o diagnóstico</div></div>
<div style="margin-top:2.5mm">{sheet}</div>
<p class="small" style="margin-top:4mm">Depois de dois sábados, comparem as taxas por área, por bloco do dia e por segmento (abordagem → dono → WhatsApp → reunião → venda) e concentrem o esforço no que converte.</p>''', sec="Depois do sábado")

# =============== 17 MÉTODO E FONTES ===============
marca("Método, fontes e limites")
N_SEM_H = sum(1 for i in ROTA_DIA if i["sab"] == "não informado")
fontes = [("Base de CNPJ, dados abertos (nov/2026)", "Receita Federal", "https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9"),
          ("Pulso dos Pequenos Negócios, 13ª edição (UF)", "Sebrae, set/2026", "https://datasebrae.com.br/wp-content/uploads/2026/09/Pulso-dos-Peq-Neg-13-ed_UF.pdf"),
          ("Previsão hora a hora para Goiânia", f"Open-Meteo, consultada em {CLIMA['consultado'] if CLIMA else '—'}", "https://open-meteo.com/"),
          ("Região da 44 espera 1 milhão de compradores", "Diário de Aparecida, 19/11/2026", "https://www.diariodeaparecida.com.br/2026/11/19/regiao-da-44-espera-1-milhao-de-compradores-e-r-1-bilhao-em-vendas-ate-o-fim-do-ano/"),
          ("Região da 44 já faz metade das vendas no atacado pela internet", "Portal 6, 15/08/2026", "https://portal6.com.br/2026/08/15/regiao-da-44-ja-faz-metade-das-vendas-no-atacado-pela-internet-e-disputa-clientes-com-shein-e-shopee/"),
          ("Região da 44 prepara marketplace próprio", "Portal 6, 19/05/2026", "https://portal6.com.br/2026/05/19/regiao-da-44-prepara-marketplace-proprio-para-enfrentar-apps-asiaticos-e-fim-da-taxa-das-blusinhas-em-goiania/"),
          ("The Short Life of Online Sales Leads", "Oldroyd e outros, Harvard Business Review, 2011", "https://scholarsarchive.byu.edu/facpub/9711"),
          ("Pequenas empresas e redes sociais (Pulso 12ª ed.)", "Blog Ravia", "https://blog.ravia.app/pequenas-empresas-redes-sociais-pesquisa/"),
          ("Avaliações no Google impactam a escolha de 96% dos consumidores", "Novo Varejo (Decisão Local 2025)", "https://novovarejo.com.br/avaliacoes-no-google-impactam-a-escolha-de-96-dos-consumidores/"),
          ("Dicas para melhorar a classificação local", "Google, Ajuda do Perfil da Empresa", "https://support.google.com/business/answer/10515606?hl=en-GB"),
          ("Empresa no Google pelo App Sebrae, de graça", "Agência Sebrae", "https://rr.agenciasebrae.com.br/cultura-empreendedora/rapido-e-de-graca-empreendedores-podem-agora-colocar-sua-empresa-no-google-pelo-app-sebrae/"),
          ("BotConversa ou Blip Go: o limite de IA muda a conta", "Quasa", "https://quasa.io/pt/media/botconversa-ou-blip-go-o-limite-de-ia-muda-a-conta-do-whatsapp"),
          ("Quanto cobrar como social media", "Jamile Fernandes", "https://jamilefernandes.com.br/blog/quanto-cobrar-social-media"),
          ("Quanto custa um gestor de tráfego pago (2026)", "André Rocha", "https://andrerochaconsultor.com.br/trafego-pago/quanto-custa-gestor-trafego-pago-brasil-2026/"),
          ("Comunicação de empresas no WhatsApp (Opinion Box)", "Consumidor Moderno", "https://consumidormoderno.com.br/comunicacao-empresas-no-whatsapp-pesquisa/"),
          ("Região da 44: guia completo", "Curta Mais", "https://curtamais.com.br/goiania/regiao-da-44-em-goiania-guia-completo-para-aproveitar-ao-maximo-e-garantir-as-melhores-compras/"),
          ("Is door-to-door sales worth it?", "LeadScout (blog)", "https://leadscoutapp.com/blog/is-door-to-door-sales-worth-it"),
          ("Door-to-door selling statistics", "WorldMetrics (agregador)", "https://worldmetrics.org/door-to-door-selling-statistics/"),
          ("Como prospectar clientes para agência de marketing digital", "Ultralize (blog)", "https://blog.ultralize.com.br/como-prospectar-clientes-agencia-marketing-digital")]
f_html = "".join(f'<li><a href="{E(u)}"><b>{E(t)}</b></a> · {E(o)}</li>' for t, o, u in fontes)


def _bairro(e):
    m = re.search(r"-\s*([^,–-]+),\s*(?:Goiânia|Aparecida de Goiânia)", e)
    return re.sub(r"\s+I+$", "", m.group(1).strip()).title().replace("St. ", "Setor ") if m else None


def _bairros(area, proprio):
    its = [i for i in D[area]["itens"] if i["grupo"] == "rota"]
    c, apa = {}, {}
    for i in its:
        b = _bairro(i["endereco"]) or "?"
        c[b] = c.get(b, 0) + 1
        apa[b] = apa.get(b, 0) + ("Aparecida" in i["endereco"])
    viz = [f"{n} no {b}" + (f" ({apa[b]} já em Aparecida de Goiânia)" if apa[b] else "")
           for n, b in sorted(((n, b) for b, n in c.items() if b not in (proprio, "?")), reverse=True)]
    return len(its), c.get(proprio, 0), (", ".join(viz[:-1]) + " e " + viz[-1]) if len(viz) > 1 else "".join(viz)


_tA, _pA, _vA = _bairros("atheneu", "Parque Atheneu")
_tP, _pP, _vP = _bairros("pedro", "Setor Pedro Ludovico")
AREA_TXT = (f"A busca vai até 1 km do centro de cada área, então a rota passa um pouco da divisa dos bairros. Das {_tA} paradas do Parque Atheneu, "
            f"{_pA} ficam no próprio bairro, {_vA}. Das {_tP} do Pedro Ludovico, {_pP} ficam no setor, {_vP}.")
pagina(f'''<div class="eyebrow ac">17 · Método, fontes e limites</div>
<h2 class="mid" style="margin:3mm 0 5mm">Como a lista e a rota foram feitas</h2>
<div class="grid2" style="gap:9mm">
<div style="font-size:8.3pt">
<p><b>1. Onde há comércio.</b> Contamos os estabelecimentos ativos de Goiânia e Aparecida na base de CNPJ da Receita (nov/2026), em 16 segmentos de comércio e serviço local, por bairro, e separamos os MEI pelo arquivo do Simples.</p>
<p><b>2. Quem tem clientela.</b> No Google Maps (visão pública, sem login), fizemos as mesmas 20 buscas em cada área e abrimos o perfil de cada comércio com 8 ou mais avaliações a até 1 km do centro: site, Instagram, horários e se o perfil tem dono.</p>
<p><b>3. Quem entra.</b> Só negócios independentes com 20 ou mais avaliações que abrem no sábado. Redes, franquias, órgãos públicos, operadoras, condomínios e centros comerciais ficaram fora.</p>
<p><b>4. A nota.</b> Clientela (até 3 pontos pelas avaliações, +0,5 com nota 4,5 ou mais, −0,6 abaixo de 4, −1,5 acima de 1.500 avaliações) + lacunas no Google (sem dono 1,2; nenhum link 1,0; Instagram fora do perfil 0,5; sem horário 0,4) + segmento (2,4, 1,6 ou 0,8). Os 15 primeiros de cada área são A; os 35 seguintes, B.</p>
<p><b>5. O dia em blocos.</b> Cada lugar vai para o último bloco do dia em que está aberto: quem fecha cedo no Parque Atheneu fica com a manhã; restaurante que só abre no almoço vira o almoço; restaurante fora do almoço não entra entre 11h e 14h. A ordem das paradas segue as ruas do OpenStreetMap e o horário de cada lugar (7 min por A, 4 por B, 4,5 km/h). Os B entram quando o desvio é pequeno; os outros ficam na reserva.</p>
<p><b>6. Receita Federal.</b> A data de abertura aparece quando o nome fantasia e o CEP (ou o número) do CNPJ batem com o perfil do Google.</p>
<p><b>7. Fotos e clima.</b> Foto principal e fachada (Street View) do perfil público; quando a foto principal mostra pessoas, o guia usa a fachada. Previsão do Open-Meteo para Goiânia.</p>
</div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">O que ficou em aberto</div><ul class="dots small" style="color:var(--ink)">
<li>{N_SEM_H} das {N_ROTA} paradas não mostram horário no Google (relemos os perfis e continuava faltando). A rota supõe 8h às 17h30 (18h em diante para lanche da noite): confirmem na porta.</li>
<li>A previsão do tempo foi consultada dois dias antes e pode mudar; vale olhar de novo no sábado cedo.</li>
<li>Horários do Google podem estar desatualizados, principalmente em dezembro.</li>
<li>O Google Maps público limita cada busca a cerca de 60 resultados e subestima as áreas mais densas.</li>
<li>Endereço de CNPJ é endereço fiscal: MEI costuma registrar a casa.</li>
<li>Não há dado bom de conversão de prospecção presencial no Brasil: o funil da página {{P_44}} é hipótese.</li>
<li>A amostra do Sebrae em Goiás tem 299 respostas, sem margem de erro divulgada.</li>
<li>Não confirmamos se as galerias da 44 permitem abordar lojistas.</li></ul>
<div class="eyebrow" style="margin:5mm 0 2.5mm">Privacidade</div>
<p class="small" style="color:var(--ink)">O guia usa só informação pública de empresas. Telefones ficaram de fora de propósito: o contato vem da conversa, com permissão do dono.</p>
<div class="eyebrow" style="margin:5mm 0 2.5mm">Onde ficam as paradas</div>
<p class="small" style="color:var(--ink)">{AREA_TXT}</p></div></div>
<div class="hr"></div>
<div class="eyebrow" style="margin-bottom:2.5mm">Fontes</div>
<ol class="num" style="columns:2;column-gap:9mm;font-size:7.4pt">{f_html}</ol>
<p class="note" style="margin-top:2mm">Coleta no Google Maps em 3/12/2026, à noite; previsão consultada em {CLIMA['consultado'] if CLIMA else '—'}; demais consultas em 3 e 4/12/2026. Mapas: © colaboradores do OpenStreetMap (ODbL). Fotos: perfis públicos no Google Maps.</p>''', sec="Método e fontes")

# =============== sumário e referências de página ===============
P_OFERTA = TL["O que oferecer e quanto cobrar"]
P_ROTEIRO = TL["Roteiro de abordagem"]
P_44 = TL["A 44, volume e qualidade"]
sumario = "".join(f'<div style="display:flex;justify-content:space-between;border-bottom:.5pt solid var(--rule);padding:.62mm 0"><span>{E(k)}</span><span style="font-family:var(--mono);font-size:7.2pt;color:var(--ink3)">{v:02d}</span></div>'
                  for k, v in TL.items())
REFS = {"{SUMARIO}": sumario, "{P_OFERTA}": str(P_OFERTA), "{P_DEPOIS}": str(P_DEPOIS), "{P_ROTEIRO}": str(P_ROTEIRO),
        "{P_44}": str(P_44), "{P_ROTEIRO_DIA}": str(P_ROTEIRO_DIA)}
REFS.update({f"{{P_RES_{k}}}": str(v) for k, v in P_RES.items()})
for p in PAGES:
    for k, v in REFS.items():
        p["html"] = p["html"].replace(k, v)
    sobra = re.findall(r"\{P_[A-Z_]+\}|\{SUMARIO\}", p["html"])
    if sobra:
        raise SystemExit(f"referência sem página: {sobra}")
