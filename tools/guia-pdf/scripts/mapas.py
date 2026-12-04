"""Mapas vetoriais (SVG) a partir do OpenStreetMap: rota com paradas numeradas e capa."""
import math, re

CLASSE = {
    "motorway": 0, "trunk": 0, "motorway_link": 2, "trunk_link": 2, "primary": 1, "primary_link": 2,
    "secondary": 1, "secondary_link": 2, "tertiary": 2, "tertiary_link": 3, "unclassified": 3,
    "residential": 3, "living_street": 3, "pedestrian": 3,
}


class Proj:
    def __init__(self, bbox, w, h):
        (s, wl, n, e) = bbox
        self.lat0 = (s + n) / 2
        self.kx = math.cos(math.radians(self.lat0))
        sx = w / ((e - wl) * self.kx)
        sy = h / (n - s)
        self.k = min(sx, sy)
        cx, cy = (wl + e) / 2, (s + n) / 2
        self.cx, self.cy, self.w, self.h = cx, cy, w, h

    def __call__(self, lat, lng):
        return (self.w / 2 + (lng - self.cx) * self.kx * self.k, self.h / 2 - (lat - self.cy) * self.k)

    def m_por_px(self):
        return 111320 / self.k


def _d(pts):
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def _clip_ok(pts, w, h, pad=40):
    return any(-pad <= x <= w + pad and -pad <= y <= h + pad for x, y in pts)


def ruas_svg(ways, P, w, h, estilo):
    """estilo: dict classe -> (cor, largura). Devolve paths agrupados por classe + parques + água."""
    grupos = {}
    agua, parque = [], []
    for e in ways:
        t = e["tags"]
        pts = [P(g["lat"], g["lon"]) for g in e.get("geometry", [])]
        if len(pts) < 2 or not _clip_ok(pts, w, h):
            continue
        hw = t.get("highway")
        if hw in CLASSE:
            grupos.setdefault(CLASSE[hw], []).append(_d(pts))
        elif t.get("waterway"):
            agua.append(_d(pts))
        elif t.get("leisure") in ("park", "garden") or t.get("landuse") in ("forest", "grass", "recreation_ground") or t.get("natural") in ("wood", "water"):
            if pts[0] == pts[-1] or len(pts) > 3:
                parque.append(_d(pts) + "Z")
    out = []
    if parque and estilo.get("parque"):
        out.append(f'<path d="{"".join(parque)}" fill="{estilo["parque"]}" stroke="none"/>')
    if agua and estilo.get("agua"):
        out.append(f'<path d="{"".join(agua)}" fill="none" stroke="{estilo["agua"]}" stroke-width="{estilo.get("agua_w", 1.6)}" stroke-linecap="round" stroke-linejoin="round"/>')
    for c in (3, 2, 1, 0):
        if c in grupos and c in estilo:
            cor, lw = estilo[c]
            out.append(f'<path d="{"".join(grupos[c])}" fill="none" stroke="{cor}" stroke-width="{lw}" stroke-linecap="round" stroke-linejoin="round"/>')
    return "\n".join(out)


def abrevia(nome):
    n = re.sub(r"^Avenida ", "Av. ", nome)
    n = re.sub(r"^Rua ", "R. ", n)
    n = re.sub(r"^Alameda ", "Al. ", n)
    n = re.sub(r"^Praça ", "Pç. ", n)
    return n


def rotulos_ruas(ways, P, w, h, evitar, cor, tam=8.2, maxn=12, classes=("primary", "secondary", "tertiary", "trunk"), uid="r"):
    """Coloca nomes das vias principais ao longo do traçado, evitando pinos e outros rótulos."""
    por_nome = {}
    for e in ways:
        t = e["tags"]
        if t.get("highway") not in classes or not t.get("name"):
            continue
        pts = [P(g["lat"], g["lon"]) for g in e.get("geometry", [])]
        pts = [p for p in pts]
        if len(pts) < 2:
            continue
        por_nome.setdefault(t["name"], []).append(pts)
    cands = []
    for nome, segs in por_nome.items():
        for pts in segs:
            # trecho dentro do quadro
            dentro = [p for p in pts if 12 < p[0] < w - 12 and 12 < p[1] < h - 12]
            if len(dentro) < 2:
                continue
            L = sum(math.dist(a, b) for a, b in zip(dentro, dentro[1:]))
            cands.append((L, nome, dentro))
    cands.sort(key=lambda c: -c[0])
    usados, ocup, out, defs = set(), [], [], []
    for L, nome, pts in cands:
        if nome in usados or len(usados) >= maxn:
            continue
        txt = abrevia(nome)
        larg = len(txt) * tam * 0.55 + 10
        if L < larg + 20:
            continue
        # pega o miolo do trecho com o comprimento do rótulo
        acc = [0.0]
        for a, b in zip(pts, pts[1:]):
            acc.append(acc[-1] + math.dist(a, b))
        meio = acc[-1] / 2
        ini, fim = meio - larg / 2, meio + larg / 2
        amostra = []
        for k in range(9):
            s = ini + (fim - ini) * k / 8
            for i in range(1, len(acc)):
                if acc[i] >= s:
                    f = (s - acc[i - 1]) / max(acc[i] - acc[i - 1], 1e-6)
                    amostra.append((pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f))
                    break
        if len(amostra) < 5:
            continue
        # curva demais? descarta
        ang = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(amostra, amostra[1:])]
        if max(ang) - min(ang) > 0.9 and abs(max(ang) - min(ang)) < 5.4:
            continue
        if any(math.dist(p, q) < r for p in amostra for (q, r) in evitar) or any(math.dist(p, q) < 14 for p in amostra for q in ocup):
            continue
        sub = [p for p in pts]
        # direção legível: da esquerda para a direita
        if amostra[0][0] > amostra[-1][0]:
            sub = sub[::-1]
            acc2 = [0.0]
            for a, b in zip(sub, sub[1:]):
                acc2.append(acc2[-1] + math.dist(a, b))
        pid = f"{uid}{len(defs)}"
        defs.append(f'<path id="{pid}" d="{_d(sub)}"/>')
        out.append(f'<text class="rua" font-size="{tam}" fill="{cor}"><textPath href="#{pid}" startOffset="50%" text-anchor="middle" dominant-baseline="central">{txt}</textPath></text>')
        usados.add(nome)
        ocup.extend(amostra)
    return "<defs>" + "".join(defs) + "</defs>" + "".join(out), ocup


def espalha(pts, raio, iters=400, ancora=0.06):
    """Afasta marcadores sobrepostos; devolve posições deslocadas (com âncora na posição real)."""
    pos = [list(p) for p in pts]
    for _ in range(iters):
        mov = False
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                dx, dy = pos[j][0] - pos[i][0], pos[j][1] - pos[i][1]
                d = math.hypot(dx, dy)
                lim = raio[i] + raio[j] + 1.2
                if d < lim:
                    if d < 1e-3:
                        dx, dy, d = 0.7, 0.7, 1.0
                    push = (lim - d) / 2
                    ux, uy = dx / d, dy / d
                    pos[i][0] -= ux * push; pos[i][1] -= uy * push
                    pos[j][0] += ux * push; pos[j][1] += uy * push
                    mov = True
        for i, p in enumerate(pts):
            pos[i][0] += (p[0] - pos[i][0]) * ancora
            pos[i][1] += (p[1] - pos[i][1]) * ancora
        if not mov:
            break
    return pos
