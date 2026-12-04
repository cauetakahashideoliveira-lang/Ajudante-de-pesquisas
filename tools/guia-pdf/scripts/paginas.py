# Executado dentro de build.py (modo final): compõe todas as páginas.
import math as _m

MM = 96 / 25.4   # px por mm
TL = {}          # marcadores de seção -> página (para o sumário)


def marca(nome):
    TL[nome] = len(PAGES) + 1


def ac_style(area):
    a = AREA[area]
    return f'--ac:{a["ac"]};--acl:{a["acl"]};--acd:{a["acd"]}'


def hhmm(m):
    m = int(round(m / 5) * 5)
    return f"{m // 60}h{m % 60:02d}"


def eta_min(it):
    h, m = it["eta"].split("h")
    return int(h) * 60 + int(m)


def nf(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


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


def bbox_de(latlngs, pad=0.12):
    la = [p[0] for p in latlngs]; lo = [p[1] for p in latlngs]
    s, n, w_, e = min(la), max(la), min(lo), max(lo)
    dy, dx = (n - s) * pad, (e - w_) * pad
    return (s - dy, w_ - dx, n + dy, e + dx)


def mapa_rota(area, w=680, h=572):
    rota = ROTA[area]; res = RES[area]
    hexa = AREA[area]["hexa"]
    pts = [(i["lat"], i["lng"]) for i in rota + res]
    P = MP.Proj(bbox_de(pts, 0.07), w, h)
    estilo = {"parque": "#e4eadb", "agua": "#c8dce8", "agua_w": 1.8,
              3: ("#e3dfd5", 1.1), 2: ("#d6d0c3", 2.0), 1: ("#cbc4b4", 3.0), 0: ("#bfb7a5", 3.6)}
    s = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="width:180mm;height:{h / MM:.1f}mm">',
         f'<rect width="{w}" height="{h}" fill="#f6f4ee"/>', MP.ruas_svg(WAYS, P, w, h, estilo)]
    # trajeto pelas ruas
    for it in rota:
        if it.get("trecho"):
            d = "M" + "L".join(f"{P(a, b)[0]:.1f},{P(a, b)[1]:.1f}" for a, b in it["trecho"])
            s.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="5.4" stroke-linecap="round" stroke-linejoin="round" opacity=".9"/>')
    for it in rota:
        if it.get("trecho"):
            d = "M" + "L".join(f"{P(a, b)[0]:.1f},{P(a, b)[1]:.1f}" for a, b in it["trecho"])
            s.append(f'<path d="{d}" fill="none" stroke="{hexa}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>')
    # reserva
    rp = [P(i["lat"], i["lng"]) for i in res]
    # paradas
    xy = [P(i["lat"], i["lng"]) for i in rota]
    raio = [10.5 if i["classe"] == "A" else 8.6 for i in rota]
    pos = MP.espalha(xy + rp, raio + [4.0] * len(rp))
    evitar = [((x, y), r + 7) for (x, y), r in zip(pos, raio + [4.0] * len(rp))]
    rot, _ = MP.rotulos_ruas(WAYS, P, w, h, evitar, "#8a8477", tam=8.4, maxn=11, uid=f"r{area}")
    s.append(rot)
    for (x, y), (x0, y0) in zip(pos[len(rota):], rp):
        s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.4" fill="#fff" stroke="#9e998e" stroke-width="1.3"/>')
    for it, (x, y), (x0, y0), r in zip(rota, pos, xy, raio):
        if _m.dist((x, y), (x0, y0)) > 3:
            s.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="#5f5c57" stroke-width=".8"/><circle cx="{x0:.1f}" cy="{y0:.1f}" r="1.8" fill="#5f5c57"/>')
        if it["classe"] == "A":
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{hexa}" stroke="#fff" stroke-width="2"/>'
                     f'<text x="{x:.1f}" y="{y + .4:.1f}" font-size="10" font-weight="700" fill="#fff" text-anchor="middle" dominant-baseline="central" style="font-family:\'Instrument Sans\'">{it["seq"]}</text>')
        else:
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" stroke="{hexa}" stroke-width="2.2"/>'
                     f'<text x="{x:.1f}" y="{y + .4:.1f}" font-size="9" font-weight="700" fill="#1a1a1a" text-anchor="middle" dominant-baseline="central" style="font-family:\'Instrument Sans\'">{it["seq"]}</text>')
    # início e fim
    for it, txt in ((rota[0], "início " + rota[0]["eta"]), (rota[-1], "fim ≈ " + D[area]["fim"])):
        x, y = pos[rota.index(it)]
        s.append(f'<text x="{x + 14:.1f}" y="{y - 10:.1f}" font-size="8.6" font-weight="600" fill="#1a1a1a" style="font-family:\'JetBrains Mono\';letter-spacing:.06em;text-transform:uppercase;paint-order:stroke;stroke:#f6f4ee;stroke-width:3px">{txt.upper()}</text>')
    # escala e norte
    mpp = P.m_por_px(); L = 200 / mpp
    s.append(f'<g transform="translate(16,{h - 22})"><rect x="-6" y="-12" width="{L + 46:.0f}" height="22" rx="4" fill="#f6f4ee" opacity=".85"/><line x1="0" x2="{L:.1f}" y1="0" y2="0" stroke="#1a1a1a" stroke-width="1.4"/>'
             f'<line x1="0" x2="0" y1="-3" y2="3" stroke="#1a1a1a" stroke-width="1.4"/><line x1="{L:.1f}" x2="{L:.1f}" y1="-3" y2="3" stroke="#1a1a1a" stroke-width="1.4"/>'
             f'<text x="{L + 6:.1f}" y="0" font-size="8.4" dominant-baseline="central" style="font-family:\'JetBrains Mono\'" fill="#1a1a1a">200 m</text></g>')
    s.append(f'<g transform="translate({w - 22},24)"><path d="M0,-12 L5,4 L0,1 L-5,4 Z" fill="#1a1a1a"/><text x="0" y="14" font-size="8" text-anchor="middle" style="font-family:\'JetBrains Mono\'" fill="#1a1a1a">N</text></g>')
    s.append("</svg>")
    return "".join(s)


def km_entre_rotas():
    import ruas as _R
    g = _R.Grafo(f"{BASE}/osm/osm.json")
    a, b = ROTA["pedro"][-1], ROTA["atheneu"][0]
    na, _ = g.mais_proximo(a["lat"], a["lng"]); nb, _ = g.mais_proximo(b["lat"], b["lng"])
    dist, _ = g.dijkstra(na, [nb], limite=30)
    return dist.get(nb)


KM_ALMOCO = km_entre_rotas()


def mapa_capa(w=794, h=741):
    todos = [(i["lat"], i["lng"]) for a in AREA for i in D[a]["itens"]]
    s0, w0, n0, e0 = bbox_de(todos, 0.10)
    dy = (n0 - s0) * 0.22
    P0 = MP.Proj((s0 - dy, w0, n0 + dy * 0.2, e0), w, h)
    ty = 18  # desce o conteúdo um pouco, para afastar do topo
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
    # ligação manhã -> tarde (curva) e rótulo no meio da curva
    pa = P(ROTA["pedro"][-1]["lat"], ROTA["pedro"][-1]["lng"]); pb = P(ROTA["atheneu"][0]["lat"], ROTA["atheneu"][0]["lng"])
    cx_, cy_ = (pa[0] + pb[0]) / 2 + 40, (pa[1] + pb[1]) / 2 - 70
    mx, my = .25 * pa[0] + .5 * cx_ + .25 * pb[0], .25 * pa[1] + .5 * cy_ + .25 * pb[1]
    s.append(f'<path d="M{pa[0]:.1f},{pa[1]:.1f} Q{cx_:.1f},{cy_:.1f} {pb[0]:.1f},{pb[1]:.1f}" fill="none" stroke="#9a968c" stroke-width="1" stroke-dasharray="2 4" stroke-linecap="round"/>')
    s.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="2.4" fill="#9a968c"/>')
    s.append(f'<text x="{mx + 10:.1f}" y="{my + 3:.1f}" font-size="9" fill="#b3afa6" style="font-family:\'JetBrains Mono\';letter-spacing:.08em">ALMOÇO · ≈ {nf(KM_ALMOCO)} KM PELAS RUAS</text>')
    s.append(f'<defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#121316" stop-opacity="0"/><stop offset="1" stop-color="#121316" stop-opacity="1"/></linearGradient></defs>'
             f'<rect x="0" y="{h - 150}" width="{w}" height="150" fill="url(#fade)"/>')

    # rótulos das áreas, logo abaixo de cada grupo (desenhados depois do degradê)
    def rot(area, ancora):
        xy = [P(i["lat"], i["lng"]) for i in ROTA[area] + RES[area]]
        x = min(p[0] for p in xy) if ancora == "start" else max(p[0] for p in xy)
        y = max(p[1] for p in xy) + 40
        hexa = AREA[area]["hexa"]; a = AREA[area]
        janela = f'{ROTA[area][0]["eta"]}–{D[area]["fim"]}'
        return (f'<text x="{x:.1f}" y="{y - 20:.1f}" font-size="9.5" fill="{hexa}" text-anchor="{ancora}" style="font-family:\'JetBrains Mono\';letter-spacing:.12em;font-weight:600">{a["turno"].upper()} · {janela}</text>'
                f'<text x="{x:.1f}" y="{y + 2:.1f}" font-size="22" fill="#f1efe9" text-anchor="{ancora}" style="font-family:\'Instrument Serif\'">{a["curto"]}</text>')
    s.append(rot("pedro", "start"))
    s.append(rot("atheneu", "end"))
    s.append("</svg>")
    return "".join(s)


# =============== DADOS DAS ROTAS ===============
N_A = sum(1 for a in AREA for i in ROTA[a] if i["classe"] == "A")
N_ROTA = sum(len(ROTA[a]) for a in AREA)
KM = D["pedro"]["dist_km"] + D["atheneu"]["dist_km"]
NOITE_AT = [i for i in ROTA["atheneu"] if eta_min(i) >= 17 * 60 + 50]
DIA_AT = [i for i in ROTA["atheneu"] if eta_min(i) < 17 * 60 + 50]

# =============== CAPA ===============
pagina(f'''<div class="map">{mapa_capa()}</div>
<div class="cred">Preparado em 4/12/2026<br>Google Maps · Receita Federal · OpenStreetMap · Sebrae</div>
<div class="title"><div class="eyebrow">Guia de campo · prospecção de comércio local</div>
<h1 style="margin-top:3mm">Sábado de<br><em>prospecção</em></h1>
<div class="sub">Goiânia, sábado, 5 de dezembro de 2026. Manhã no Setor Pedro Ludovico; tarde e noite no Parque Atheneu.</div></div>
<div class="stats">
<div><div class="v">{N_ROTA}</div><div class="l">paradas em duas rotas a pé, com horário previsto</div></div>
<div><div class="v">{N_A}</div><div class="l">alvos A: clientela, lacuna no Google e segmento que paga</div></div>
<div><div class="v">{nf(KM)} km</div><div class="l">de caminhada pelas ruas, somando as duas rotas</div></div>
<div><div class="v">{G.esc(f"{len(PTS_MAPS):,}".replace(",", "."))}</div><div class="l">comércios mapeados; 100 viraram ficha neste guia</div></div>
</div>''', cls="cover")

# =============== 01 O DIA ===============
marca("O dia em uma página")
t0, t1 = 7 * 60, 22 * 60 + 15


def bx(a, b):
    return f"left:{100 * (a - t0) / (t1 - t0):.2f}%;width:{100 * (b - a) / (t1 - t0):.2f}%"


fimP = eta_min(ROTA["pedro"][-1]) + 7
fimDia = eta_min(DIA_AT[-1]) + 7
iniN = eta_min(NOITE_AT[0]); fimN = eta_min(NOITE_AT[-1]) + 7
ticks = "".join(f'<div class="tick" style="left:{100 * (h * 60 - t0) / (t1 - t0):.2f}%">{h}h</div>' for h in range(7, 23, 2))
tl = f'''<div class="tl">
<div class="lbl" style="left:0">Pedro Ludovico</div><div class="lbl" style="{bx(15 * 60 + 30, 16 * 60)}">Parque Atheneu</div>
<div class="blk" style="{bx(7 * 60 + 45, fimP)};background:var(--orange);color:#fff"><b>Rota da manhã</b>{len(ROTA['pedro'])} paradas · {nf(D['pedro']['dist_km'])} km</div>
<div class="blk" style="{bx(fimP + 5, 15 * 60 + 25)};background:var(--panel2)"><b>Almoço e ajuste</b>o que funcionou, o que travou</div>
<div class="blk" style="{bx(15 * 60 + 30, fimDia)};background:var(--blue);color:#fff"><b>Tarde</b>{len(DIA_AT)} paradas</div>
<div class="blk" style="{bx(iniN, fimN)};background:var(--blue-d);color:#fff"><b>Noite</b>{len(NOITE_AT)} na abertura</div>
<div class="blk" style="{bx(fimN + 13, 22 * 60)};background:var(--ink);color:#fff"><b>Diagnósticos</b>enviar até 22h</div>
<div class="axis"></div>{ticks}</div>'''
metas = [("45", "abordagens no dia (as 42 paradas + reserva)"), ("20", "conversas com o dono ou com quem decide"), ("8", "WhatsApps do dono, com permissão"),
         ("8", "diagnósticos enviados no mesmo dia, até as 22h"), ("3", "conversas marcadas para terça a quinta")]
pagina(f'''<div class="eyebrow ac">01 · O plano</div>
<h2 class="big" style="margin:3mm 0 4mm">Manhã no Pedro Ludovico,<br><em>tarde e noite no Parque Atheneu.</em></h2>
<p class="lead">O Pedro Ludovico tem <b>2,4 vezes mais comércios com clientela</b> num raio de 600 m e fecha cedo no sábado: vai de manhã. O Parque Atheneu fica aberto à tarde, tem os lugares que só abrem à noite e é perto de casa. A meta do sábado não é vender. É sair com <b>diagnósticos para mandar no mesmo dia</b> e conversas marcadas para a semana.</p>
<div style="margin-top:6mm" class="eyebrow">Sábado, 5/12</div>
{tl}
<div class="panel" style="margin-top:3mm;padding:4.5mm 5mm">
<div class="eyebrow" style="margin-bottom:3mm">Metas do sábado</div>
<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:4mm">{''.join(f'<div class="stat"><div class="v">{v}</div><div class="l">{G.esc(l)}</div></div>' for v, l in metas)}</div></div>
<div class="grid2" style="margin-top:6mm">
<div><div class="eyebrow" style="margin-bottom:2.5mm">Sexta à noite</div><ol class="num">
<li>Escolher <b>uma</b> oferta para falar: “Google e WhatsApp em ordem” (página {{P_OFERTA}}).</li>
<li>Deixar no celular um antes e depois de perfil do Google, o QR code do WhatsApp de vocês e a planilha (página {{P_DEPOIS}}).</li>
<li>Abrir este guia no celular: os nomes e os QR codes levam direto ao Google Maps de cada lugar.</li>
<li>Treinar a abertura de 30 segundos em voz alta, um para o outro (página {{P_ROTEIRO}}).</li></ol></div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">Regras do dia</div><ul class="dots">
<li><b>Falar com quem decide.</b> Se o dono não estiver, peça o nome e o melhor horário, e siga.</li>
<li><b>Vender o próximo passo, não o serviço:</b> o diagnóstico grátis enviado hoje à noite.</li>
<li><b>Salão e barbearia no sábado:</b> só o WhatsApp do dono e um horário na terça ou quarta.</li>
<li><b>Restaurante:</b> antes das 10h30 ou depois das 14h. <b>Hamburgueria e espetinho:</b> na abertura.</li>
<li><b>Em dupla:</b> as cinco primeiras abordagens juntos; depois cada um num lado da rua.</li></ul></div></div>
<div class="hr"></div>
<div class="eyebrow" style="margin-bottom:2mm">Neste guia</div>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0 6mm;font-size:8.2pt">{{SUMARIO}}</div>''', sec="O plano")

# =============== 02 DADOS ===============
marca("Por que estes dois bairros")
c_dens = G.hbar([("Campinas", 155, "#00b894"), ("Pedro Ludovico", 103, "#f47230"), ("Parque Atheneu", 43, "#257de0")], largura=330, rot_w=96, barra_h=14, gap=12, vmax=175, ticks=[0, 50, 100, 150])
c_cnpj = G.hbar([("Campinas", 3531, "#00b894"), ("Pedro Ludovico", 2337, "#f47230"), ("Parque Atheneu", 887, "#257de0")], largura=222, rot_w=98, barra_h=12, gap=10, vmax=4400, fmt=lambda v: f"{v:,}".replace(",", "."))
c_mei = G.hbar([("Campinas", 71, "#00b894"), ("Pedro Ludovico", 49, "#f47230"), ("Parque Atheneu", 31, "#257de0")], largura=128, rot_w=0, barra_h=12, gap=10, vmax=95, fmt=lambda v: f"{v}%")

BAIRROS = [("Parque Atheneu", "—", "887", "31%", "18%", "Tarde e noite deste sábado: perto de casa e aberto à tarde.", "#257de0"),
           ("Setor Pedro Ludovico", "6,5 km", "2.337", "49%", "18%", "Manhã deste sábado: negócios estabelecidos nas avenidas.", "#f47230"),
           ("Setor Campinas", "12,7 km", "3.531", "71%", "13%", "O mais denso. Próximo sábado, depois de medir a conversão.", "#00b894"),
           ("Setor Norte Ferroviário (44)", "11,6 km", "2.880", "58%", "12%", "Janeiro ou fevereiro, com oferta própria para o atacado.", "#a7a398"),
           ("Jardim Goiás", "6,2 km", "2.805", "70%", "17%", "Prédios comerciais e shopping: ruim para porta a porta.", "#a7a398"),
           ("Jardim Novo Mundo", "7,8 km", "2.273", "33%", "20%", "Muito MEI e espalhado, como o Parque Atheneu.", "#a7a398")]
t_bairros = ('<table class="t bairros"><tr><th>Bairro</th><th class="n">Distância</th><th class="n">Negócios locais</th><th class="n">Não MEI</th><th class="n">Abertos desde dez/25</th><th>Veredito</th></tr>'
             + "".join(f'<tr><td><i class="dot" style="background:{c}"></i>{E(b)}</td><td class="n">{d}</td><td class="n">{n}</td><td class="n">{m}</td><td class="n">{ab}</td><td>{E(v)}</td></tr>'
                       for b, d, n, m, ab, v, c in BAIRROS) + "</table>")
sa, sp = ST["atheneu"]["independentes_20mais"], ST["pedro"]["independentes_20mais"]
ordem = [("fecha até 14h", "Fecham até as 14h", "#f47230", "#ffffff"), ("aberto à tarde", "Abertos à tarde", "#257de0", "#ffffff"),
         ("abre só a partir das 16h", "Só abrem no fim da tarde", "#ee7fac", "#ffffff"), ("fechado no sábado", "Fechados no sábado", "#a7a398", "#ffffff"),
         ("sem horário lido", "Horário não informado", "#d9d5cb", "#1a1a1a")]
c_sab = G.segmentada([("Pedro Ludovico", f"{sp['n']} comércios", [sp["sabado"].get(k, 0) for k, *_ in ordem]),
                      ("Parque Atheneu", f"{sa['n']} comércios", [sa["sabado"].get(k, 0) for k, *_ in ordem])],
                     [(n, c, tc) for _, n, c, tc in ordem], largura=680, rot_w=112)
c_lac = G.agrupado(["Sem site nem Instagram\nno perfil do Google", "Instagram não aparece\nno perfil", "Perfil sem dono\n(“Reivindicar esta empresa”)"],
                   [("Pedro Ludovico", "#f47230", [sp["sem_nenhum_link_pct"], 100 - sp["instagram_no_google_pct"], sp["nao_reivindicado_pct"]]),
                    ("Parque Atheneu", "#257de0", [sa["sem_nenhum_link_pct"], 100 - sa["instagram_no_google_pct"], sa["nao_reivindicado_pct"]])],
                   largura=400, rot_w=150, barra_h=11, vmax=100)
pagina(f'''<div class="eyebrow ac">02 · Onde ir</div>
<h2 class="mid" style="margin:3mm 0 5mm;max-width:170mm">O Pedro Ludovico tem mais comércio com clientela. <em>O Parque Atheneu fica aberto à tarde.</em></h2>
<div class="grid2" style="grid-template-columns:1fr 1.05fr;gap:9mm">
<div><div class="chart-t">Comércios com 20 ou mais avaliações no Google</div><div class="chart-s">a até 600 m do centro de cada área · coleta própria, 3/12/2026</div>{c_dens}
<p class="small" style="margin-top:2mm">Campinas é o mais denso, mas fica a 12,7 km de casa. Fica para um próximo sábado, depois de medir a conversão destes dois bairros.</p></div>
<div><div class="chart-t">Negócios locais ativos no bairro inteiro</div><div class="chart-s">Receita Federal, nov/2026 · total e parcela que não é MEI</div>
<div style="display:flex;gap:4mm;align-items:flex-start"><div><div class="mini-h" style="padding-left:98px">Negócios ativos</div>{c_cnpj}</div><div><div class="mini-h">Não são MEI</div>{c_mei}</div></div>
<p class="small" style="margin-top:2mm">Quem não é MEI tende a ter funcionário, mais faturamento e mais orçamento para marketing. No Parque Atheneu, 69% são MEI, muitos com endereço em casa.</p></div></div>
<div class="hr" style="margin:5mm 0"></div>
<div class="chart-t">Horário de sábado dos comércios independentes com 20+ avaliações</div><div class="chart-s">Por isso a manhã vai para o Pedro Ludovico e a tarde para o Parque Atheneu</div>
{c_sab}{G.legenda([(n, c) for _, n, c, _ in ordem])}
<div class="hr" style="margin:5mm 0"></div>
<div class="grid2" style="grid-template-columns:1.15fr .85fr;gap:8mm">
<div><div class="chart-t">Lacunas visíveis no perfil do Google</div><div class="chart-s">% dos comércios independentes com 20+ avaliações</div>{c_lac}
{G.legenda([("Pedro Ludovico", "#f47230"), ("Parque Atheneu", "#257de0")])}</div>
<div style="padding-top:1mm"><div class="eyebrow" style="margin-bottom:2.5mm">Leitura</div><ul class="dots small" style="color:var(--ink)">
<li>As lacunas são quase iguais nos dois bairros: <b>cerca de 45% sem nenhum link</b> no perfil do Google.</li>
<li>A diferença está na quantidade de comércio com clientela por quarteirão (mediana de {sp['mediana_avaliacoes']} avaliações no Pedro Ludovico contra {sa['mediana_avaliacoes']} no Parque Atheneu) e no horário.</li>
<li>No Pedro Ludovico, {round(100 * sp['sabado'].get('fecha até 14h', 0) / sp['n'])}% fecham até as 14h. No Parque Atheneu, {round(100 * sa['sabado'].get('aberto à tarde', 0) / sa['n'])}% ficam abertos à tarde.</li></ul></div></div>
<div class="hr" style="margin:5mm 0 3.5mm"></div>
<div style="display:flex;justify-content:space-between;align-items:baseline"><div class="chart-t">Seis bairros comparados</div><div class="chart-s" style="margin:0">Receita Federal, nov/2026 · distância em linha reta a partir do Parque Atheneu</div></div>
{t_bairros}
<div class="src" style="position:absolute;bottom:0">Fontes: coleta própria no Google Maps (visão pública, 3/12/2026: 20 buscas por área e perfil aberto de cada comércio com 8+ avaliações); base de CNPJ da Receita Federal (nov/2026), com MEI pelo arquivo do Simples. Redes e franquias ficaram fora.</div>''', sec="Onde ir")

# =============== 03 A 44 E VOLUME ===============
marca("A 44, volume e qualidade")
c_vend = G.hbar([("Só 15 escolhidos", 0.6, "#c9c4b8"), ("100 sem filtro", 0.5, "#c9c4b8"), ("15 A + 35 B", 1.1, "#1a1a1a")], largura=330, rot_w=104, barra_h=14, gap=12, vmax=1.35, fmt=lambda v: nf(v), ticks=[0, 0.5, 1.0])
fun = [("Abordagens", 50), ("Falam com quem decide", 23), ("Aceitam o diagnóstico", 7.5), ("Conversa marcada", 3.7), ("Vendas", 1.1)]
c_fun = G.hbar([(n, v, "#1a1a1a") for n, v in fun], largura=340, rot_w=142, barra_h=13, gap=9, vmax=58, fmt=lambda v: nf(v) if v % 1 else f"{int(v)}")
pagina(f'''<div class="grid2" style="grid-template-columns:.92fr 1.08fr;gap:10mm;height:100%">
<div class="darkp" style="padding:7mm 6.5mm;position:relative">
<div class="eyebrow" style="color:#9d998f">03 · E a Região da 44?</div>
<h2 class="big" style="margin:3mm 0 6mm;color:#f6f3ec">Não neste<br><em>sábado.</em></h2>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">1 milhão</div><div class="l">de compradores esperados na 44 até o fim do ano, com cerca de R$ 1 bilhão em vendas. Quem está no box está vendendo.</div></div>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">50%</div><div class="l">do atacado da região já passa pelo WhatsApp e 5% por marketplaces. A associação prepara um marketplace próprio. Oferta genérica de Instagram não impressiona.</div></div>
<div class="stat" style="margin-bottom:6mm"><div class="v" style="font-size:30pt">8h–18h</div><div class="l">aos sábados, e desde 29/11 também aos domingos: dezembro inteiro é pico, e lojista atendendo cliente não para para conversar.</div></div>
<div class="stat" style="margin-bottom:7mm"><div class="v" style="font-size:30pt">13–15 mil</div><div class="l">lojas em cerca de 100 galerias e shoppings. A base de CNPJ mostra só 2.880 negócios no bairro: muitos boxes estão registrados em outro endereço.</div></div>
<div class="eyebrow" style="color:#9d998f;margin-bottom:2mm">Quando ir</div>
<p style="font-size:9pt;color:#e6e2d9">Janeiro ou fevereiro, de terça a quinta à tarde, com uma oferta própria: <b style="color:#fff">atendente com IA no WhatsApp do atacado</b> (catálogo, pedido mínimo, frete, status do pedido) e reativação da lista de revendedoras. Confirmem antes, na administração de cada galeria, se é permitido abordar lojistas.</p>
<div class="src" style="color:#8d897f;position:absolute;left:6.5mm;right:6.5mm;bottom:6mm">Diário de Aparecida (19/11/2026); Portal 6 (mai/2026 e ago/2026). A regra das galerias não foi verificada.</div></div>
<div>
<div class="eyebrow ac">04 · Volume ou qualidade</div>
<h2 class="big" style="margin:3mm 0 4mm">Volume<br><em>com filtro.</em></h2>
<p style="font-size:9.6pt">Comecem pelos alvos A de cada rota e abordem os B no caminho. O híbrido mantém os alvos de maior chance e soma volume barato no trajeto; volume puro gasta tempo com quem não decide ou não pode pagar.</p>
<div class="chart-t" style="margin-top:5mm">Vendas esperadas por sábado, por estratégia</div><div class="chart-s">modelo de planejamento · fechamento suposto de 30% das conversas (25% sem filtro)</div>{c_vend}
<div class="chart-t" style="margin-top:5mm">O funil do híbrido</div><div class="chart-s">15 A (60% falam com o dono, 45% aceitam o diagnóstico) + 35 B (40% e 25%)</div>{c_fun}
<div class="panel" style="margin-top:5mm;padding:4mm 4.5mm"><div class="stat"><div class="v" style="font-size:22pt">7×</div><div class="l" style="color:var(--ink)">mais chance de qualificar o interessado para quem respondeu em até 1 hora, num estudo com 2.241 empresas. A alavanca que mais pesa: <b>mandar o diagnóstico no mesmo dia</b>.</div></div></div>
<div class="eyebrow" style="margin:5mm 0 1.5mm">Referências de mercado (fracas, mas apontam o mesmo)</div>
<table class="t bench">
<tr><td class="bn">2–5%</td><td>das abordagens porta a porta viram venda, segundo blogs de empresas do setor (LeadScout).</td></tr>
<tr><td class="bn">8%</td><td>em venda B2B, citado por um agregador sem fonte primária (WorldMetrics).</td></tr>
<tr><td class="bn">2–3</td><td>clientes a cada 20 a 30 conversas, segundo um blog de agência (Ultralize).</td></tr></table>
<p class="small" style="margin-top:2mm;color:var(--ink)">O modelo deste guia (1,1 venda em 50 abordagens, 2,2%) fica no piso dessas referências: é uma meta prudente.</p>
<div class="src">Percentuais do modelo são hipóteses, não dados: troquem pelos números reais depois do primeiro sábado. Estudo: Oldroyd e outros, Harvard Business Review, 2011.</div>
</div></div>''', sec="A 44 · volume e qualidade")

# =============== 05 GOIÁS ===============
marca("O que o dono sente em Goiás")
seb = [("Faturamento caiu\n(jul/26 contra jul/25)", 56, 46), ("Maior dificuldade:\nfalta de clientes", 30, 30), ("Não fazem nenhuma\natividade de marketing", 29, 25),
       ("Fazem anúncio\npago online", 13, 14), ("Usam IA no marketing\nregularmente", 30, 27), ("Planejam usar IA\nem breve", 30, 30)]
c_seb = G.agrupado([q for q, _, _ in seb], [("Goiás", "#1a1a1a", [g for _, g, _ in seb]), ("Brasil", "#c9c4b8", [b for _, _, b in seb])], largura=430, rot_w=150, barra_h=12, gap_grp=13, vmax=70)
pagina(f'''<div class="eyebrow ac">05 · O que o dono sente</div>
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

# =============== 06 OFERTA ===============
marca("O que oferecer e quanto cobrar")
degraus = [("Isca", "Grátis", "Diagnóstico de 1 página com 3 ajustes, mandado no mesmo dia pelo WhatsApp.", "É o que se vende no sábado.", 58),
           ("Entrada", "R$ 250–450", "“Google e WhatsApp em ordem”: perfil assumido e completo, fotos, horários, links do WhatsApp e do Instagram, cardápio ou catálogo, QR code de avaliação no balcão e resposta fora do horário.", "Pagamento único.", 74),
           ("Mensal 1", "R$ 300–500/mês", "Atendente com IA no WhatsApp: responde preço, horário e agenda na hora, faz follow-up de orçamento e pede avaliação depois do atendimento.", "Mais a ferramenta: BotConversa ≈ R$ 199/mês no plano anual; Blip Go R$ 389/mês (Quasa).", 90),
           ("Mensal 2", "R$ 800–1.500/mês", "Redes sociais e anúncio local num raio de 2 a 3 km.", "Mais a verba de anúncio. Social media iniciante: R$ 800–1.500 por cliente; gestor de tráfego iniciante: R$ 500–1.500.", 106)]
esc_html = "".join(f'''<div class="step" style="height:{hgt}mm"><div class="eyebrow">{n:02d} · {E(t)}</div><div class="p">{E(p)}</div><div class="d">{E(d)}</div><div class="r">{E(r)}</div></div>'''
                   for n, (t, p, d, r, hgt) in enumerate(degraus, 1))
pagina(f'''<div class="eyebrow ac">06 · O que oferecer</div>
<h2 class="big" style="margin:3mm 0 4mm">Comece pelo que<br><em>não exige anúncio.</em></h2>
<p class="lead">Uma escada: o diagnóstico grátis abre a porta, a entrada barata prova o trabalho, e o mensal vem quando o dono vê cliente chegando. No sábado, falem de <b>uma</b> oferta só: “Google e WhatsApp em ordem”.</p>
<div class="steps" style="margin-top:7mm">{esc_html}</div>
<div class="grid2" style="margin-top:8mm">
<div class="panel"><div class="eyebrow" style="margin-bottom:2.5mm">Modelo do diagnóstico de 1 página</div><ol class="num" style="font-size:8.6pt">
<li><b>Como o cliente vê vocês hoje:</b> print do perfil no Maps e a posição na busca “[categoria] perto de mim”.</li>
<li><b>Três ajustes, em ordem de impacto:</b> por exemplo, assumir o perfil, pôr o link do WhatsApp e do Instagram, pedir avaliação com QR code no balcão.</li>
<li><b>O que muda para o cliente:</b> uma frase por ajuste, com o número que importa (avaliações, mensagens, pedidos).</li>
<li><b>Próximo passo:</b> 15 minutos na terça ou quarta, no próprio negócio.</li></ol></div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">Preço de lançamento</div>
<p style="font-size:9.2pt">Para os três primeiros clientes, um preço menor em troca de <b>depoimento</b> e de poder mostrar o <b>antes e depois</b>. É o que mais ajuda a vender para o quarto.</p>
<div class="eyebrow" style="margin:4mm 0 2.5mm">O que não prometer</div>
<ul class="dots small" style="color:var(--ink)"><li>Número de clientes ou de vendas.</li><li>Primeira posição no Google.</li><li>Resultado de anúncio antes de testar a verba.</li></ul></div></div>
<div class="src" style="position:absolute;bottom:0">Preços sugeridos a partir de referências de mercado: Quasa (BotConversa e Blip Go), Jamile Fernandes (social media), André Rocha (tráfego pago, 2026). Ajustem depois das primeiras propostas.</div>''', sec="O que oferecer")

# =============== 07 ROTEIRO ===============
DIC_L = [("Inteligência artificial", "Uma atendente no WhatsApp que responde na hora, até de madrugada."),
         ("Tráfego pago", "Anúncio para quem está a 3 km daqui."),
         ("SEO local, Google Meu Negócio", "Aparecer quando alguém procura “[categoria] perto de mim”."),
         ("Lead", "Quem pediu preço e ainda não voltou."),
         ("Automação", "Mensagem que sai sozinha: lembrete, confirmação, pedido de avaliação."),
         ("Funil de vendas", "De cada dez que perguntam, quantos compram."),
         ("CRM", "A lista dos clientes, com a data da última visita.")]
DIC = "".join(f'<tr><td class="de">{E(a)}</td><td>{E(b)}</td></tr>' for a, b in DIC_L)

marca("Roteiro de abordagem")
pagina(f'''<div class="eyebrow ac">07 · Como abordar</div>
<h2 class="big" style="margin:3mm 0 6mm">Trinta segundos, dois minutos,<br><em>um próximo passo.</em></h2>
<div style="display:grid;grid-template-columns:30mm 1fr;gap:6mm 6mm">
<div><div class="secnum" style="font-size:38pt">1</div><div class="eyebrow" style="margin-top:2mm">Abertura<br>30 segundos</div></div>
<div class="script">“Oi, tudo bem? Sou o <span class="fill">[nome]</span>, a gente é aqui da região e ajuda comércio do bairro a receber mais clientes pelo Google e pelo WhatsApp. Antes de entrar eu olhei o perfil de vocês: vocês têm <span class="fill">[nota 4,8 e 300 avaliações]</span>, mas <span class="fill">[o perfil está sem dono / não tem link para o WhatsApp]</span>. Quem cuida disso aqui? Posso te mostrar em dois minutos no celular?”
<div class="note" style="margin-top:2mm;font-family:var(--sans)">Cada ficha traz a frase pronta com os números daquele lugar.</div></div>
<div><div class="secnum" style="font-size:38pt">2</div><div class="eyebrow" style="margin-top:2mm">Mostrar<br>2 minutos</div></div>
<div style="font-size:9.6pt"><p>No celular, o perfil deles no Maps ao lado do concorrente mais próximo, e o que o cliente vê quando procura <b>“[categoria] perto de mim”</b> parado na porta. Apontem uma lacuna só: a mais visível.</p></div>
<div><div class="secnum" style="font-size:38pt">3</div><div class="eyebrow" style="margin-top:2mm">Qualificar</div></div>
<div><ul class="dots" style="font-size:9.6pt"><li>“Hoje, de onde vêm os clientes novos?”</li><li>“Quem responde o WhatsApp? E à noite, ou no domingo?”</li><li>“Já pagaram anúncio? Como foi?”</li><li>“Se viessem mais dez clientes por semana, vocês dariam conta?”</li></ul></div>
<div><div class="secnum" style="font-size:38pt">4</div><div class="eyebrow" style="margin-top:2mm">Fechar o<br>próximo passo</div></div>
<div class="script">“Faço um diagnóstico de uma página com três ajustes e te mando hoje à noite no WhatsApp, sem custo. Qual é o seu número? Se fizer sentido, conversamos 15 minutos na terça.”</div>
</div>
<div class="hr" style="margin:6mm 0 4.5mm"></div>
<div class="grid3">
<div><div class="eyebrow" style="margin-bottom:2mm">Em dupla</div><p class="small" style="color:var(--ink)">Nas cinco primeiras abordagens, um fala e o outro observa. Depois se dividem pela mesma avenida, um de cada lado, e se encontram às 10h30 para ajustar o discurso.</p></div>
<div><div class="eyebrow" style="margin-bottom:2mm">Anotem na hora</div><p class="small" style="color:var(--ink)">Nome de quem decide, interesse de 0 a 2, objeção principal e se deu o WhatsApp. Trinta segundos depois de cada visita, antes da próxima.</p></div>
<div><div class="eyebrow" style="margin-bottom:2mm">Não façam</div><p class="small" style="color:var(--ink)">Falar de “IA” antes de falar de cliente; deixar panfleto no lugar da conversa; mandar mensagem em massa para números tirados da internet.</p></div></div>
<div class="panel" style="margin-top:6mm;padding:4.5mm 5.5mm 3.5mm">
<div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:2mm"><div class="eyebrow">Fale a língua do dono</div><div class="note">o dono compra o resultado, não o nome da técnica</div></div>
<table class="t dic"><tr><th style="width:52mm">Em vez de</th><th>Diga</th></tr>{DIC}</table></div>''', sec="Como abordar")

# =============== 08 OBJEÇÕES ===============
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
pagina(f'''<div class="eyebrow ac">08 · Objeções</div>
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

# =============== 09 SEGMENTOS ===============
marca("Ângulos por segmento")
cont = {}
for a in AREA:
    for it in D[a]["itens"]:
        cont.setdefault(it["seg"], {"pedro": 0, "atheneu": 0})[a] += 1
segs = sorted([k for k in cont if k != "outro"], key=lambda k: -(cont[k]["pedro"] + cont[k]["atheneu"]))


def seg_card(k):
    s = SEG[k]; c = cont[k]
    partes = []
    if c["pedro"]:
        partes.append(f'{c["pedro"]} no Pedro Ludovico')
    if c["atheneu"]:
        partes.append(f'{c["atheneu"]} no Parque Atheneu')
    return f'''<div class="seg"><h3>{E(s["rotulo"])}</h3><div class="cnt">{" · ".join(partes)}</div><dl>
<dt>Gancho</dt><dd>{E(s["gancho"])}</dd><dt>Mostrar</dt><dd>{E(s["mostrar"])}</dd><dt>Oferta</dt><dd>{E(s["oferta"])}</dd><dt>Pergunte</dt><dd>{E(s["pergunta"])}</dd></dl></div>'''


metade = (len(segs) + 1) // 2
pagina(f'''<div class="eyebrow ac">09 · Ângulos por segmento</div>
<h2 class="big" style="margin:3mm 0 6mm">Cada segmento tem<br><em>uma dor diferente em dezembro.</em></h2>
<div class="grid2" style="gap:6mm 9mm">{"".join(seg_card(k) for k in segs[:6])}</div>''', sec="Ângulos por segmento")
pagina(f'''<div class="grid2" style="gap:6mm 9mm">{"".join(seg_card(k) for k in segs[6:])}</div>''', sec="Ângulos por segmento")


# =============== ROTAS E FICHAS ===============
def itin(area):
    rows = []
    for it in ROTA[area]:
        cls = it["classe"]
        rows.append(f'<div class="r"><span class="pin {cls}">{it["seq"]}</span><span class="t">{it["eta"]}</span>'
                    f'<span class="nm">{E(it["nome"])}</span><span class="d">{("+" + str(it["dist_ant_m"]) + " m") if it["dist_ant_m"] else "início"}</span></div>')
    return '<div class="itin">' + "".join(rows) + "</div>"


def p_mapa(area, num, titulo_h2):
    a = AREA[area]
    rota = ROTA[area]
    nA = sum(1 for i in rota if i["classe"] == "A")
    marca(f"{a['turno']}: {a['nome']}")
    stats = [(str(len(rota)), f"paradas · {nA} A e {len(rota) - nA} B"), (f"{nf(D[area]['dist_km'])} km", "a pé, pelas ruas"),
             (f"{rota[0]['eta']}", f"início · fim ≈ {D[area]['fim']}")]
    st_html = "".join(f'<div class="mst"><div class="v">{v}</div><div class="l">{G.esc(l)}</div></div>' for v, l in stats)
    pagina(f'''<div style="{ac_style(area)}">
<div style="display:flex;justify-content:space-between;align-items:flex-end;gap:6mm">
<div style="max-width:112mm"><div class="eyebrow ac">{num} · {a['turno']} · {E(a['nome'])} e arredores</div>
<h2 class="mid" style="margin:2.5mm 0 0">{titulo_h2}</h2></div>
<div class="msts">{st_html}</div></div>
<div class="mapbox" style="margin-top:4mm">{mapa_rota(area, h=520)}<div class="attr">Mapa: © colaboradores do OpenStreetMap</div></div>
<div class="mleg">
<span><span class="pin A">1</span>alvo A</span>
<span><span class="pin B">2</span>alvo B no caminho</span>
<span><svg width="12" height="12"><circle cx="6" cy="6" r="3.4" fill="#fff" stroke="#9e998e" stroke-width="1.3"/></svg>reserva (página {{P_RES_{area.upper()}}})</span>
<span style="margin-left:auto">Chegada prevista com 7 min por A, 4 min por B e 4,5 km/h a pé.</span></div>
{itin(area)}</div>''', sec=f"{a['turno']} · {a['curto']}", cor=a["ac"], acd=a["acd"])


def p_fichas(area):
    a = AREA[area]
    disp, gap = 268.5, 6.2
    pg, usado = [], 0.0
    paginas_f = []
    for it in ROTA[area]:
        h = ALT[f"{area}-{it['rank']}"]
        extra = h + (gap if pg else 0)
        if pg and usado + extra > disp:
            paginas_f.append(pg); pg, usado = [], 0.0; extra = h
        pg.append(it); usado += extra
    if pg:
        paginas_f.append(pg)
    for pgi in paginas_f:
        corpo = "".join(ficha_A(i, area) if i["classe"] == "A" else ficha_B(i, area) for i in pgi)
        faixa = f"Paradas {pgi[0]['seq']:02d}–{pgi[-1]['seq']:02d}" if len(pgi) > 1 else f"Parada {pgi[0]['seq']:02d}"
        pagina(f'<div class="cards" style="{ac_style(area)}">{corpo}</div>', sec=f"{a['turno']} · {a['curto']} · {faixa}", cor=a["ac"], acd=a["acd"], cls="fichas")


def p_mini(lista, titulo, sub, sec, cor, chave=None):
    disp, gap, cab_h = 264.0, 3.2, 34.0
    grupos, pg, usado = [], [], 0.0
    # duas colunas: cada linha da grade = maior altura do par
    linhas = [lista[i:i + 2] for i in range(0, len(lista), 2)]
    for par in linhas:
        h = max(ALT[f"{i['area']}-{i['rank']}"] for i in par)
        lim = disp - (cab_h if not grupos else 0)
        extra = h + (gap if pg else 0)
        if pg and usado + extra > lim:
            grupos.append(pg); pg, usado = [], 0.0; extra = h
        pg.extend(par); usado += extra
    if pg:
        grupos.append(pg)
    for k, g in enumerate(grupos):
        cab = f'<div class="eyebrow ac">{titulo}</div><h2 class="mid" style="margin:2.5mm 0 1.5mm">{sub}</h2>' if k == 0 else ""
        if k == 0 and chave:
            marca(chave)
        corpo = "".join(f'<div style="{ac_style(i["area"])}">{mini(i)}</div>' for i in g)
        pagina(f'{cab}<div class="mini" style="margin-top:{4 if k == 0 else 0}mm">{corpo}</div>', sec=sec, cor=cor)


p_mapa("pedro", "10", "Rota da manhã: comece pelos que <em>fecham ao meio-dia.</em>")
p_fichas("pedro")
P_RES_PEDRO = len(PAGES) + 1
p_mini(RES["pedro"], "Reserva · Pedro Ludovico", "Se sobrar tempo, ou para a próxima visita: <em>em ordem de parada.</em>", "Manhã · reserva", "var(--orange)", chave="Reserva do Pedro Ludovico")
p_mapa("atheneu", "11", "Rota da tarde: dia até as 17h30, <em>noite na abertura.</em>")
p_fichas("atheneu")
P_RES_ATHENEU = len(PAGES) + 1
p_mini(RES["atheneu"], "Reserva · Parque Atheneu", "Perto da rota, se sobrar tempo: <em>em ordem de parada.</em>", "Tarde · reserva", "var(--blue)", chave="Reserva do Parque Atheneu")
p_mini(sorted(FORA, key=lambda i: (i["area"] != "atheneu", -i["score"])), "Para outro dia", "Bons alvos fora do horário deste sábado: <em>fecham cedo ou abrem à noite.</em>", "Para outro dia", "var(--ink)", chave="Para outro dia")

# =============== 12 DEPOIS ===============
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
pagina(f'''<div class="eyebrow ac">12 · Depois do sábado</div>
<h2 class="big" style="margin:3mm 0 4mm">A venda vem em uma a três semanas,<br><em>não no sábado.</em></h2>
<p class="lead">Quem decide a venda é o número de conversas com o dono e o acompanhamento nos dias seguintes. Respondam rápido e no mesmo canal.</p>
<div class="cad" style="margin-top:6mm">{"".join(f'<div class="d"><div class="dot"></div><div class="w">{E(w)}</div><div class="t">{E(t)}</div><div class="x">{E(x)}</div></div>' for w, t, x in cad)}</div>
<div class="panel" style="margin-top:7mm;padding:4mm 5mm"><p class="small" style="color:var(--ink);margin:0"><b>Não mandem mensagem em massa</b> para números tirados da internet ou da base de CNPJ: 78% das pessoas já receberam mensagem de empresa a quem não deram o número, metade nem lê e 17% bloqueiam (Opinion Box, via Consumidor Moderno). O WhatsApp também pode banir o número.</p></div>
<div style="margin-top:7mm;display:flex;justify-content:space-between;align-items:baseline"><div class="eyebrow">Planilha de campo · imprimam ou copiem as colunas</div><div class="note">Interesse: 0 = não, 1 = talvez, 2 = quer o diagnóstico</div></div>
<div style="margin-top:2.5mm">{sheet}</div>
<p class="small" style="margin-top:4mm">Depois de dois sábados, comparem as taxas por área e por segmento (abordagem → dono → WhatsApp → reunião → venda) e concentrem o esforço no que converte.</p>''', sec="Depois do sábado")

# =============== 13 MÉTODO E FONTES ===============
marca("Método, fontes e limites")
fontes = [("Base de CNPJ, dados abertos (nov/2026)", "Receita Federal", "https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9"),
          ("Pulso dos Pequenos Negócios, 13ª edição (UF)", "Sebrae, set/2026", "https://datasebrae.com.br/wp-content/uploads/2026/09/Pulso-dos-Peq-Neg-13-ed_UF.pdf"),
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
pagina(f'''<div class="eyebrow ac">13 · Método, fontes e limites</div>
<h2 class="mid" style="margin:3mm 0 5mm">Como a lista foi feita</h2>
<div class="grid2" style="gap:9mm">
<div style="font-size:8.6pt">
<p><b>1. Onde há comércio.</b> Contamos os estabelecimentos ativos de Goiânia e Aparecida na base de CNPJ da Receita (nov/2026), em 16 segmentos de comércio e serviço local, por bairro, e separamos os MEI pelo arquivo do Simples.</p>
<p><b>2. Quem tem clientela.</b> No Google Maps (visão pública, sem login), fizemos as mesmas 20 buscas em cada área e abrimos o perfil de cada comércio com 8 ou mais avaliações: site, Instagram, horários e se o perfil tem dono.</p>
<p><b>3. A nota de cada alvo.</b> Clientela (avaliações até 400, mais nota 4,5 ou maior; negócio com mais de 1.500 avaliações perde pontos, porque costuma ter equipe ou agência) + lacunas (perfil sem dono, nenhum link, Instagram fora do perfil) + segmento (clínica, estética, ótica e academia valem mais). Redes, franquias e órgãos públicos ficaram fora, assim como quem fecha no sábado. Os 15 primeiros de cada área são A; os 35 seguintes, B.</p>
<p><b>4. A rota.</b> Distâncias a pé pelas ruas do OpenStreetMap; a ordem das paradas respeita o horário de sábado de cada lugar. Os B entram na rota quando o desvio é pequeno e cabem no horário; os outros ficam na reserva.</p>
<p><b>5. Receita Federal.</b> A data de abertura aparece quando o nome fantasia e o CEP (ou o número) do CNPJ batem com o perfil do Google.</p>
<p><b>6. Fotos.</b> Foto principal e fachada (Street View) de cada perfil público no Google Maps, para reconhecer o lugar na rua.</p>
</div>
<div><div class="eyebrow" style="margin-bottom:2.5mm">O que ficou em aberto</div><ul class="dots small" style="color:var(--ink)">
<li>Horários vêm do Google e podem estar desatualizados; onde não havia horário, a rota supõe comércio aberto das 8h às 17h30 (e das 18h em diante para lanchonetes da noite).</li>
<li>O Google Maps público limita cada busca a cerca de 60 resultados e subestima as áreas mais densas.</li>
<li>Endereço de CNPJ é endereço fiscal: MEI costuma registrar a casa.</li>
<li>Não há dado bom de conversão de prospecção presencial no Brasil: o funil da página {{P_44}} é hipótese.</li>
<li>A amostra do Sebrae em Goiás tem 299 respostas, sem margem de erro divulgada.</li>
<li>Não confirmamos se as galerias da 44 permitem abordar lojistas.</li></ul>
<div class="eyebrow" style="margin:5mm 0 2.5mm">Privacidade</div>
<p class="small" style="color:var(--ink)">O guia usa só informação pública de empresas. Telefones ficaram de fora de propósito: o contato vem da conversa, com permissão do dono.</p></div></div>
<div class="hr"></div>
<div class="eyebrow" style="margin-bottom:2.5mm">Fontes</div>
<ol class="num" style="columns:2;column-gap:9mm;font-size:7.6pt">{f_html}</ol>
<p class="note" style="margin-top:3mm">Consultas em 3 e 4/12/2026. Mapas: © colaboradores do OpenStreetMap (ODbL). Fotos: perfis públicos no Google Maps.</p>''', sec="Método e fontes")

# =============== sumário e referências de página ===============
P_OFERTA = TL["O que oferecer e quanto cobrar"]
P_ROTEIRO = TL["Roteiro de abordagem"]
P_44 = TL["A 44, volume e qualidade"]
sumario = "".join(f'<div style="display:flex;justify-content:space-between;border-bottom:.5pt solid var(--rule);padding:1.2mm 0"><span>{E(k)}</span><span style="font-family:var(--mono);font-size:7.4pt;color:var(--ink3)">{v:02d}</span></div>'
                  for k, v in TL.items())
for p in PAGES:
    p["html"] = (p["html"].replace("{SUMARIO}", sumario).replace("{P_OFERTA}", str(P_OFERTA)).replace("{P_DEPOIS}", str(P_DEPOIS))
                 .replace("{P_ROTEIRO}", str(P_ROTEIRO)).replace("{P_RES_PEDRO}", str(P_RES_PEDRO)).replace("{P_RES_ATHENEU}", str(P_RES_ATHENEU))
                 .replace("{P_44}", str(P_44)))
