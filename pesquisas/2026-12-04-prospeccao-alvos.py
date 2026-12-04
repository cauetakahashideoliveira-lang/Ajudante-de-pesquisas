#!/usr/bin/env python3
"""Estatísticas e lista de alvos a partir dos detalhes do Google Maps.
Uso: python3 -I alvos.py <detalhes.jsonl> <saida_lista.md> <saida_stats.json> <lat_centro> <lng_centro> "<Título da área>"
"""
import json, math, re, sys, collections

det, out_md, out_stats = sys.argv[1:4]
clat, clng = float(sys.argv[4]), float(sys.argv[5])
titulo = sys.argv[6]
rows = {}
for l in open(det):
    r = json.loads(l)
    if not r.get("erro"):
        rows[r["url"]] = r
ok = list(rows.values())

REDES = re.compile(r"subway|mc ?donald|burger king|bob'?s|habib|cacau show|botic[áa]rio|natura|drogasil|pague menos|drogaria|farm[áa]cia|"
                   r"ultrafarma|chiquinho|kopenhagen|oakberry|fast escova|americanas|magazine|casas bahia|caixa econ|banco|lot[ée]rica|correios|"
                   r"esta[çc][ãa]o cidadania|prefeitura|municipal|estadual|igreja|assembl[ée]ia|cmei|ubs|cais |sesc|senac|sebrae|detran|vapt|"
                   r"smart ?fit|selfit|bluefit|bretas|assa[ií]|atacad[ãa]o|tatico|super vi|pinheiro supermercado|ipiranga|shell|petrobras|"
                   r"posto |o boticario|jequiti|avon|claro|vivo|tim |oi |milky moo|4 ?life|portal supermercado|chiquinho sorvetes|spoleto|giraffas|china in box|domino|cheirin bao|jo[ãa]o de barro|hope |track ?& ?field", re.I)
PRIO = [
    (3, r"est[ée]tic|depila|odont|dentist|cl[ií]nica|fisioter|nutri|psic|[óo]tica|academia|pilates|crossfit|veterin|imobili|autoescola|escola|curso|ingl[eê]s"),
    (2, r"sal[ãa]o|barbear|cabeleir|manicure|unha|sobrancel|c[ií]lio|pet|restaurante|hamburg|pizzar|a[çc]a[ií]|lanchonete|confeit|doce|padaria|panific|"
        r"material|constru|m[óo]veis|oficina|mec[âa]nica|auto|pneu|lava|celular|assist[êe]ncia|roupa|moda|vestu|cal[çc]ado|cosm[ée]t|perfum|presente|cesta|flor|pastel|espetinho|churras|sorvet"),
    (1, r"."),
]


def prioridade(cat):
    c = (cat or "").lower()
    for p, rx in PRIO:
        if re.search(rx, c):
            return p
    return 1


def sabado(h):
    m = re.search(r"s[áa]bado\s*([^;]*)", (h or "").replace("", ""), re.I)
    return m.group(1).strip() if m else ""


def faixa_sabado(h):
    s = sabado(h)
    if not s:
        return None, None
    if "Fechado" in s:
        return "fechado", None
    if "24 horas" in s:
        return 0, 24
    horas = [int(a) + int(b) / 60 for a, b in re.findall(r"(\d{1,2}):(\d{2})", s)]
    if len(horas) < 2:
        return None, None
    ab, fe = horas[0], horas[-1]
    if fe <= ab:
        fe += 24
    return ab, fe


def instagram(r):
    return any("instagram.com" in (x or "") for x in [r.get("site") or ""] + (r.get("social") or []))


def site_proprio(r):
    s = r.get("site") or ""
    return bool(s) and not re.search(r"instagram|facebook|wa\.me|whatsapp|linktr|cashbarber|booksy|trinks|ifood|goomer|anota|bio\.site", s)


def dist(r):
    dy = (r["lat"] - clat) * 111.32
    dx = (r["lng"] - clng) * 111.32 * math.cos(math.radians(clat))
    return math.hypot(dx, dy)


ind = [r for r in ok if not REDES.search(r["nome"])]


def resumo(sub):
    n = len(sub) or 1
    fs = collections.Counter()
    for r in sub:
        ab, fe = faixa_sabado(r.get("horarios"))
        if ab == "fechado":
            fs["fechado no sábado"] += 1
        elif ab is None:
            fs["sem horário lido"] += 1
        elif fe <= 14:
            fs["fecha até 14h"] += 1
        elif ab >= 16:
            fs["abre só a partir das 16h"] += 1
        else:
            fs["aberto à tarde"] += 1
    rev = sorted(r.get("avaliacoes") or 0 for r in sub)
    return {
        "n": len(sub),
        "sem_nenhum_link_pct": round(100 * sum(1 for r in sub if not r.get("site") and not r.get("social")) / n),
        "instagram_no_google_pct": round(100 * sum(1 for r in sub if instagram(r)) / n),
        "site_proprio_pct": round(100 * sum(1 for r in sub if site_proprio(r)) / n),
        "nao_reivindicado_pct": round(100 * sum(1 for r in sub if r.get("nao_reivindicado")) / n),
        "sabado": dict(fs),
        "mediana_avaliacoes": rev[len(rev) // 2] if rev else 0,
    }


st = {"independentes_8mais": resumo(ind), "independentes_20mais": resumo([r for r in ind if (r.get("avaliacoes") or 0) >= 20])}

alvos = []
for r in ind:
    av = r.get("avaliacoes") or 0
    if av < 8:
        continue
    ab, fe = faixa_sabado(r.get("horarios"))
    if ab == "fechado":
        continue
    lacunas = []
    if r.get("nao_reivindicado"):
        lacunas.append("perfil no Google sem dono (não reivindicado)")
    if not r.get("site") and not r.get("social"):
        lacunas.append("sem site nem Instagram no Google")
    elif not instagram(r):
        lacunas.append("Instagram não aparece no Google")
    if av < 30:
        lacunas.append("poucas avaliações")
    demanda = min(av, 400) / 400 * 3 + (0.5 if (r.get("nota") or 0) >= 4.5 else 0)
    if av > 1500:  # negócio grande: provavelmente já tem agência ou equipe de marketing
        demanda -= 1.5
    peso_lac = (1.2 if r.get("nao_reivindicado") else 0) + (1.0 if not r.get("site") and not r.get("social") else 0) \
        + (0.5 if r.get("site") and not instagram(r) else 0)
    score = demanda + peso_lac + prioridade(r.get("categoria")) * 0.8
    noturno = re.search(r"pizzar|hamburg|espetinho|lanchonete|bar\b|pastel|churrasc|petiscaria|lanches", (r.get("categoria") or "") + " " + r["nome"], re.I)
    if (ab is not None and ab >= 16) or (ab is None and noturno):
        bloco = "fim de tarde"
    else:
        bloco = "manhã"
    sab_txt = sabado(r.get("horarios")) or "não informado"
    if ab is not None and fe is not None and fe <= 14:
        sab_txt += " ⚠ fecha cedo"
    alvos.append({**r, "lacunas": lacunas, "score": round(score, 2), "sab": sab_txt,
                  "bloco": bloco, "dist": round(dist(r), 2), "ang": math.atan2(r["lat"] - clat, r["lng"] - clng)})
alvos.sort(key=lambda a: -a["score"])
top = alvos[:50]
st["alvos_total"] = len(alvos)
json.dump(st, open(out_stats, "w"), ensure_ascii=False, indent=1)

with open(out_md, "w") as f:
    f.write(f"## {titulo}\n\n")
    for bloco, desc in [("manhã", "Abertos durante o dia"), ("fim de tarde", "Abrem só no fim da tarde ou à noite: falar na abertura, antes do movimento")]:
        sel = [a for a in top if a["bloco"] == bloco]
        if not sel:
            continue
        sel.sort(key=lambda a: a["ang"])
        f.write(f"### {desc}\n\n")
        for i, a in enumerate(sel, 1):
            classe = "A" if top.index(a) < 15 else "B"
            lac = "; ".join(a["lacunas"]) or "sem lacuna óbvia no Google (olhar Instagram e WhatsApp)"
            f.write(f"{i}. **[{classe}] {a['nome']}** — {a['categoria']} · nota {a.get('nota') or '-'} ({a.get('avaliacoes') or 0} avaliações) · sábado: {a['sab']}  \n"
                    f"   Lacunas: {lac}  \n   {a['endereco']} · [abrir no Maps]({a['url']})\n")
        f.write("\n")
print(json.dumps(st, ensure_ascii=False))
