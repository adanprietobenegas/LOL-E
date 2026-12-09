"""Inicio: el objetivo de la semana, una línea al pie de «Tu última partida». Una sola cosa que eliges tú y en cuántas partidas la cumples.

La lógica (qué se guarda, qué partida cuenta, los textos del progreso) está en patrones.py. Sin partidas analizadas la línea no sale.
"""
import customtkinter as ctk

import nucleo
import patrones
from ui_kit import PAL

ELIGIENDO = [False]   # la lista de objetivos está desplegada
CORTOS = {"muertes_pronto": "Morir como mucho una vez antes del 15",
          "farmeo_10": "Ir a la par en súbditos al minuto 10",
          "oro_15": "No ir 1.000 de oro por detrás al 15",
          "jungla_10": "Ir a la par en farmeo al minuto 10",
          "vision_apoyo": "El 80 % de la visión del apoyo rival"}
SOLO = {"farmeo_10": "en línea", "jungla_10": "jungla", "vision_apoyo": "apoyo"}


def estado():
    try:
        return patrones.week_state(nucleo.CACHE)
    except Exception:
        nucleo.log_exc("Objetivo de la semana")
        return None


def hay_elegido():
    """Con un objetivo elegido no se calcula otra sugerencia: es una sola cosa."""
    e = estado()
    return bool(e and e["week"])


def clave():
    """Lo que cambia la línea (para repintar solo entonces)."""
    e = estado()
    if not e:
        return None
    p = e["progress"] or {}
    return (ELIGIENDO[0], (e["week"] or {}).get("clave"), tuple(p.get("marcas") or ()), p.get("dias"), p.get("over"), e["suggested"])


def linea(seccion, ctx, c, sugerencia):
    """Una sola línea al pie de «Tu última partida»: tu objetivo de la semana y cómo vas; sin elegir, la sugerencia de siempre. La lista se abre con el botón."""
    ui = seccion.ui
    e = estado()
    if not e:
        if sugerencia:
            ui.autowrap(ui.lbl(c, sugerencia, 11, "warn", True, anchor="w", justify="left"), c).pack(anchor="w", pady=(8, 0))
        return

    def repintar():
        seccion.refresh(ctx, True)

    def plegar():
        ELIGIENDO[0] = not ELIGIENDO[0]
        repintar()

    def elegir(key):
        patrones.choose_week(nucleo.CACHE, key)
        patrones.reset(nucleo.CACHE)
        ELIGIENDO[0] = False
        repintar()

    week, prog = e["week"], e["progress"]
    fila = ui.frame(c)
    fila.pack(fill="x", pady=(8, 0))
    ui.reg("inicio.semana", fila)
    texto = "Cerrar" if ELIGIENDO[0] else "Elegir" if not week else "Elegir otro" if prog["over"] else "Cambiar"
    ctk.CTkButton(fila, text=texto, width=84, height=26, corner_radius=8, font=ui.font(10, True), fg_color=PAL["card2"], text_color=PAL["fg"],
                  hover_color=PAL["border"], command=plegar).pack(side="right", padx=(12, 0))
    hueco = 100
    if week:
        if prog["marcas"]:
            marcas = prog["marcas"][-10:]
            ui.dots(fila, marcas, 9).pack(side="left", padx=(0, 8))
            hueco += 13 * len(marcas) + 8
        nombre = CORTOS[week["clave"]]
        cuenta = f"{prog['ok']} de {prog['n']}" if prog["n"] else "sin partidas aún"
        dias = "" if prog["over"] else " · queda 1 día" if prog["dias"] == 1 else f" · quedan {prog['dias']} días"
        frase = f"{'Semana terminada' if prog['over'] else 'Esta semana'}: {nombre[:1].lower() + nombre[1:]} · {cuenta}{dias}"
    else:
        frase = sugerencia or "Elige un objetivo para esta semana."
    ui.autowrap(ui.lbl(fila, frase, 11, "warn" if week or sugerencia else "dim", True, anchor="w", justify="left"), fila, margin=hueco).pack(side="left")
    if not ELIGIENDO[0]:
        return
    lista = ui.frame(c)
    lista.pack(fill="x", pady=(8, 0))
    for key, nombre in CORTOS.items():
        extra = (f"  ·  {SOLO[key]}" if key in SOLO else "") + ("  ·  sugerido" if key == e["suggested"] else "")
        puesto = bool(week and week["clave"] == key and not prog["over"])
        ctk.CTkButton(lista, text=nombre + extra, anchor="w", height=28, corner_radius=8, font=ui.font(11, puesto or key == e["suggested"]),
                      fg_color=PAL["card2"], text_color=ui.acc if puesto else PAL["fg"], hover_color=PAL["border"],
                      command=lambda k=key: elegir(k)).pack(fill="x", pady=2)
    ctk.CTkButton(lista, text="Ninguno", anchor="w", height=28, corner_radius=8, font=ui.font(11), fg_color=PAL["card2"], text_color=PAL["dim"],
                  hover_color=PAL["border"], command=lambda: elegir(None)).pack(fill="x", pady=2)
    ui.lbl(c, "«Sugerido» es lo que más se repite en tus derrotas. Elegir otro empieza la semana de cero.", 9, "dim", anchor="w").pack(anchor="w", pady=(6, 0))
