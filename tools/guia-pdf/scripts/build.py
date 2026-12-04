#!/usr/bin/env python3
"""Monta o HTML do guia de campo. Uso:
  python3 -I build.py measure   -> out/medir.html (todas as fichas para medir altura)
  python3 -I build.py final     -> out/guia.html (paginado com out/alturas.json)"""
import html, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segno
from PIL import Image
import graficos as G
import mapas as MP

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # .../pdf
SCR = os.path.dirname(BASE)                                              # scratchpad
OUT = os.path.join(BASE, "out")
modo = sys.argv[1]
D = json.load(open(f"{BASE}/data/doc.json"))
SEG = D["segmentos"]
OSM = json.load(open(f"{BASE}/osm/osm.json"))
WAYS = [e for e in OSM["elements"] if e["type"] == "way"]
ST = {"atheneu": json.load(open(f"{SCR}/alvos_atheneu_stats.json")), "pedro": json.load(open(f"{SCR}/alvos_pedro_stats.json"))}
E = html.escape
AREA = {
    "pedro": dict(nome="Setor Pedro Ludovico", curto="Pedro Ludovico", turno="Manhã", ac="var(--orange)", acd="var(--orange-d)", acl="var(--orange-l)", hexa="#f47230"),
    "atheneu": dict(nome="Parque Atheneu", curto="Parque Atheneu", turno="Tarde e noite", ac="var(--blue)", acd="var(--blue-d)", acl="var(--blue-l)", hexa="#257de0"),
}
os.makedirs(f"{OUT}/img", exist_ok=True)


# ---------- imagens ----------
def recorte(src, nome, w, h, q=80):
    dst = f"{OUT}/img/{nome}"
    if not os.path.exists(dst):
        im = Image.open(src).convert("RGB")
        iw, ih = im.size
        s = max(w / iw, h / ih)
        im = im.resize((max(w, round(iw * s)), max(h, round(ih * s))), Image.LANCZOS)
        iw, ih = im.size
        l, t = (iw - w) // 2, (ih - h) // 2
        im.crop((l, t, l + w, t + h)).save(dst, quality=q, optimize=True, progressive=True)
    return "img/" + nome


# foto principal com rosto de pessoas, ou que mostra só um produto: usar a fachada (Street View) quando houver.
# Trechos de nome desses lugares, uma linha cada.
# A lista tem nomes de comércios, então mora na pasta de dados, fora do repositório.
_PF = f"{BASE}/data/prefere_fachada.txt"
PREFERE_FACHADA = tuple(l.strip() for l in open(_PF, encoding="utf-8") if l.strip()) if os.path.exists(_PF) else ()
# lugares sem foto utilizável (só foto de pessoas e nenhuma fachada): a ficha usa as iniciais
_SF = f"{BASE}/data/sem_foto.txt"
SEM_FOTO = tuple(l.strip() for l in open(_SF, encoding="utf-8") if l.strip()) if os.path.exists(_SF) else ()


def _abs(p):
    return p if p.startswith("/") else f"{SCR}/{p}"


def placeholder(nome, w, h, suf):
    from PIL import ImageDraw, ImageFont
    import hashlib
    dst = f"{OUT}/img/ph_{hashlib.sha1(nome.encode()).hexdigest()[:10]}_{suf}.jpg"
    if not os.path.exists(dst):
        im = Image.new("RGB", (w, h), (236, 232, 222))
        d = ImageDraw.Draw(im)
        ini = "".join(p[0] for p in re.findall(r"[A-Za-zÀ-ú]+", nome)[:2]).upper()
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", int(h * .36))
        tw = d.textlength(ini, font=f)
        d.text(((w - tw) / 2, h * .28), ini, fill=(150, 144, 132), font=f)
        im.save(dst, quality=85)
    return "img/" + os.path.basename(dst)


def troca(it):
    """(foto principal, foto lateral, rótulo da lateral)"""
    if any(p in it["nome"] for p in SEM_FOTO):
        return None, None, None
    if any(p in it["nome"] for p in PREFERE_FACHADA) and it.get("fachada"):
        return it["fachada"], it.get("img"), "Foto do perfil"
    if not it.get("img"):
        return it.get("fachada"), None, None
    return it["img"], it.get("fachada"), "Fachada"


def foto(it, w, h, suf):
    src = troca(it)[0]
    if not src:
        return placeholder(it["nome"], w, h, suf)
    src = _abs(src)
    return recorte(src, os.path.basename(src).split(".")[0] + f"_{suf}.jpg", w, h)


def fachada(it):
    src, rot = troca(it)[1], troca(it)[2]
    if not src:
        return None, None
    src = _abs(src)
    return recorte(src, os.path.basename(src).split(".")[0] + "_f.jpg", 360, 166), rot


# ---------- QR ----------
def qr(url, cor="#1a1a1a"):
    q = segno.make(url, error="l")
    m = [[bool(c) for c in row] for row in q.matrix]
    n = len(m)
    d = []
    for y, row in enumerate(m):
        x = 0
        while x < n:
            if row[x]:
                x0 = x
                while x < n and row[x]:
                    x += 1
                d.append(f"M{x0},{y}h{x - x0}v1h{x0 - x}z")
            else:
                x += 1
    return f'<svg viewBox="-1 -1 {n + 2} {n + 2}" shape-rendering="crispEdges"><rect x="-1" y="-1" width="{n + 2}" height="{n + 2}" fill="#fff"/><path d="{"".join(d)}" fill="{cor}"/></svg>'


# ---------- peças de texto ----------
LAC_CHIP = {"sem_dono": "Perfil sem dono", "sem_links": "Sem site nem Instagram", "sem_instagram": "Instagram fora do perfil",
            "sem_horario": "Sem horário no Google", "poucas_avaliacoes": "Poucas avaliações"}


def chips(it, mini=False):
    c = [f'<span class="chip gap">{E(LAC_CHIP[l["k"]])}</span>' for l in it["lacunas"]]
    if it.get("falta_telefone"):
        c.append('<span class="chip gap">Sem telefone no perfil</span>')
    if it["fecha_cedo"]:
        c.append('<span class="chip warn">Fecha cedo no sábado</span>')
    if it["noite"]:
        c.append('<span class="chip night">Abre à noite</span>')
    if it.get("cnpj") and it["cnpj"]["ano"] >= 2025:
        c.append(f'<span class="chip new">Aberto em {E(it["cnpj"]["inicio"])}</span>')
    if not c:
        c.append('<span class="chip">Sem lacuna óbvia no Google</span>')
    return '<div class="chips">' + "".join(c[: (3 if mini else 5)]) + "</div>"


def meta(it, cat=True):
    p = [f'<span class="star">★ {E(it["nota_txt"])}</span>', f'<span>{E(it["aval_txt"])} avaliações</span>']
    if cat:
        p.append(f'<span>{E(it["categoria"])}</span>')
    sab = "horário não está no Google" if it["sab"] == "não informado" else it["sab"]
    p.append(f'<span>Sáb. {E(sab)}</span>')
    return '<div class="c-meta">' + "".join(p) + "</div>"


def meters(it):
    mx = {"demanda": 3.5, "lacunas": 2.2, "segmento": 2.4}
    nomes = {"demanda": "Clientela", "lacunas": "Lacunas", "segmento": "Segmento"}
    s = []
    for k in ("demanda", "lacunas", "segmento"):
        v = max(0.0, it["pontos"][k])
        s.append(f'<span class="meter">{nomes[k]}<span class="tr"><i style="width:{min(100, 100 * v / mx[k]):.0f}%"></i></span></span>')
    return "".join(s)


def receita(it):
    c = it.get("cnpj")
    if not c:
        return ""
    return f'Receita Federal: aberto em {E(c["inicio"])}{" · MEI" if c["mei"] else ""}'


def rotulo_eb(it, area):
    p = [f'<span class="cls"><i></i>Alvo {it["classe"]}</span>']
    if it.get("eta"):
        p.append(f"<span>chegada ≈ {it['eta']}</span>")
    if it.get("dist_ant_m"):
        p.append(f"<span>+{it['dist_ant_m']} m a pé</span>")
    return '<div class="c-eb">' + "".join(p) + "</div>"


def nome_exib(it):
    """Nome como na fachada: sem a lista de palavras-chave entre parênteses que alguns perfis do Google acrescentam."""
    n = it["nome"]
    if len(n) > 36 and "(" in n:
        n = n.split("(")[0].strip(" -–")
    return n


def nota_txt(x):
    return f"{x:.1f}".replace(".", ",")


def corta(txt, n):
    if len(txt) <= n:
        return txt
    return txt[:n].rsplit(" ", 1)[0].rstrip(",;:.") + "…"


def topicos(it, n=2):
    t = " · ".join(f"{E(a)} ({b})" for a, b in it["topicos"][:n])
    return f'<span class="c-top3"><b>Mais citado nas avaliações:</b> {t}</span>' if t else ""


def ficha_A(it, area):
    sg = SEG[it["seg"]]
    fa, fa_rot = fachada(it)
    sub = f'<span class="c-subn">{E(it["sub"])}</span>' if it["sub"] else ""
    motivos = "".join(f"<li>{E(m)}</li>" for m in it["motivos"][:3])
    pq = f'<div class="c-pq"><b>Por que funciona.</b> {E(it["porque"])}</div>' if it.get("porque") else ""
    rf = receita(it)
    fach = f'<div class="c-fach"><img src="{fa}"><span>{fa_rot}</span></div>' if fa else ""
    return f'''<article class="card A" data-id="{it['area']}-{it['rank']}">
  <div class="c-top">
    <div class="c-media"><img class="c-foto" src="{foto(it, 480, 360, 'a')}"><div class="c-seq">{it['seq']:02d}</div></div>
    <div class="c-head">
      {rotulo_eb(it, area)}
      <h3 class="c-nome"><a href="{E(it['link'])}">{E(nome_exib(it))}</a></h3>{sub}
      {meta(it)}
      {chips(it)}
      <div class="c-end">{E(it['endereco'])}{(' · ' + rf) if rf else ''}</div>
    </div>
    <div class="c-side">{fach}<a class="c-qrrow" href="{E(it['link'])}">{qr(it['link'])}<span>Aponte a câmera: abre no Google Maps</span></a></div>
  </div>
  <div class="c-cols3">
    <div class="c-why"><div class="c-h4">Por que está na lista</div><ul>{motivos}</ul></div>
    <div class="c-open"><div class="c-h4">Abra assim</div><div class="q">“{E(it['gancho_frase'])}”</div>{pq}</div>
    <div class="c-how"><div class="c-h4">Diga e pergunte</div>
      <p><b>Gancho.</b> {E(sg['gancho_c'])}</p>
      <p><b>Oferta.</b> {E(sg['oferta'])}.</p>
      <p><b>Pergunte.</b> {E(sg['pergunta'])}</p>
    </div>
  </div>
  <div class="c-foot"><span class="c-h4" style="margin:0">Nota {nota_txt(it['score'])} · {it['pos_txt']}</span>{meters(it)}{topicos(it)}</div>
</article>'''


def ficha_B(it, area):
    sg = SEG[it["seg"]]
    m = it["motivos"][1] if len(it["motivos"]) > 1 else it["motivos"][0]
    rf = receita(it)
    return f'''<article class="card B" data-id="{it['area']}-{it['rank']}">
  <div class="c-media"><img class="c-foto" src="{foto(it, 300, 300, 'b')}"><div class="c-seq">{it['seq']:02d}</div></div>
  <div class="c-bb">
    <div>
      {rotulo_eb(it, area)}
      <h3 class="c-nome"><a href="{E(it['link'])}">{E(nome_exib(it))}</a></h3>
      {meta(it)}
      {chips(it, True)}
      <div class="c-end">{E(it['endereco'])}{(' · ' + rf) if rf else ''}</div>
    </div>
    <div class="c-bh">
      <div class="q">“{E(it['gancho_frase'])}”</div>
      <p><b>Por quê.</b> {E(m)}</p>
      <p><b>Oferta.</b> {E(sg['oferta'])}.</p>
    </div>
  </div>
  <a class="c-qr" href="{E(it['link'])}">{qr(it['link'])}<span>Maps</span></a>
</article>'''


def mini(it):
    if it["grupo"] == "reserva":
        pm = it["perto_m"]
        onde = f"Perto da parada {it['perto_de']:02d} · {pm} m" if pm < 1000 else f"A {pm / 1000:.1f} km da parada {it['perto_de']:02d}".replace(".", ",")
    else:
        onde = f"{AREA[it['area']]['curto']}: {it['motivo_fora']}"
    m = it["motivos"][1] if len(it["motivos"]) > 1 else it["motivos"][0]
    return f'''<div class="m" data-id="{it['area']}-{it['rank']}"><img src="{foto(it, 220, 220, 'm')}">
  <div><div class="eyebrow" style="font-size:5.8pt">Alvo {it['classe']} · {E(SEG[it['seg']]['rotulo'])}</div>
  <div class="n"><a href="{E(it['link'])}">{E(nome_exib(it))}</a></div>
  <div class="mt">★ {E(it['nota_txt'])} · {E(it['aval_txt'])} aval. · Sáb. {E(it['sab'])}<br>{E(onde)} · <a href="{E(it['link'])}" style="text-decoration:underline">Maps ↗</a></div>
  {chips(it, True)}<div class="why">{E(m)}</div></div></div>'''


# ---------- páginas ----------
PAGES = []


def pagina(corpo, sec=None, cor="var(--ink)", cls="", acd=None, marca=None):
    PAGES.append({"html": corpo, "sec": sec, "cor": cor, "cls": cls, "acd": acd, "marca": marca})


def render_pages():
    total = len(PAGES)
    out = []
    for i, p in enumerate(PAGES, 1):
        if "cover" in p["cls"]:
            out.append(f'<section class="page {p["cls"]}">{p["html"]}</section>')
            continue
        st = f' style="--acd:{p["acd"]}"' if p["acd"] else ""
        out.append(f'''<section class="page {p['cls']}"{st}>
<div class="run-h"><span>Sábado de prospecção · Goiânia · 5/12/2026</span><span class="sec"><i style="background:{p['cor']}"></i>{E(p['sec'] or '')}</span></div>
<div class="inner">{p['html']}</div>
<div class="run-f"><span>Guia de campo</span><span><b>{i:02d}</b> / {total:02d}</span></div></section>''')
    return "\n".join(out)


def itens(area, grupo):
    return [i for i in D[area]["itens"] if i["grupo"] == grupo]


ROTA = {a: sorted(itens(a, "rota"), key=lambda i: i["seq"]) for a in AREA}
RES = {a: itens(a, "reserva") for a in AREA}
FORA = [i for a in AREA for i in itens(a, "fora")]

# ---------- modo medir ----------
fontcss = open(f"{BASE}/fonts/fonts.css").read().replace("src: url(", "src: url(../fonts/")
css = open(f"{BASE}/style.css").read()
head = f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sábado de prospecção — Goiânia, 5/12/2026</title><style>{fontcss}\n{css}</style></head><body>'
if modo == "measure":
    blocos = []
    for a in AREA:
        st = f'--ac:{AREA[a]["ac"]};--acl:{AREA[a]["acl"]};--acd:{AREA[a]["acd"]}'
        for it in ROTA[a]:
            blocos.append(f'<div class="cards" style="{st};width:180mm">' + (ficha_A(it, a) if it["classe"] == "A" else ficha_B(it, a)) + "</div>")
        for it in RES[a]:
            blocos.append(f'<div class="mini" style="{st};width:180mm">{mini(it)}</div>')
    for it in FORA:
        st = f'--ac:{AREA[it["area"]]["ac"]};--acl:{AREA[it["area"]]["acl"]}'
        blocos.append(f'<div class="mini" style="{st};width:180mm">{mini(it)}</div>')
    open(f"{OUT}/medir.html", "w").write(head + '<div style="background:var(--paper);padding:5mm">' + "\n".join(blocos) + "</div></body></html>")
    print("medir.html ok", len(blocos))
    sys.exit(0)

ALT = json.load(open(f"{OUT}/alturas.json"))   # id -> altura em mm
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paginas.py")).read())
open(f"{OUT}/guia.html", "w").write(head + render_pages() + "</body></html>")
print("guia.html ok,", len(PAGES), "páginas")
