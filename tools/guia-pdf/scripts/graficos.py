"""Gráficos estáticos em SVG (px CSS) seguindo as regras do skill de dataviz:
barras finas com ponta arredondada de 4px e base reta, grade recessiva, rótulo seletivo, legenda para 2+ séries."""
INK, INK2, GRID, BASE, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#fbfaf6"
FONT = "font-family:'Instrument Sans',sans-serif"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def barra(x, y, w, h, cor, r=4):
    """Barra horizontal: base reta à esquerda, ponta arredondada (4px) à direita."""
    if w <= 0:
        return ""
    r = min(r, w, h / 2)
    return (f'<path d="M{x:.1f},{y:.1f}h{w - r:.1f}a{r},{r} 0 0 1 {r},{r}v{h - 2 * r:.1f}a{r},{r} 0 0 1 {-r},{r}h{-(w - r):.1f}z" fill="{cor}"/>')


def hbar(linhas, largura=320, rot_w=118, barra_h=14, gap=10, vmax=None, fmt=lambda v: f"{v}", ticks=None, titulo_eixo=None):
    """linhas: [(rotulo, valor, cor)]"""
    vmax = vmax or max(v for _, v, _ in linhas) * 1.12
    plot_w = largura - rot_w - 34
    h = len(linhas) * (barra_h + gap) + 26
    s = [f'<svg width="{largura}" height="{h}" viewBox="0 0 {largura} {h}" style="{FONT}">']
    if ticks:
        for t in ticks:
            x = rot_w + plot_w * t / vmax
            s.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{h - 22}" stroke="{GRID}" stroke-width="1"/>')
            s.append(f'<text x="{x:.1f}" y="{h - 8}" font-size="9" fill="{INK2}" text-anchor="middle" style="font-family:\'JetBrains Mono\',monospace">{fmt(t)}</text>')
    s.append(f'<line x1="{rot_w}" x2="{rot_w}" y1="0" y2="{h - 22}" stroke="{BASE}" stroke-width="1"/>')
    for i, (rot, v, cor) in enumerate(linhas):
        y = 4 + i * (barra_h + gap)
        w = plot_w * v / vmax
        s.append(f'<text x="{rot_w - 8}" y="{y + barra_h / 2}" font-size="11" fill="{INK}" text-anchor="end" dominant-baseline="central">{esc(rot)}</text>')
        s.append(barra(rot_w + 1, y, w, barra_h, cor))
        s.append(f'<text x="{rot_w + w + 6:.1f}" y="{y + barra_h / 2}" font-size="11" font-weight="600" fill="{INK}" dominant-baseline="central">{esc(fmt(v))}</text>')
    s.append("</svg>")
    return "".join(s)


def legenda(itens, tam=10.5):
    return '<div class="leg">' + "".join(f'<span><i style="background:{c}"></i>{esc(n)}</span>' for n, c in itens) + "</div>"


def agrupado(categorias, series, largura=340, rot_w=150, barra_h=11, gap_in=2, gap_grp=14, vmax=100, fmt=lambda v: f"{v}%"):
    """categorias: [rotulo]; series: [(nome, cor, [valores])] — barras agrupadas, legenda fica fora (HTML)."""
    n = len(series)
    grp_h = n * barra_h + (n - 1) * gap_in
    plot_w = largura - rot_w - 36
    h = len(categorias) * (grp_h + gap_grp) + 4
    s = [f'<svg width="{largura}" height="{h}" viewBox="0 0 {largura} {h}" style="{FONT}">']
    s.append(f'<line x1="{rot_w}" x2="{rot_w}" y1="0" y2="{h - gap_grp + 6}" stroke="{BASE}" stroke-width="1"/>')
    for i, cat in enumerate(categorias):
        y0 = 2 + i * (grp_h + gap_grp)
        linhas = cat.split("\n")
        for k, ln in enumerate(linhas):
            s.append(f'<text x="{rot_w - 8}" y="{y0 + grp_h / 2 + (k - (len(linhas) - 1) / 2) * 12.5}" font-size="10.5" fill="{INK}" text-anchor="end" dominant-baseline="central">{esc(ln)}</text>')
        for j, (nome, cor, vals) in enumerate(series):
            y = y0 + j * (barra_h + gap_in)
            w = plot_w * vals[i] / vmax
            s.append(barra(rot_w + 1, y, w, barra_h, cor, r=3))
            s.append(f'<text x="{rot_w + w + 5:.1f}" y="{y + barra_h / 2}" font-size="10" font-weight="600" fill="{INK}" dominant-baseline="central">{esc(fmt(vals[i]))}</text>')
    s.append("</svg>")
    return "".join(s)


def segmentada(linhas, cats, largura=640, rot_w=120, alt=28, gap=16):
    """Barra segmentada alta (28px) por linha. linhas: [(rotulo, sub, [valores])]; cats: [(nome, cor, cor_texto)]."""
    h = len(linhas) * (alt + gap) + 2
    plot_w = largura - rot_w
    s = [f'<svg width="{largura}" height="{h}" viewBox="0 0 {largura} {h}" style="{FONT}">']
    for i, (rot, sub, vals) in enumerate(linhas):
        y = i * (alt + gap) + 1
        tot = sum(vals)
        s.append(f'<text x="0" y="{y + alt / 2 - 6}" font-size="11.5" font-weight="600" fill="{INK}" dominant-baseline="central">{esc(rot)}</text>')
        s.append(f'<text x="0" y="{y + alt / 2 + 8}" font-size="9.5" fill="{INK2}" dominant-baseline="central">{esc(sub)}</text>')
        x = rot_w
        for v, (nome, cor, tc) in zip(vals, cats):
            if v <= 0:
                continue
            w = plot_w * v / tot - 2
            s.append(f'<rect x="{x:.1f}" y="{y}" width="{max(w, 0.5):.1f}" height="{alt}" rx="4" fill="{cor}"/>')
            pct = round(100 * v / tot)
            lbl = f"{pct}%"
            if w > len(lbl) * 7 + 10:
                s.append(f'<text x="{x + 7:.1f}" y="{y + alt / 2}" font-size="11" font-weight="600" fill="{tc}" dominant-baseline="central">{lbl}</text>')
            x += w + 2
    s.append("</svg>")
    return "".join(s)
