"""Inicio: la oferta (una sola vez, en pocas líneas) del tema nuevo a quien nunca cambió el aspecto. No cambia nada por sí sola: «Probar» aplica el tema y
«Dejar el mío» la cierra. Quien ya había elegido otro tema, acento o estilo no la ve (su migración la deja en «no»)."""
import customtkinter as ctk

import lol_advisor as core
import nucleo
from ui_kit import PAL

VECES = 3   # cuántas aperturas de la app se enseña antes de darla por contestada
_SESION = {"contada": False}


def quiere(ui):
    """¿Toca enseñar la oferta? Solo en reposo normal (no en la demo), con el aspecto de fábrica y mientras no se haya contestado ni enseñado VECES veces."""
    c = ui.conf
    if getattr(core, "DEMO_MODE", False) or c.get("tema_oferta") != "pendiente" or c.get("color_theme", "Predeterminado") != "Predeterminado":
        return False
    if not _SESION["contada"]:
        _SESION["contada"] = True
        c["tema_oferta_vista"] = int(c.get("tema_oferta_vista") or 0) + 1
        nucleo.save_conf(c)
    return int(c["tema_oferta_vista"]) <= VECES


def franja(sec, ctx):
    """Dibuja la oferta dentro de la sección `sec` (la de la tarjeta del recorrido, que nunca se ven a la vez)."""
    ui = sec.ui
    nombre = nucleo.TEMA_PRINCIPAL
    f = ui.frame(sec.box)
    f.pack(fill="x", padx=16, pady=(6, 10))
    ui.autowrap(ui.lbl(f, f"Tema nuevo «{nombre}». Tu aspecto sigue igual: pruébalo, o cambia de tema cuando quieras con el botón ◐ de arriba.", 11, "dim",
                       anchor="w", justify="left"), f).pack(anchor="w")
    row = ui.frame(f)
    row.pack(anchor="w", pady=(4, 0))

    def dejar():
        ui.conf["tema_oferta"] = "respondida"
        nucleo.save_conf(ui.conf)
        sec.refresh(ctx, force=True)
    ctk.CTkButton(row, text=f"Probar «{nombre}»", height=28, corner_radius=9, font=ui.font(11, True), fg_color=ui.acc, text_color=PAL["bg"], hover_color=ui.acc,
                  command=lambda: ui.elegir_tema(nombre)).pack(side="left")
    ctk.CTkButton(row, text="Dejar el mío", height=28, corner_radius=9, font=ui.font(11), fg_color=PAL["card2"], text_color=PAL["fg"], hover_color=PAL["border"],
                  command=dejar).pack(side="left", padx=(8, 0))
