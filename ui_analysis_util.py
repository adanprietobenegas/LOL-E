"""Pestaña «Análisis»: constantes y funciones pequeñas que comparten sus trozos (números con puntos, escalas redondas, mezcla de colores).
"""
import math


CHARTS = ["Oro del equipo", "Oro vs rival", "Experiencia", "Súbditos", "Ruta en el mapa"]


ORDER = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]


SORTS = ["Línea", "KDA", "Daño", "Oro", "Súbditos", "Visión"]


def nice(v):
    """Redondea hacia arriba a 1, 2, 2,5, 5 o 10 por una potencia de diez: las escalas quedan con números redondos."""
    p = 10 ** math.floor(math.log10(max(v, 1)))
    for k in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= k * p:
            return k * p
    return 10 * p


def n(x):
    return f"{int(round(x)):,}".replace(",", ".")


def sg(x):
    return ("+" if x >= 0 else "−") + n(abs(x))


def mix(c1, c2, t):
    """Mezcla dos colores «#rrggbb»: t=0 es c1 y t=1 es c2 (los lienzos de Tk no tienen transparencia)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))
