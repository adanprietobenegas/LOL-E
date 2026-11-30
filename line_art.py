"""Emblema de tu línea en la selección: un mapa esquemático con tu zona encendida, dibujado solo con Pillow.

Todo se define en una rejilla de 100 x 100, se pinta a 4x y se reduce con LANCZOS. `t` va de 0 a 1 (animación de
entrada); t=1 es el estado final. Dibujo propio: no reproduce los iconos oficiales del juego.
"""
import math

from PIL import Image, ImageDraw

ROLES = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")
SS = 4


# ---- utilidades ----
def _mix(a, b, k):
    return tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def _ease(t):
    return 1 - (1 - t) ** 3


def _span(t, start, end):
    """Avance suavizado (0..1) de un tramo de la animación."""
    return _ease(min(1.0, max(0.0, (t - start) / (end - start))))


def _bez(*p, n=40):
    """Curva de Bézier (cuadrática o cúbica) como lista de puntos."""
    out = []
    for i in range(n + 1):
        u = i / n
        q = list(p)
        while len(q) > 1:
            q = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u) for a, b in zip(q, q[1:])]
        out.append(q[0])
    return out


def _cut(pts, k):
    """Primera fracción `k` (por longitud) de una línea quebrada."""
    if k >= 1:
        return list(pts)
    if k <= 0:
        return []
    lens = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    left, out = sum(lens) * k, [pts[0]]
    for a, b, n in zip(pts, pts[1:], lens):
        if n >= left:
            u = left / n if n else 0
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
            break
        out.append(b)
        left -= n
    return out


class _Pen:
    def __init__(self, size):
        self.S = size * SS
        self.small = size < 40   # por debajo, se omiten detalles que solo harían ruido
        self.u = self.S / 100.0
        self.im = Image.new("RGBA", (self.S, self.S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.heavy = 1.0 + max(0.0, min(1.0, (56 - size) / 28)) * .28   # en pequeño, trazos algo más gruesos

    def _p(self, pts):
        return [(x * self.u, y * self.u) for x, y in pts]

    def dot(self, x, y, r, color):
        u = self.u
        self.d.ellipse(((x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u), fill=color + (255,))

    def stroke(self, pts, w, color, k=1.0):
        """Trazo de extremos y uniones redondos."""
        pts = _cut(pts, k)
        if len(pts) < 2:
            return
        w *= self.heavy
        dense = self._p(pts)
        self.d.line(dense, fill=color + (255,), width=max(1, round(w * self.u)))
        for x, y in pts:
            self.dot(x, y, w / 2, color)

    def poly(self, pts, color):
        self.d.polygon(self._p(pts), fill=color + (255,))

    def tile(self, bg, border):
        w = max(SS, round(1.6 * self.u))
        self.d.rounded_rectangle((0, 0, self.S - 1, self.S - 1), radius=round(22 * self.u), fill=bg + (255,),
                                 outline=border + (255,), width=w)

    def done(self, size):
        # Reducción con alfa premultiplicado: sin halos oscuros en el borde sobre tema claro.
        return self.im.convert("RGBa").resize((size, size), Image.LANCZOS).convert("RGBA")


# ---- el mapa ----
def _lane(role):
    if role == "TOP":
        return [(23, 66), (23, 36)] + _bez((23, 36), (23, 23), (36, 23), n=16) + [(66, 23)]
    if role == "MIDDLE":
        return [(31, 69), (69, 31)]
    return [(34, 77), (64, 77)] + _bez((64, 77), (77, 77), (77, 64), n=16) + [(77, 34)]


def _mapa(p, role, accent, dim, bg, border, t):
    p.tile(bg, border)
    faint = _mix(bg, dim, .34)
    for name in ("TOP", "BOTTOM") if role == "SUPPORT" else ("TOP", "MIDDLE", "BOTTOM"):   # en apoyo el centro es para su cruz
        p.stroke(_lane(name), 2.6, faint)
    base = _mix(bg, dim, .75)
    p.dot(23, 77, 4.4, base)
    p.dot(77, 23, 4.4, base)

    k = _span(t, .05, .8)
    f = _span(t, .55, 1.0)
    if role in ("TOP", "MIDDLE", "BOTTOM"):
        p.stroke(_lane(role), 10, accent, k)
    elif role == "JUNGLE":                       # las dos zonas entre carriles
        for sign, q in ((1, _span(t, .1, .75)), (-1, _span(t, .3, .95))):
            tri = [(34, 34), (54, 34), (34, 54)]
            if sign < 0:
                tri = [(100 - x, 100 - y) for x, y in tri]
            cx, cy = sum(x for x, _ in tri) / 3, sum(y for _, y in tri) / 3
            tri = [(cx + (x - cx) * (.5 + .5 * q), cy + (y - cy) * (.5 + .5 * q)) for x, y in tri]
            c = _mix(bg, accent, q)
            if q > 0:
                p.poly(tri, c)
                p.stroke(tri + tri[:1], 6, c)
    else:                                        # SUPPORT: carril inferior acompañado y, en el centro exacto, un círculo con cruz
        p.stroke(_lane("BOTTOM"), 5.4, accent, k)
        if f > 0:
            p.dot(50, 50, 17 * f, accent)
            arm = 8.5 * f
            p.stroke([(50 - arm, 50), (50 + arm, 50)], 5.2, bg)
            p.stroke([(50, 50 - arm), (50, 50 + arm)], 5.2, bg)


def emblem(role, size, accent, dim, bg, border, t=1.0):
    """Emblema de línea RGBA de `size` x `size`. Colores como tuplas RGB; `t` es el avance de la entrada (1 = final)."""
    if role not in ROLES:
        raise ValueError(f"línea desconocida: {role!r}")
    p = _Pen(size)
    _mapa(p, role, tuple(accent), tuple(dim), tuple(bg), tuple(border), min(1.0, max(0.0, float(t))))
    return p.done(size)
