#!/usr/bin/env python3
"""Separa do arquivo Simples da Receita as linhas das empresas que têm estabelecimento em Goiânia/Aparecida
(lidas de <pasta_go>/est*.csv) e grava <pasta_go>/simples_go.csv, usado por cnpj_match.py e analisa_cnpj.py.
Uso: python3 -I simples_go.py <Simples.zip> <pasta_go>"""
import glob, io, sys, zipfile

simples_zip, pasta = sys.argv[1:3]
basicos = set()
for p in glob.glob(pasta + "/est*.csv"):
    with open(p, "rb") as f:
        for l in f:
            basicos.add(l[1:9])          # "12345678";... -> 8 dígitos do CNPJ básico
n = 0
with zipfile.ZipFile(simples_zip) as z, open(pasta + "/simples_go.csv", "wb") as out:
    for l in z.open(z.namelist()[0]):
        if l[1:9] in basicos:
            out.write(l); n += 1
print(len(basicos), "empresas em GO;", n, "linhas do Simples", file=sys.stderr)
