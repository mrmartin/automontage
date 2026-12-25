"""Helpers for the slides, in two languages from one source. set_lang('en'|'cs') first; t(en, cs) picks the text."""
import re

import numpy as np

INK, PAPER, BODY, MUTED, RULE = '#0E2433', '#F4F2EC', '#3D4C59', '#62707B', '#C9D2D6'
BLUE, BLUE_L, ORANGE, ORANGE_L, DEEP = '#2B6FA6', '#8CC0E4', '#C8641E', '#F0A765', '#1D4F78'
GREY = '#8FA3AE'
SERIF = "font-family:'Fraunces',Georgia,serif"
NB = '\u00a0'                                                  # space that does not break
LANG = 'en'
OUT = None
MISSING = []


def set_lang(lang, out):
    global LANG, OUT
    LANG, OUT = lang, out


def t(en, cs=None):
    if cs is None:
        MISSING.append(en[:60])
        cs = en
    return en if LANG == 'en' else cs


def n(v, d=0, sign=False):
    """A number the way the language writes it: 1,234.5 / 1 234,5, true minus sign."""
    v = float(v)
    r = round(v, d)
    s = f'{abs(r):,.{max(d, 0)}f}'
    if LANG == 'cs':
        s = s.replace(',', NB).replace('.', ',')
    return ('−' if r < 0 else ('+' if sign and r > 0 else '')) + s


def pct(v, d=0, sign=False):
    return n(v, d, sign) + NB + '%'


def czk(mil, d=None):
    """Money given in million CZK, in words."""
    if abs(mil) >= 1000:
        b = mil / 1000
        return n(b, (1 if b < 10 else 0) if d is None else d) + NB + t('billion CZK', 'mld. Kč')
    return n(mil, 0 if d is None else d) + NB + t('million CZK', 'mil. Kč')


def lab(x, y, text, cls='lab', align='left', w=None, style='', color=None):
    if w is None:
        w = max(40, int(len(text) * 14.5) + 8)
    left = x if align == 'left' else (x - w if align == 'right' else x - w / 2)
    c = f'color:{color};' if color else ''
    return (f'<p class="{cls}" style="position:absolute;left:{left:.0f}px;top:{y - 15:.0f}px;width:{w:.0f}px;'
            f'text-align:{align};{c}{style}">{text}</p>\n')


def svg(x, y, w, h, inner, label, cls='fadein', i=2):
    return (f'<svg class="{cls}" style="position:absolute;left:{x:.0f}px;top:{y:.0f}px;--i:{i}" width="{w:.0f}" height="{h:.0f}" '
            f'viewBox="0 0 {w:.0f} {h:.0f}" aria-label="{label}">{inner}</svg>\n')


def box(x, y, w, h, color, i=None, r='0', extra=''):
    c = f' class="rise"' if i is not None else ''
    a = f'--i:{i};' if i is not None else ''
    return f'<div{c} style="{a}position:absolute;left:{x:.0f}px;top:{y:.0f}px;width:{max(w, 0):.0f}px;height:{h:.0f}px;background:{color};border-radius:{r};{extra}"></div>\n'


def text(x, y, w, s, cls='', style='', i=None):
    c = (cls + (' rise' if i is not None else '')).strip()
    a = f'--i:{i};' if i is not None else ''
    return f'<p{f" class={chr(34)}{c}{chr(34)}" if c else ""} style="{a}position:absolute;left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;{style}">{s}</p>\n'


def header(eyebrow, title, lead=None):
    s = f'<p class="eyebrow">{eyebrow}</p>\n<h2>{title}</h2>\n'
    return s + (f'<p class="lead">{lead}</p>\n' if lead else '')


def table(rows, widths, x=None, y=None, w=1664, size=26, hl=(), i=1, align=None):
    """rows[0] is the heading. hl: indices of highlighted rows. align: per column 'r' for right."""
    al = align or 'l' * len(widths)
    pos = f'position:absolute;left:{x}px;top:{y}px;' if x is not None else 'margin-top:40px;'
    s = f'<div class="rise" style="--i:{i};{pos}width:{w}px"><table style="width:{w}px;font-size:{size}px">\n'
    for k, r in enumerate(rows):
        s += f'<tr{" style=%sbackground:#E3EEF6%s" % (chr(34), chr(34)) if k in hl else ""}>'
        for j, c in enumerate(r):
            st = (f'width:{widths[j]}px;' if k == 0 and widths[j] else '') + ('text-align:right;' if al[j] == 'r' else 'text-align:left;padding-left:36px;' if j and al[j - 1] == 'r' else 'text-align:left;') + ('font-weight:600;' if j == 0 and k else '')
            tag = 'th' if k == 0 else 'td'
            s += f'<{tag}{f" style={chr(34)}{st}{chr(34)}" if st else ""}>{c}</{tag}>'
        s += '</tr>\n'
    return s + '</table></div>\n'


def legend(x, y, items, vertical=True, w=600, gap=10):
    s = f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;display:flex;flex-direction:{"column" if vertical else "row"};gap:{gap}px">\n'
    for c, tx in items:
        s += (f'<div style="display:flex;flex-direction:row;align-items:center;gap:12px"><div style="width:26px;height:26px;flex:none;border-radius:6px;background:{c}"></div>'
              f'<p class="lab" style="color:{INK}">{tx}</p></div>\n')
    return s + '</div>\n'


def img(src, alt, x, y, w, h, i=1):
    return (f'<img class="fadein" src="{src}" alt="{alt}" style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h:.0f}px;object-fit:contain;--i:{i}">\n')


UNIT = r'(?:%|km²|km|m³/s|m³|mm|mg/l|t/ha|t|ha|l/s|°C|CZK|Kč|mil\.|mld\.|million|billion|days?|dn[íyů]|years?|let)(?![\w])'


def bind(html):
    """Keeps numbers with their units, and in Czech one-letter prepositions with the next word, on one line (text nodes only)."""
    def fix(x):
        x = re.sub(r'(?<=\d) (?=\d{3}(?!\d))', NB, x) if LANG == 'cs' else x
        x = re.sub(r'(?<=\d) (?=' + UNIT + ')', NB, x)
        x = re.sub(r'(?<=mil\.|mld\.) (?=Kč|m³|CZK|lidí|people)', NB, x)
        x = re.sub(r'(?<=\d)–(?=\d)', '\u2060–\u2060', x)                                     # ranges stay in one piece
        return re.sub(r'(?<![\w])([ksvzouaiKSVZOUAI]) (?=\w)', lambda m: m.group(1) + NB, x) if LANG == 'cs' else x
    return ''.join(q if q.startswith('<') else fix(q) for q in re.split(r'(<[^>]*>)', html))


def section(id_, body, cls='', notes='', transition='fade', source=None):
    c = cls + (' foot' if source else '')
    s = f'<section id="{id_}" class="{c.strip()}" data-transition="{transition}">\n{body}\n'
    if source:
        s += f'<p class="source">{source}</p>\n'
    if notes:
        s += f'<aside>{notes}</aside>\n'
    s += '</section>\n'
    with open(OUT + id_ + '.html', 'w') as f:
        f.write(bind(s))


class Axis:
    def __init__(self, x0, x1, y0, y1, X0, X1, Y0, Y1):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1        # data range
        self.X0, self.X1, self.Y0, self.Y1 = X0, X1, Y0, Y1        # pixels inside the svg (Y0 bottom)

    def X(self, v):
        return self.X0 + (v - self.x0) / (self.x1 - self.x0) * (self.X1 - self.X0)

    def Y(self, v):
        return self.Y0 - (v - self.y0) / (self.y1 - self.y0) * (self.Y0 - self.Y1)


def path(xs, ys, ax):
    pts = [(ax.X(x), ax.Y(y)) for x, y in zip(xs, ys) if np.isfinite(y)]
    return 'M' + ' L'.join(f'{a:.1f} {b:.1f}' for a, b in pts)
