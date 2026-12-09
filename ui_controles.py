"""Piezas pequeñas que usan varias pantallas: botón secundario, barra de proporción, desglose de la afinidad y abrir un enlace."""
import tkinter as tk
import webbrowser

import customtkinter as ctk

from ui_kit import PAL


def open_url(url):
    try:
        webbrowser.open(url)
    except Exception:
        pass


def small_btn(ui, parent, text, cmd, width=10):
    b = ctk.CTkButton(parent, text=text, height=26, width=width, corner_radius=8, font=ui.font(10), fg_color=PAL["card2"],
                      text_color=PAL["fg"], hover_color=PAL["card2"], command=cmd,
                      border_width=1, border_color=PAL["edge"])
    ui.smooth_btn(b, PAL["card2"], PAL["border"])
    return b


def mini_bar(ui, parent, frac, color, width, h=7):
    sx = ui.scale_px()
    track = tk.Frame(parent, width=int(width * sx), height=int(h * sx), bg=ui.hexm(PAL["border"]))
    track.pack_propagate(False)
    tk.Frame(track, bg=ui.hexm(PAL[color]), width=max(2, int(max(0.0, min(1.0, frac)) * width * sx)), height=int(h * sx)).pack(side="left")
    return track


LABELS = {"mastery": "Maestría", "winrate": "Tus victorias", "role": "Rol", "comp": "Equipo", "counter": "Contra rival",
          "meta": "Meta", "synergy": "Sinergia", "off_role": "Fuera de rol"}


def breakdown_rows(ui, parent, parts, total, scale, width=170):
    """Puntos que suma cada factor, con barra (verde suma, rojo resta). Sirve en la tarjeta y en la pestaña Datos."""
    big = max([abs(v) for v in parts.values()] + [1.0])
    sx = ui.scale_px()
    for k in ("mastery", "winrate", "role", "comp", "counter", "meta", "synergy", "off_role"):
        if k not in parts or (k == "off_role" and not parts[k]):
            continue
        v = parts[k]
        row = ui.frame(parent)
        row.pack(fill="x", pady=2)
        ui.lbl(row, LABELS[k], 10, "fg", width=92, anchor="w").pack(side="left")
        track = tk.Frame(row, width=int(width * sx), height=int(7 * sx), bg=ui.hexm(PAL["card2"] if ui.bg(parent) != ui.hexm(PAL["card2"]) else PAL["border"]))
        track.pack(side="left", padx=(0, 8))
        track.pack_propagate(False)
        tk.Frame(track, bg=ui.hexm(PAL["good" if v >= 0 else "bad"]), width=max(2, int(abs(v) / big * width * sx)), height=int(7 * sx)).pack(
            side="left")
        ui.lbl(row, f"{'+' if v >= 0 else '−'}{abs(v):.1f}".replace(".", ","), 10, "good" if v >= 0 else "bad", True).pack(side="left")
    pct = round(min(max(total, 0) / max(scale, 1), 1) * 100)
    tot = ui.frame(parent)
    tot.pack(fill="x", pady=(4, 0))
    ui.lbl(tot, f"Total {total:.1f} puntos → afinidad {pct}".replace(".", ","), 10, ui.acc, True, anchor="w").pack(anchor="w")
