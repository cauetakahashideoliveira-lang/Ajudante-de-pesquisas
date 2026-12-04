#!/usr/bin/env python3
"""Seleciona os 50 melhores alvos de cada área e guarda os componentes da nota para explicar a escolha no PDF.
Entram só negócios independentes com 20+ avaliações no Google (clientela comprovada) que abrem no sábado.
Nota = clientela (avaliações e nota) + lacunas no perfil do Google + segmento.
Uso: python3 -I selecionar.py <pasta_scratch> <saida.json> <saida_urls.jsonl>"""
import json, math, re, sys, collections

base, out_json, out_urls = sys.argv[1:4]
AREAS = [
    ("pedro", "Setor Pedro Ludovico", f"{base}/pedro_det.jsonl", -16.7137, -49.2527),
    ("atheneu", "Parque Atheneu", f"{base}/atheneu_det.jsonl", -16.7447, -49.2005),
]
REDES = re.compile(r"subway|mc ?donald|burger king|bob'?s|habib|cacau show|botic[áa]rio|natura|drogasil|pague menos|drogaria|farm[áa]cia|"
                   r"ultrafarma|chiquinho|kopenhagen|oakberry|fast escova|americanas|magazine|casas bahia|caixa econ|banco|lot[ée]rica|correios|"
                   r"esta[çc][ãa]o cidadania|prefeitura|municipal|estadual|igreja|assembl[ée]ia|cmei|ubs|cais |sesc|senac|sebrae|detran|vapt|"
                   r"smart ?fit|selfit|bluefit|bretas|assa[ií]|atacad[ãa]o|tatico|super vi|pinheiro supermercado|ipiranga|shell|petrobras|"
                   r"unidade \d|filial|posto |o boticario|jequiti|avon|claro|vivo|tim |oi |milky moo|4 ?life|portal supermercado|chiquinho sorvetes|spoleto|giraffas|china in box|domino|cheirin bao|jo[ãa]o de barro|hope |track ?& ?field", re.I)
# categorias que não são comércio de bairro para esta oferta
EXCLUI_CAT = re.compile(r"operadora|provedor|apartamento|condom[íi]nio|centro comercial|shopping|^hospital$|igreja|banco|lot[ée]rica|correios", re.I)
MIN_AV = 20
PRIO = [
    (3, r"est[ée]tic|depila|odont|dentist|cl[ií]nica|fisioter|nutri|psic|[óo]tica|academia|pilates|crossfit|veterin|imobili|autoescola|escola|curso|ingl[eê]s"),
    (2, r"sal[ãa]o|barbear|cabeleir|manicure|unha|sobrancel|c[ií]lio|pet|restaurante|hamburg|pizzar|a[çc]a[ií]|lanchonete|confeit|doce|padaria|panific|"
        r"material|constru|m[óo]veis|oficina|mec[âa]nica|auto|pneu|lava|celular|assist[êe]ncia|roupa|moda|vestu|cal[çc]ado|cosm[ée]t|perfum|presente|cesta|flor|pastel|espetinho|churras|sorvet"),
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


res = {}
urls = []
for key, titulo, path, clat, clng in AREAS:
    rows = {}
    for l in open(path):
        r = json.loads(l)
        if not r.get("erro"):
            rows[r["url"]] = r
    ind = [r for r in rows.values() if not REDES.search(r["nome"]) and not EXCLUI_CAT.search(r.get("categoria") or "")]
    alvos = []
    for r in ind:
        av = r.get("avaliacoes") or 0
        if av < MIN_AV:
            continue
        ab, fe = faixa_sabado(r.get("horarios"))
        if ab == "fechado":
            continue
        sem_link = not r.get("site") and not r.get("social")
        dem_av = min(av, 400) / 400 * 3
        nota = r.get("nota") or 0
        dem_nota = 0.5 if nota >= 4.5 else (-0.6 if nota < 4.0 else 0)
        pen = -1.5 if av > 1500 else 0
        sem_hora = not (r.get("horarios") or "").strip()
        lac = ((1.2 if r.get("nao_reivindicado") else 0) + (1.0 if sem_link else 0) + (0.5 if r.get("site") and not instagram(r) else 0)
               + (0.4 if sem_hora else 0))
        seg = prioridade(r.get("categoria")) * 0.8
        score = dem_av + dem_nota + pen + lac + seg
        noturno = re.search(r"pizzar|hamburg|espetinho|lanchonete|bar\b|pastel|churrasc|petiscaria|lanches", (r.get("categoria") or "") + " " + r["nome"], re.I)
        bloco = "noite" if ((ab is not None and ab >= 16) or (ab is None and noturno)) else "dia"
        lacunas = []
        if r.get("nao_reivindicado"):
            lacunas.append("sem_dono")
        if sem_link:
            lacunas.append("sem_links")
        elif not instagram(r):
            lacunas.append("sem_instagram")
        if sem_hora:
            lacunas.append("sem_horario")
        if av < 30:
            lacunas.append("poucas_avaliacoes")
        alvos.append({
            "nome": r["nome"], "url": r["url"], "lat": r["lat"], "lng": r["lng"], "categoria": r.get("categoria") or "",
            "nota": r.get("nota"), "avaliacoes": av, "endereco": r.get("endereco") or "", "site": r.get("site") or "",
            "social": r.get("social") or [], "instagram": instagram(r), "site_proprio": site_proprio(r),
            "nao_reivindicado": bool(r.get("nao_reivindicado")), "horarios": (r.get("horarios") or "").replace("", ""),
            "sab_txt": sabado(r.get("horarios")), "sab_abre": ab, "sab_fecha": fe,
            "fecha_cedo": bool(ab is not None and fe is not None and fe <= 14), "bloco": bloco, "lacunas": lacunas,
            "prio": prioridade(r.get("categoria")),
            "pontos": {"demanda": round(dem_av + dem_nota + pen, 2), "lacunas": round(lac, 2), "segmento": round(seg, 2)},
            "score": round(score, 2),
        })
    alvos.sort(key=lambda a: -a["score"])
    top = alvos[:50]
    for i, a in enumerate(top):
        a["classe"] = "A" if i < 15 else "B"
        a["rank"] = i + 1
        urls.append({"area": key, "url": a["url"], "nome": a["nome"]})
    res[key] = {"titulo": titulo, "centro": [clat, clng], "alvos": top, "total_candidatos": len(alvos), "n_independentes": len(ind),
                "aval_ind": sorted((r.get("avaliacoes") or 0) for r in ind if (r.get("avaliacoes") or 0) >= 8),
                "min_av": MIN_AV, "n_20mais": sum(1 for r in ind if (r.get("avaliacoes") or 0) >= MIN_AV),
                "pontos_ind": [[r["lat"], r["lng"]] for r in ind]}
    c = collections.Counter((a["classe"], a["bloco"], a["fecha_cedo"]) for a in top)
    print(key, len(alvos), "candidatos;", dict(c))
json.dump(res, open(out_json, "w"), ensure_ascii=False, indent=1)
with open(out_urls, "w") as f:
    for u in urls:
        f.write(json.dumps(u, ensure_ascii=False) + "\n")
