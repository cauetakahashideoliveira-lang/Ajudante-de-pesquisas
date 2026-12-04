#!/usr/bin/env python3
"""Cruza cada alvo (nome + CEP do Google Maps) com a base de CNPJ da Receita para obter data de abertura e se é MEI.
Só aceita casamentos fortes (mesmo CEP e nome com palavra distintiva em comum).
Uso: python3 -I cnpj_match.py <fotos.jsonl> <pasta_go> <Cnaes.zip> <saida.json>"""
import csv, glob, io, json, re, sys, unicodedata, zipfile

fotos, pasta, cnaes_zip, saida = sys.argv[1:5]
GEN = set("""padaria panificadora panificacao confeitaria restaurante academia clinica otica oticas barbearia barber salao beleza celular celulares
pet shop burger hamburgueria pizzaria lanchonete lanches cabeleireiros cabeleireiro cabelo studio estudio center store loja comercio servicos
centro estetica odontologia odontologica veterinaria veterinario hospital supermercado mercado materiais construcao ferragens tintas parafusos
auto pecas autopecas cross fit fitness treinamento espaco casa sabor point bar grill sanduicheria pastelaria petiscaria doceria cafe
informatica moda cestas pamonharia restaurante self service medica saude jiu jitsu unisex unissex goiania pedro ludovico atheneu parque setor""".split())
STOP = set("de da do das dos e a o the ltda me eireli epp sa cia em na no".split())


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return [t for t in re.sub(r"[^a-z0-9]+", " ", s).split() if t not in STOP and len(t) > 1]


alvos = []
for l in open(fotos):
    r = json.loads(l)
    m = re.search(r"\b(7\d{4})-?(\d{3})\b", r.get("endereco_completo") or "")
    if not m:
        continue
    rua = (r.get("endereco_completo") or "").split(" - ")[0]
    nums = set(re.findall(r"\b(\d{1,5})\b", rua))
    alvos.append({"url": r["url"], "nome": r["nome"], "cep": m.group(1) + m.group(2), "nums": nums, "tok": set(norm(r["nome"]))})
ceps = {a["cep"] for a in alvos}
cep5 = {a["cep"][:5] for a in alvos}

cnae = {}
with zipfile.ZipFile(cnaes_zip) as z:
    for row in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="latin-1"), delimiter=";"):
        cnae[row[0]] = row[1]

cand = []
for path in sorted(glob.glob(pasta + "/est*.csv")):
    with open(path, encoding="latin-1") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) < 21 or row[5] != "02" or row[18][:5] not in cep5 or not row[4].strip():
                continue
            cand.append({"basico": row[0], "fantasia": row[4].strip(), "inicio": row[10], "cnae": row[11], "cep": row[18],
                         "num": row[15].strip(), "tok": set(norm(row[4]))})
print(len(cand), "estabelecimentos ativos nos CEPs dos alvos", file=sys.stderr)
precisa = {c["basico"] for c in cand}
mei, simples = set(), set()
with open(pasta + "/simples_go.csv", encoding="latin-1") as f:
    for row in csv.reader(f, delimiter=";"):
        if row[0] in precisa:
            if len(row) > 4 and row[4] == "S":
                mei.add(row[0])
            if row[1] == "S":
                simples.add(row[0])

res = {}
for a in alvos:
    melhores = []
    for c in cand:
        comum = a["tok"] & c["tok"]
        dist = {t for t in comum if t not in GEN and len(t) >= 3}
        if not dist:
            continue
        jac = len(comum) / len(a["tok"] | c["tok"])
        mesmo_cep = c["cep"] == a["cep"]
        num_ok = c["num"] in a["nums"]
        if not (mesmo_cep or (num_ok and jac >= 0.5) or jac >= 0.75):
            continue
        s = jac + (0.3 if mesmo_cep else 0) + (0.3 if num_ok else 0) + 0.1 * len(dist)
        melhores.append((s, c, mesmo_cep, num_ok, jac))
    if not melhores:
        continue
    melhores.sort(key=lambda x: -x[0])
    s, c, mesmo_cep, num_ok, jac = melhores[0]
    if s < 0.75:
        continue
    if len(melhores) > 1 and melhores[1][0] >= s - 0.05 and melhores[1][1]["basico"] != c["basico"]:
        continue  # ambíguo
    res[a["url"]] = {"inicio": c["inicio"], "mei": c["basico"] in mei, "simples": c["basico"] in simples,
                     "cnae": c["cnae"], "cnae_desc": cnae.get(c["cnae"], ""), "fantasia_cnpj": c["fantasia"],
                     "confianca": round(s, 2), "mesmo_cep": mesmo_cep, "numero_bate": num_ok}
    print(f'{s:4.2f} {a["nome"][:34]:34} -> {c["fantasia"][:34]:34} {c["inicio"]} {"MEI" if c["basico"] in mei else ""} cep={mesmo_cep} num={num_ok}', file=sys.stderr)
json.dump(res, open(saida, "w"), ensure_ascii=False, indent=1)
print(len(res), "de", len(alvos), "casados", file=sys.stderr)
