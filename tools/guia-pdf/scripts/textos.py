#!/usr/bin/env python3
"""Junta rota, sinais do perfil no Maps, fachada e CNPJ e escreve os textos de cada alvo (motivos e abordagem).
Uso: python3 -I textos.py <rota.json> <fotos.jsonl> <fachada.jsonl> <cnpj.json> <saida.json>"""
import bisect, json, re, sys, urllib.parse

rota_p, fotos_p, fach_p, cnpj_p, out_p = sys.argv[1:6]
R = json.load(open(rota_p))
F = {json.loads(l)["url"]: json.loads(l) for l in open(fotos_p)}
FA = {json.loads(l)["url"]: json.loads(l) for l in open(fach_p)}
C = json.load(open(cnpj_p))
C = {u: c for u, c in C.items() if c["mesmo_cep"] or c["numero_bate"]}

SEGS = [
    ("otica", r"[óo]tica"),
    ("estetica", r"est[ée]tic|depila|laser"),
    ("pet", r"veterin|pet ?shop|pet\b|banho e tosa"),
    ("saude", r"cl[ií]nica|odont|dentist|ortop|policl|m[ée]dic|fisio|nutri|psic"),
    ("academia", r"academia|crossfit|cross\b|jiu|luta|artes marciais|pilates|fitness|trainer"),
    ("beleza", r"sal[ãa]o|cabeleir|barbear|manicure|unha|esmalter|sobrancel|beleza|cabelo"),
    ("noite", r"hamburg|burger|pizzar|pastel|petisc|espetinho|sanduich|lanches|\bbar\b|grill|japon|sushi"),
    ("padaria", r"padaria|panific|confeit|doceria|cafeteria|pamonh|quitanda"),
    ("restaurante", r"restaurante|self-service|lanchonete|marmit"),
    ("celular", r"celular|smartphone|inform[áa]tica|eletr[ôo]n"),
    ("construcao", r"constru|tinta|ferrament|parafuso|ferrag|autope|pe[çc]as|oficina|mec[âa]nic|automotiv|stihl|concession"),
    ("mercado", r"supermercado|mercado|mercearia|hortifr|a[çc]ougue|congelad"),
    ("varejo", r"roupa|moda|cal[çc]ad|cesta|presente|buqu|flor|infantil|perfum|cosm"),
]
SEG_INFO = {
    "otica": dict(rotulo="Óticas", oferta="Google e WhatsApp em ordem + atendente que agenda exame de vista",
        gancho="Dezembro tem 13º salário e procura por óculos de sol. Quem procura “ótica perto de mim” escolhe pelas fotos e pelas avaliações.",
        mostrar="Na porta da loja, busquem “ótica perto de mim” no Maps e mostrem em que posição ela aparece e o que falta no perfil.",
        pergunta="Quantos clientes chegam dizendo que acharam vocês no Google?"),
    "saude": dict(rotulo="Clínicas e consultórios", oferta="Atendente com IA no WhatsApp (agenda, convênios, preparo) + resposta às avaliações",
        gancho="Paciente marca com quem responde primeiro. Mensagem que chega à noite ou no domingo espera até o dia seguinte.",
        mostrar="Mostrem como fica uma resposta automática fora do horário, com agenda e convênios.",
        pergunta="Quem responde o WhatsApp à noite e no fim de semana?"),
    "estetica": dict(rotulo="Estética e depilação", oferta="WhatsApp que agenda avaliação + anúncio local num raio de 3 km",
        gancho="Fim de ano é época de procedimento para festa e férias. Cliente que não recebe resposta na hora vai para a concorrente.",
        mostrar="Comparem o perfil com o da concorrente mais bem posicionada em “estética perto de mim”.",
        pergunta="Quantas avaliações gratuitas vocês fazem por semana, e quantas viram procedimento?"),
    "pet": dict(rotulo="Pet shops e veterinárias", oferta="Lembretes automáticos de vacina, vermífugo e banho + agendamento no WhatsApp",
        gancho="Vacina, vermífugo e banho são receita recorrente que hoje depende da memória do dono do animal.",
        mostrar="Simulem a mensagem: “A vacina do Thor vence semana que vem. Quer agendar?”",
        pergunta="Como vocês avisam o cliente de que está na hora da próxima vacina ou do próximo banho?"),
    "academia": dict(rotulo="Academias e lutas", oferta="Campanha de pré-matrícula: anúncio local + WhatsApp que agenda aula experimental",
        gancho="Janeiro é mês de matrícula. Quem começa a campanha em dezembro, com pré-matrícula e plano de verão, sai na frente.",
        mostrar="Mostrem a busca “academia perto de mim” e o que falta no perfil: fotos atuais, horário e link do WhatsApp.",
        pergunta="Quantas aulas experimentais vocês marcam por semana?"),
    "beleza": dict(rotulo="Salões, barbearias e esmalterias", oferta="Agenda online + lembrete automático + pedido de avaliação depois do atendimento",
        gancho="Sábado é o dia mais cheio: não tomem o tempo deles. A dor é o horário vazio de terça e quarta e o cliente que falta sem avisar.",
        mostrar="Mostrem em 1 minuto um link de agenda com lembrete no WhatsApp. Peçam só o WhatsApp do dono e um horário na terça ou quarta.",
        pergunta="Quantos horários ficam vazios na terça e na quarta?"),
    "noite": dict(rotulo="Lanches, pizzas e comida da noite", oferta="Cardápio e pedido direto no WhatsApp, com atendente automático + link de pedido no Google",
        gancho="Pedido que chega pelo aplicativo de entrega paga comissão. Pedido direto pelo WhatsApp, com cardápio e resposta automática, fica com a margem inteira.",
        mostrar="Abram o perfil no Maps e mostrem que não há link de pedido nem cardápio; comparem com um concorrente do bairro que tem.",
        pergunta="Quanto do movimento hoje vem pelo aplicativo de entrega?"),
    "padaria": dict(rotulo="Padarias, confeitarias e pamonharias", oferta="Google e WhatsApp em ordem + catálogo de encomendas de fim de ano",
        gancho="Natal e Ano-Novo trazem encomenda de torta, chester, panetone e ceia. Com cardápio e prazo prontos no WhatsApp, nenhuma encomenda se perde.",
        mostrar="Mostrem um exemplo de mensagem automática de encomenda: cardápio, prazo e sinal pelo Pix.",
        pergunta="Como vocês recebem as encomendas de fim de ano hoje?"),
    "restaurante": dict(rotulo="Restaurantes e lanchonetes", oferta="Cardápio do dia automático no WhatsApp + marmita por encomenda",
        gancho="Almoço vive de cliente do bairro e de quem trabalha perto. Cardápio do dia no WhatsApp e no Google traz o cliente antes do meio-dia.",
        mostrar="Mostrem o perfil sem cardápio e a busca “restaurante perto de mim” por volta das 11h.",
        pergunta="Vocês mandam o cardápio do dia para alguém? Quantas marmitas saem por dia?"),
    "celular": dict(rotulo="Celulares e informática", oferta="Atendente no WhatsApp para orçamento de conserto + catálogo de acessórios",
        gancho="Conserto começa com “quanto fica a tela?”. Quem responde o orçamento na hora fecha o serviço, e dezembro aumenta a venda de aparelho e acessório.",
        mostrar="Simulem a resposta automática de orçamento: modelo, preço e prazo.",
        pergunta="Quantos pedidos de orçamento chegam por dia pelo WhatsApp?"),
    "construcao": dict(rotulo="Construção, ferramentas e autopeças", oferta="Orçamento rápido e catálogo no WhatsApp + produtos e fotos no Google",
        gancho="O cliente manda a lista de material ou a foto da peça e quer preço rápido. Quem responde primeiro leva o pedido.",
        mostrar="Mostrem o fluxo: cliente manda a lista, recebe o orçamento organizado e confirma o pedido.",
        pergunta="Quantos orçamentos vocês fazem por dia no WhatsApp, e quantos voltam?"),
    "mercado": dict(rotulo="Mercados e congelados", oferta="Ofertas da semana no WhatsApp + pedido por mensagem",
        gancho="Lista de ofertas no WhatsApp e pedido para entrega fazem o cliente do bairro voltar mais vezes.",
        mostrar="Mostrem uma lista de transmissão de ofertas e o perfil do Google sem link.",
        pergunta="Vocês já mandam ofertas pelo WhatsApp? Para quantos clientes?"),
    "varejo": dict(rotulo="Lojas, presentes e moda", oferta="Catálogo no WhatsApp + Instagram ligado ao Google + anúncio local de Natal",
        gancho="Dezembro é mês de presente. Catálogo no WhatsApp e no Instagram, com encomenda e entrega, vende para quem não pode ir até a loja.",
        mostrar="Mostrem um catálogo do WhatsApp Business montado com cinco produtos tirados do Instagram deles.",
        pergunta="Quanto das vendas de dezembro passado veio por mensagem?"),
    "outro": dict(rotulo="Outros", oferta="Google e WhatsApp em ordem",
        gancho="Quem procura no Google decide pelas fotos, pelas avaliações e pela facilidade de chamar no WhatsApp.",
        mostrar="Mostrem o perfil deles ao lado do concorrente mais próximo.",
        pergunta="Hoje, de onde vêm os clientes novos?"),
}


def _segmento(a):
    s = f'{a["categoria"]} {a["nome"]}'
    for k, rx in SEGS:
        if re.search(rx, a["categoria"], re.I):
            return k
    for k, rx in SEGS:
        if re.search(rx, s, re.I):
            return k
    return "outro"


def segmento(a):
    k = _segmento(a)
    if k != "restaurante":
        return k
    # categoria genérica ("Restaurante", "Lanchonete"): o horário de sábado decide entre almoço e pedido da tarde/noite
    abre, fecha = a.get("sab_abre"), a.get("sab_fecha")
    if fecha is not None and fecha <= 16:
        return k
    if (a.get("bloco") == "noite" or (abre is not None and abre >= 15) or re.search(dict(SEGS)["noite"], a["nome"], re.I)
            or (re.search(r"fast-food|lanchonete", a["categoria"], re.I) and fecha is not None and fecha >= 21)):
        return "noite"
    return k


def nome_limpo(n):
    n = n.strip().strip("’'\"").strip()
    partes = [p.strip() for p in n.split(" | ")]
    return partes[0], (" · ".join(partes[1:]) if len(partes) > 1 else "")


def hfmt(hh, mm):
    return f"{int(hh)}h" + (f"{int(mm):02d}" if int(mm) else "")


def sab_fmt(txt, presumido=False):
    if not txt:
        return "não informado"
    if "24 horas" in txt:
        return "24 horas"
    pares = re.findall(r"(\d{1,2}):(\d{2})–(\d{1,2}):(\d{2})", txt)
    if not pares:
        return txt
    return " e ".join(f"{hfmt(a, b)}–{hfmt(c, d)}" for a, b, c, d in pares)


def eta_fmt(m):
    m = int(round(m / 5) * 5)
    return f"{m // 60}h{m % 60:02d}"


def nota_fmt(n):
    return f"{n:.1f}".replace(".", ",") if n is not None else "–"


def num(n):
    return f"{n:,}".replace(",", ".")


def link(a):
    m = re.search(r"!19s(ChIJ[\w-]+)", a["url"])
    if not m:
        return a["url"]
    return f'https://www.google.com/maps/search/?api=1&query={a["lat"]:.6f},{a["lng"]:.6f}&query_place_id={m.group(1)}'


LAC = {
    "sem_dono": ("Perfil sem dono", "O Google mostra “Reivindicar esta empresa”: ninguém administra o perfil, responde avaliação ou corrige horário."),
    "sem_links": ("Sem site nem Instagram", "Quem acha no Google não tem link para o WhatsApp, o Instagram ou um site."),
    "sem_instagram": ("Instagram fora do Google", "O perfil tem link, mas o Instagram não aparece."),
    "sem_horario": ("Sem horário no Google", "O perfil não mostra horário de funcionamento: no sábado, quem procura não sabe se está aberto."),
    "poucas_avaliacoes": ("Poucas avaliações", "Com menos de 30 avaliações, perde para o concorrente na busca e na confiança."),
}
# por que a abertura funciona, pela lacuna principal
PORQUE = {
    "sem_dono": "Assumir o perfil é grátis e o dono entende na hora: a conversa começa sem falar de preço.",
    "sem_horario": "Horário é o que mais se procura no sábado; sem ele, o cliente vai para quem aparece como “Aberto agora”.",
    "sem_links": "É a lacuna mais fácil de mostrar no celular: abram o perfil e procurem o botão do WhatsApp.",
    "sem_instagram": "O dono já investe no Instagram; ligar ao Google é um ajuste rápido que ele vê na hora.",
    "nota_baixa": "Nota abaixo de 4 afasta cliente novo; responder as avaliações e pedir avaliação no balcão é o que mais recupera.",
    "poucas_avaliacoes": "Com poucas avaliações, perde no mapa para o vizinho; um QR code de avaliação no balcão muda isso em semanas.",
    "nenhuma": "Perfil em ordem: o assunto passa a ser responder rápido no WhatsApp e trazer cliente novo.",
}


def lacuna_principal(a):
    l = a["lacunas"]
    if (a["nota"] or 5) < 4.0:
        return "nota_baixa"
    for k in ("sem_dono", "sem_horario", "sem_links", "sem_instagram", "poucas_avaliacoes"):
        if k in l:
            return k
    return "nenhuma"


def gancho_frase(a):
    base = f"Vi que vocês têm nota {nota_fmt(a['nota'])} com {num(a['avaliacoes'])} avaliações no Google"
    l = a["lacunas"]
    k = lacuna_principal(a)
    if k == "nota_baixa":
        return (f"Vi que vocês têm {num(a['avaliacoes'])} avaliações no Google, mas a nota está em {nota_fmt(a['nota'])}. "
                "Quem cuida das avaliações aqui?")
    if k == "sem_dono":
        if "sem_horario" in l:
            return base + ", mas o perfil está sem dono e nem mostra o horário: quem procura no sábado não sabe se vocês estão abertos."
        return base + ", mas o perfil está sem dono: qualquer pessoa pode mudar as informações."
    if k == "sem_horario":
        return base + ", mas o perfil não mostra o horário: quem procura no sábado não sabe se vocês estão abertos."
    if k == "sem_links":
        return base + ", mas quem acha vocês lá não tem link para o WhatsApp nem para o Instagram."
    if k == "sem_instagram":
        return base + ", mas o Instagram de vocês não aparece no perfil."
    if k == "poucas_avaliacoes":
        return f"Vi que vocês têm nota {nota_fmt(a['nota'])}, mas só {a['avaliacoes']} avaliações no Google: dá para passar os concorrentes daqui."
    return base + ". O perfil está bem cuidado. Quem responde o WhatsApp de vocês?"


def motivos(a, aval_ind, extra, cn):
    m = []
    av = a["avaliacoes"]
    pct = round(100 * bisect.bisect_left(aval_ind, av) / len(aval_ind))
    if av >= 100:
        m.append(f"Tem {num(av)} avaliações (nota {nota_fmt(a['nota'])}), mais que {pct}% dos {len(aval_ind)} comércios independentes analisados na área.")
    elif av >= 30 and pct >= 60:
        m.append(f"Nota {nota_fmt(a['nota'])} com {av} avaliações, mais que {pct}% dos comércios analisados na área.")
    elif av >= 30:
        m.append(f"Nota {nota_fmt(a['nota'])} com {av} avaliações: clientela fiel e ainda pouca vitrine.")
    else:
        m.append(f"Nota {nota_fmt(a['nota'])} com só {av} avaliações: serviço bem avaliado e pouca vitrine.")
    lac = [k for k in a["lacunas"] if k != "poucas_avaliacoes"]
    if lac:
        m.append(LAC[lac[0]][1])
    if len(lac) > 1 and lac[1] == "sem_horario":
        m.append("Também não mostra o horário de funcionamento no Google.")
    if extra.get("falta_telefone"):
        m.append("O perfil não tem nem telefone.")
    elif av >= 30 and extra.get("respostas_dono", 0) == 0 and "sem_dono" not in a["lacunas"]:
        m.append("As avaliações em destaque estão sem resposta do dono.")
    if cn and cn.get("inicio", "") >= "20250101":
        m.append(f"Aberto em {mes_ano(cn['inicio'])}, segundo a Receita: negócio novo, ainda montando a clientela.")
    if a["prio"] == 3:
        m.append("Segmento de ticket alto, que costuma investir para atrair cliente.")
    elif a["prio"] == 2:
        m.append("Segmento que vende por WhatsApp e encomenda.")
    return m[:4]


MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def mes_ano(d):
    return f"{MESES[int(d[4:6]) - 1]}/{d[:4]}"


doc = {}
for area, v in R.items():
    if area == "blocos_dia":
        continue
    aval = sorted(v["aval_ind"])
    itens = []
    for grupo in ("rota", "reserva", "fora"):
        for a in v[grupo]:
            f = F.get(a["url"], {})
            fa = FA.get(a["url"], {})
            cn = C.get(a["url"])
            titulo, sub = nome_limpo(a["nome"])
            seg = segmento(a)
            e = {
                "area": area, "grupo": grupo, "classe": a["classe"], "rank": a["rank"], "seq": a.get("seq"),
                "nome": titulo, "sub": sub, "categoria": a["categoria"], "seg": seg, "seg_rotulo": SEG_INFO[seg]["rotulo"],
                "nota": a["nota"], "nota_txt": nota_fmt(a["nota"]), "avaliacoes": a["avaliacoes"], "aval_txt": num(a["avaliacoes"]),
                "sab": sab_fmt(a["sab_txt"]), "sab_presumido": a.get("horario_presumido", False),
                "fecha_cedo": a["fecha_cedo"], "noite": a["bloco"] == "noite",
                "eta": eta_fmt(a["eta_min"]) if a.get("eta_min") else None, "dist_ant_m": a.get("dist_ant_m"),
                "perto_de": a.get("perto_de"), "perto_m": a.get("perto_m"), "motivo_fora": a.get("motivo_fora"),
                "endereco": (f.get("endereco_completo") or a["endereco"]).replace(", Brasil", "").replace(" - GO", ""),
                "lat": a["lat"], "lng": a["lng"], "link": link(a), "trecho": a.get("trecho"),
                "lacunas": [{"k": k, "rotulo": LAC[k][0], "texto": LAC[k][1]} for k in a["lacunas"]],
                "falta_telefone": f.get("falta_telefone", False), "respostas_dono": f.get("respostas_dono"),
                "fotos": f.get("fotos"), "topicos": [t for t in f.get("topicos", []) if len(t[0]) >= 3 and t[1] >= 3 and t[0].lower() not in ("nota",)][:4],
                "citacao": (f.get("citacoes") or [None])[0], "img": f.get("img"), "fachada": fa.get("img"),
                "pontos": a["pontos"], "score": a["score"], "motivos": motivos(a, aval, f, cn),
                "gancho_frase": gancho_frase(a), "porque": PORQUE[lacuna_principal(a)],
                "bloco_rota": a.get("bloco_rota"), "eta_min": a.get("eta_min"), "horario_iv": a.get("iv"),
                "pos_txt": f"{a['rank']}º de {v['total_candidatos']}", "cnpj": ({"inicio": mes_ano(cn["inicio"]), "ano": int(cn["inicio"][:4]), "mei": cn["mei"],
                                                           "cnae": cn["cnae_desc"]} if cn else None),
                "instagram": a["instagram"], "site_proprio": a["site_proprio"],
            }
            itens.append(e)
    doc[area] = {"titulo": v["titulo"], "centro": v["centro"], "janela": v["janela"], "dist_km": v["dist_km"],
                 "blocos": v["blocos"], "min_av": v.get("min_av"), "n_20mais": v.get("n_20mais"), "n_aval_ind": len(aval),
                 "fim": eta_fmt(v["fim_min"]), "itens": itens, "n_independentes": v["n_independentes"],
                 "total_candidatos": v["total_candidatos"], "pontos_ind": v["pontos_ind"]}
CURTO = {'padaria': 'Natal e Ano-Novo trazem encomenda de torta, chester e ceia. Com cardápio e prazo no WhatsApp, nenhuma encomenda se perde.', 'noite': 'Pedido pelo app de entrega paga comissão. Pedido direto no WhatsApp, com cardápio e resposta automática, fica com a margem inteira.', 'beleza': 'Sábado é o dia mais cheio: sejam rápidos. A dor é o horário vazio de terça e quarta e o cliente que falta sem avisar.', 'academia': 'Janeiro é mês de matrícula. Quem começa em dezembro, com pré-matrícula e plano de verão, sai na frente.', 'otica': 'Dezembro tem 13º e procura por óculos de sol. Quem busca “ótica perto de mim” escolhe pelas fotos e avaliações.', 'saude': 'Paciente marca com quem responde primeiro. Mensagem da noite ou do domingo espera até o dia seguinte.', 'restaurante': 'Almoço vive de cliente do bairro. Cardápio do dia no WhatsApp e no Google traz o cliente antes do meio-dia.', 'celular': 'Conserto começa com “quanto fica a tela?”. Quem responde o orçamento na hora fecha o serviço.', 'construcao': 'O cliente manda a lista ou a foto da peça e quer preço rápido. Quem responde primeiro leva o pedido.', 'pet': 'Vacina, vermífugo e banho são receita recorrente que hoje depende da memória do dono do animal.', 'estetica': 'Fim de ano é época de procedimento para festa e férias. Quem não responde na hora perde a cliente.', 'mercado': 'Ofertas da semana no WhatsApp e pedido para entrega fazem o cliente do bairro voltar mais vezes.', 'varejo': 'Dezembro é mês de presente. Catálogo no WhatsApp e no Instagram vende para quem não pode ir até a loja.', 'outro': 'Quem procura no Google decide pelas fotos, pelas avaliações e pela facilidade de chamar no WhatsApp.'}
for _k, _v in SEG_INFO.items():
    _v["gancho_c"] = CURTO[_k]
doc["segmentos"] = SEG_INFO
doc["blocos_dia"] = R["blocos_dia"]
json.dump(doc, open(out_p, "w"), ensure_ascii=False)
for area in ("pedro", "atheneu"):
    its = doc[area]["itens"]
    print(area, {g: sum(1 for i in its if i["grupo"] == g) for g in ("rota", "reserva", "fora")},
          "cnpj", sum(1 for i in its if i["cnpj"]), "segs", sorted({i["seg"] for i in its}))
ex = [i for i in doc["pedro"]["itens"] if i["grupo"] == "rota"][:2]
print(json.dumps([{k: ex[0][k] for k in ("nome", "sub", "sab", "eta", "motivos", "gancho_frase", "cnpj", "topicos", "citacao", "seg_rotulo", "link")}], ensure_ascii=False, indent=1))
