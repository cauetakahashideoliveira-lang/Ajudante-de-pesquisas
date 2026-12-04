#!/usr/bin/env python3
"""Lê os estabelecimentos de Goiânia/Aparecida filtrados da base da Receita e gera tabelas.
Uso: python3 -I analisa_cnpj.py <pasta_go> <saida.json> [simples_go.csv]
"""
import csv, glob, json, re, sys, collections, datetime

pasta, saida = sys.argv[1], sys.argv[2]
simples = sys.argv[3] if len(sys.argv) > 3 else None

# Segmentos de negócio local voltado ao consumidor (B2C), por prefixo de CNAE (7 dígitos)
SEG = [
    ("Beleza (salão, barbearia, manicure, estética)", ["96025"]),
    ("Alimentação (restaurante, lanchonete, bar, delivery)", ["5611", "5612", "5620"]),
    ("Padaria, confeitaria, doces", ["10910", "47211", "47296"]),
    ("Mercado, açougue, hortifruti, bebidas", ["4711", "4712", "4722", "4723", "4724", "47296"]),
    ("Moda, calçados e acessórios", ["4781", "4782", "47830"]),
    ("Cosméticos e perfumaria", ["47725"]),
    ("Ótica", ["47741"]),
    ("Saúde (odonto, clínica, fisio, nutri, psico)", ["86305", "86402", "8650", "86909"]),
    ("Academia e esportes", ["9313", "8591"]),
    ("Pet (pet shop, banho e tosa, veterinária)", ["4789004", "9609208", "75001"]),
    ("Veículos (oficina, peças, lava-jato)", ["4520", "4530", "4541", "4543"]),
    ("Celular, informática e eletro", ["4752", "4751", "4753", "9512", "9511", "9521"]),
    ("Casa e construção (materiais, móveis, decoração)", ["4744", "4742", "4743", "4754", "4755", "4759"]),
    ("Presentes, papelaria, variedades, flores", ["4761", "4763", "4789", "4713"]),
    ("Cursos livres e idiomas", ["8593", "8599"]),
    ("Imobiliária", ["6821", "6822"]),
]
SEG = [(n, p) for n, p in SEG]


def segmento(cnae):
    for nome, prefs in SEG:
        if any(cnae.startswith(p) for p in prefs):
            return nome
    return None


ABREV = [(r"^PRQ\.? |^PQ\.? |^PQUE |^PAR\.? ", "PARQUE "), (r"^JD\.? |^JARD\.? |^JDM ", "JARDIM "),
         (r"^ST\.? |^SET\.? |^STR ", "SETOR "), (r"^VL\.? |^V\.? ", "VILA "), (r"^RES\.? |^RESID\.? |^RESD ", "RESIDENCIAL "),
         (r"^CONJ\.? |^CJ\.? |^CONJUNTO ", "CONJUNTO "), (r"^LOT\.? |^LOTEAM\.? ", "LOTEAMENTO "),
         (r"^ST\. ", "SETOR "), (r"^SETOR SETOR ", "SETOR ")]


def norm_bairro(b):
    b = re.sub(r"\s+", " ", b.upper().strip())
    b = b.replace("Á", "A").replace("Â", "A").replace("Ã", "A").replace("É", "E").replace("Ê", "E").replace("Í", "I") \
        .replace("Ó", "O").replace("Ô", "O").replace("Õ", "O").replace("Ú", "U").replace("Ç", "C")
    for pat, rep in ABREV:
        b = re.sub(pat, rep, b)
    b = re.split(r" - | UNID| UND| QD| QUADRA| LT | LOTE", b)[0].strip(" .,-")
    b = b.replace("ATENEU", "ATHENEU")
    b = re.sub(r"^(BRO|BAIRRO|B\.) ", "", b)
    return b


def chave(b):
    """Agrupa variações como 'SETOR BUENO' e 'BUENO'."""
    return re.sub(r"^(SETOR|BAIRRO) ", "", b)


mei = set()
if simples:
    with open(simples, encoding="latin-1") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) > 4 and row[4] == "S":
                mei.add(row[0])

hoje = datetime.date(2026, 12, 3)
corte_novo = "20251201"
tot = collections.Counter(); seg_b = collections.defaultdict(collections.Counter)
novos_b = collections.Counter(); mei_b = collections.Counter(); naomei_b = collections.Counter()
cidade = {"9373": "Goiânia", "9227": "Aparecida de Goiânia"}
seg_cidade = collections.defaultdict(collections.Counter)
moda44 = collections.Counter()
atheneu = []
abertos_ano = collections.Counter()
ruas = collections.Counter(); ruas_naomei = collections.Counter(); ruas_novos = collections.Counter(); ruas_seg = collections.defaultdict(collections.Counter)
ruas_cep = collections.defaultdict(collections.Counter)


def norm_rua(tipo, nome):
    t = tipo.upper().strip()
    t = {"AVENIDA": "AV", "RUA": "R", "ALAMEDA": "AL", "PRACA": "PC", "RODOVIA": "ROD"}.get(t, t)
    n = re.sub(r"\s+", " ", nome.upper().strip())
    n = re.split(r",| QD| QUADRA| LT | LOTE| N[º°] | NR ", n)[0].strip(" .-")
    n = re.sub(r"\b([A-Z]{1,2})[ -](\d)", r"\1\2", n)   # T 4 -> T4, C-255 -> C255
    n = re.sub(r"(\d)[ -]([A-Z])\b", r"\1\2", n)        # 67-B -> 67B
    return (t + " " + n).strip()


for path in sorted(glob.glob(pasta + "/est*.csv")):
    with open(path, encoding="latin-1") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) < 21 or row[5] != "02":
                continue
            cid = cidade.get(row[20])
            cnae = row[11]
            s = segmento(cnae)
            b = norm_bairro(row[17])
            key = (cid, chave(b))
            if cid == "Goiânia" and cnae[:4] in ("4781", "1412", "1413"):
                moda44[chave(b)] += 1
            if not s:
                continue
            seg_cidade[cid][s] += 1
            rk = (cid, norm_rua(row[13], row[14]), chave(b))
            ruas[rk] += 1; ruas_seg[rk][s] += 1; ruas_cep[rk][row[18][:5]] += 1
            if row[0] not in mei: ruas_naomei[rk] += 1
            if row[10] >= corte_novo: ruas_novos[rk] += 1
            tot[key] += 1
            seg_b[key][s] += 1
            if row[10] >= corte_novo:
                novos_b[key] += 1
            if row[0] in mei:
                mei_b[key] += 1
            else:
                naomei_b[key] += 1
            if row[10][:4].isdigit():
                abertos_ano[(cid, row[10][:4])] += 1
            if chave(b) == "PARQUE ATHENEU" and cid == "Goiânia":
                atheneu.append({
                    "cnpj_basico": row[0], "fantasia": row[4].strip(), "inicio": row[10], "cnae": cnae, "segmento": s,
                    "logradouro": (row[13] + " " + row[14]).strip(), "numero": row[15].strip(), "complemento": row[16].strip(),
                    "cep": row[18], "mei": row[0] in mei,
                })

res = {
    "top_bairros": [
        {"cidade": k[0], "bairro": k[1], "negocios_locais": v, "abertos_desde_dez25": novos_b[k],
         "nao_mei": naomei_b[k], "mei": mei_b[k], "segmentos": dict(seg_b[k].most_common(5))}
        for k, v in tot.most_common(120)
    ],
    "seg_cidade": {c: dict(v.most_common()) for c, v in seg_cidade.items()},
    "moda_vestuario_por_bairro_goiania": moda44.most_common(15),
    "atheneu": atheneu,
    "abertos_por_ano": {f"{c}|{a}": n for (c, a), n in sorted(abertos_ano.items()) if a >= "2020"},
    "mei_carregado": bool(simples),
    "top_ruas": [
        {"cidade": k[0], "rua": k[1], "bairro": k[2], "negocios_locais": v, "nao_mei": ruas_naomei[k],
         "abertos_desde_dez25": ruas_novos[k], "segmentos": dict(ruas_seg[k].most_common(4))}
        for k, v in ruas.most_common(300)
    ],
}
json.dump(res, open(saida, "w"), ensure_ascii=False, indent=1)
print("ok", sum(tot.values()), "negócios locais ativos;", len(atheneu), "no Parque Atheneu")
