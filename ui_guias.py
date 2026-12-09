"""Bloques «Guía de <campeón>» y «<campeón> contra <rival>» (plegables): lo escrito a mano en `guias.py` / `assets/guias/`, con los iconos de runas, fragmentos y objetos.

Solo se pintan si el campeón (o el cruce) tiene ficha: nada de «sin datos» inventados. Mientras la ficha esté en borrador lo dice, y avisa si el parche cambió."""
import tkinter as tk

import customtkinter as ctk

import guias
import nucleo
from ui_kit import PAL


def _titulo(ui, c, texto):
    ui.lbl(c, texto.upper(), 10, "dim", True, anchor="w").pack(anchor="w", pady=(12, 3))


def _texto(ui, c, texto, ancho, color="fg", size=11, negrita=False, pad=(0, 0)):
    ui.lbl(c, texto, size, color, negrita, anchor="w", justify="left", wraplength=ancho).pack(anchor="w", pady=pad)


def _icono(ui, parent, imagen, size, tip=None):
    """Un icono redondo de runa o fragmento (o un hueco si aún no se ha descargado), con su globo."""
    lab = ctk.CTkLabel(parent, image=imagen, text="", width=size, height=size) if imagen is not None else \
        ctk.CTkFrame(parent, width=size, height=size, corner_radius=6, fg_color=PAL["card2"], border_width=1, border_color=PAL["border"])
    if tip:
        ui.tip(lab, tip)
    lab.pack(side="left", padx=2)


def _runa(ui, parent, rid, size=26):
    info = (ui.runedata.get("runes") or {}).get(rid) or {}
    _icono(ui, parent, ui.rune_icon(rid, size), size, f"{info['n']}\n{info['d']}" if info.get("d") else info.get("n"))


def _pagina_de_runas(ui, c, base, ancho):
    import ui_build
    rn = {"keystone": base["principal"][0], "primary": base["principal"][1:], "secondary": base["secundaria"], "shards": base["fragmentos"]}
    ui_build.rune_icons(ui, c, rn, ui.runedata, ancho)


def _variante(ui, c, v, ancho):
    _texto(ui, c, v["cuando"], ancho, "fg", 11, True, (8, 0))
    if v["quita"]:
        fila = ui.frame(c)
        fila.pack(anchor="w", pady=(3, 0))
        for rid in v["quita"]:
            _runa(ui, fila, rid, 24)
        ui.lbl(fila, "→", 12, "dim").pack(side="left", padx=4)
        for rid in v["pone"]:
            _runa(ui, fila, rid, 24)
        ui.lbl(fila, v["cambia"], 10, "fg", anchor="w", justify="left", wraplength=max(120, ancho - 120)).pack(side="left", padx=(6, 0))
    else:
        _texto(ui, c, v["cambia"], ancho, "fg", 10, pad=(2, 0))
    _texto(ui, c, v["porque"], ancho, "dim", 10)


def _objetos(ui, c, lista, ancho):
    import ui_build
    for o in lista:
        fila = ui.frame(c)
        fila.pack(fill="x", pady=2)
        ui_build._item(ui, fila, o["id"], 32)
        nombre = (ui.items.get(o["id"]) or {}).get("n")
        cuerpo = ui.frame(fila)
        cuerpo.pack(side="left", fill="x", expand=True, padx=(6, 0))
        if nombre:
            ui.lbl(cuerpo, nombre, 11, ui.acc, True, anchor="w").pack(anchor="w")
        ui.lbl(cuerpo, o["porque"], 10, "fg", anchor="w", justify="left", wraplength=max(160, ancho - 60)).pack(anchor="w")


def _niveles(ui, c, tramos, ancho):
    for t in tramos:
        fila = ui.frame(c)
        fila.pack(fill="x", pady=2)
        ui.lbl(fila, "Niv. " + t["niveles"], 10, ui.acc, True, width=58, anchor="w").pack(side="left", anchor="n", pady=(2, 0))
        ui.lbl(fila, t["texto"], 11, "fg", anchor="w", justify="left", wraplength=max(200, ancho - 70)).pack(side="left", fill="x", expand=True)


def _barra(ui, parent, frac, ancho=150, h=7):
    """Barra continua (sin círculos vacíos): relleno del color de acento sobre el fondo del carril, como las barras de «Frente a tu media»."""
    sx = ui.scale_px()
    carril = tk.Frame(parent, width=int(ancho * sx), height=int(h * sx), bg=ui.hexm(PAL["border"]))
    carril.pack_propagate(False)
    tk.Frame(carril, bg=ui.hexm(ui.acc), width=max(2, int(max(0.0, min(1.0, frac)) * ancho * sx)), height=int(h * sx)).pack(side="left")
    return carril


def _valoracion(ui, c, val, ancho):
    for clave, titulo in (("dificultad", "Dificultad"), ("viabilidad", "Viabilidad"), ("linea", "Fase de línea"), ("peleas", "Peleas de equipo")):
        fila = ui.frame(c)
        fila.pack(anchor="w", pady=1)
        ui.lbl(fila, titulo, 11, "fg", width=120, anchor="w").pack(side="left")
        _barra(ui, fila, val[clave] / 10).pack(side="left", pady=(1, 0))
        ui.lbl(fila, f"  {val[clave]}/10", 11, "dim").pack(side="left")
    _texto(ui, c, val["nota"], ancho, "dim", 10, pad=(4, 0))


def _lista(ui, c, titulo, textos, ancho, signo, color):
    _titulo(ui, c, titulo)
    for t in textos:
        fila = ui.frame(c)
        fila.pack(fill="x", pady=1)
        ui.lbl(fila, signo, 12, color, True, width=16, anchor="w").pack(side="left", anchor="n")
        ui.lbl(fila, t, 11, "fg", anchor="w", justify="left", wraplength=max(200, ancho - 24)).pack(side="left", fill="x", expand=True)


def _aviso(ui, c, ficha):
    cur = guias.stale(ficha, nucleo.parche_juego())
    if guias.es_borrador(ficha):
        _texto(ui, c, "Borrador: escrito para LOL-E y pendiente de que lo valide quien juega a este campeón.", 520, "warn", 10)
    if cur:
        _texto(ui, c, f"Escrita para el parche {ficha['patch']}; el actual es el {cur}: puede haber cambiado, compruébalo.", 520, "warn", 10)
    else:
        _texto(ui, c, f"Escrita para el parche {ficha['patch']}.", 520, "dim", 9)


def _cuerpo_campeon(ui, c, ficha, ancho):
    _aviso(ui, c, ficha)
    if ficha.get("valoracion"):
        _titulo(ui, c, "Valoración")
        _valoracion(ui, c, ficha["valoracion"], ancho)
    _lista(ui, c, "Puntos fuertes", ficha["pros"], ancho, "+", "good")
    _lista(ui, c, "Puntos débiles", ficha["contras"], ancho, "–", "bad")
    hab = ficha["habilidades"]
    _titulo(ui, c, "Orden de habilidades")
    _texto(ui, c, hab["orden"], ancho, "fg", 11, True)
    _texto(ui, c, hab["porque"], ancho, "dim", 10, pad=(2, 4))
    for letra in guias.HABILIDADES:
        for i, nota in enumerate((hab.get("notas") or {}).get(letra, [])):
            fila = ui.frame(c)
            fila.pack(fill="x", pady=1)
            ui.lbl(fila, letra if i == 0 else "", 11, ui.acc, True, width=20, anchor="w").pack(side="left", anchor="n")
            ui.lbl(fila, nota, 10, "fg", anchor="w", justify="left", wraplength=max(200, ancho - 28)).pack(side="left", fill="x", expand=True)
    _titulo(ui, c, "Runas")
    _texto(ui, c, ficha["runas"]["base"]["texto"], ancho, "dim", 10, pad=(0, 6))
    _pagina_de_runas(ui, c, ficha["runas"]["base"], ancho)
    for v in ficha["runas"].get("variantes") or []:
        _variante(ui, c, v, ancho)
    for grupo, titulo in (("inicio", "Objetos de inicio"), ("nucleo", "Objetos principales"), ("situacionales", "Según la situación")):
        _titulo(ui, c, titulo)
        _objetos(ui, c, ficha["objetos"][grupo], ancho)
    _titulo(ui, c, "Cómo jugarlo por niveles")
    _niveles(ui, c, ficha["fases"], ancho)
    if ficha.get("trucos"):
        _titulo(ui, c, "Trucos")
        for t in ficha["trucos"]:
            _texto(ui, c, t["nombre"], ancho, ui.acc, 11, True, (4, 0))
            _texto(ui, c, t["texto"], ancho, "fg", 10)


def _cuerpo_cruce(ui, c, ficha, cr, ancho):
    _aviso(ui, c, ficha)
    _texto(ui, c, cr["resumen"], ancho, "fg", 11, pad=(6, 0))
    _lista(ui, c, "Consejos", cr["consejos"], ancho, "›", ui.acc)
    _titulo(ui, c, "Plan por niveles")
    _niveles(ui, c, cr["plan"], ancho)


def block(ui, parent, cid, width, rival=0, in_game=False):
    """Dibuja el cruce (si hay ficha de ese rival) y la guía del campeón en `parent`; no hace nada si no hay ficha."""
    key = (ui.champs.get(cid) or {}).get("icon")
    ficha = guias.for_champ(key)
    if not ficha:
        return
    from ui_vs import collapsible
    nm = nucleo.name(cid, ui.champs)
    ancho = max(260, width - 40)
    rkey = (ui.champs.get(rival) or {}).get("icon") if rival else None
    cr = guias.cruce(key, rkey) if rkey else None
    if cr:
        collapsible(ui, parent, f"{nm} contra {nucleo.name(rival, ui.champs)}", guias.DUREZAS[cr["dureza"]], "guia_cruce",
                    lambda c: _cuerpo_cruce(ui, c, ficha, cr, ancho), True)
    val = ficha.get("valoracion")
    resumen = ("borrador" if guias.es_borrador(ficha) else "") + (" · " if val and guias.es_borrador(ficha) else "") +         (f"dificultad {val['dificultad']}/10 · peleas {val['peleas']}/10" if val else "")
    resumen = resumen or "runas, objetos y trucos"
    collapsible(ui, parent, f"Guía de {nm}", resumen, "guia_campeon_live" if in_game else "guia_campeon",
                lambda c: _cuerpo_campeon(ui, c, ficha, ancho), not in_game)
