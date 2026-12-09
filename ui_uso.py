"""Ventana «Tu uso de LOL-E»: barras con el tiempo en cada pantalla y en qué momento (ver `uso.py`). Todo es local; solo sale lo que tú copies."""
import tkinter as tk

import uso
from ui_kit import PAL

COLOR = {"reposo": "dim", "cola": "info", "seleccion": "warn", "partida": "good", "despues": "fg"}


class VentanaUso:
    def __init__(self, ui):
        self.ui, self.win = ui, None

    def c(self, color):
        return (getattr(self.ui, "kit", None) or self.ui).hexm(color)   # el color se resuelve en el kit de la interfaz (la ventana principal no lo tiene)

    def nombres(self):
        return dict(getattr(self.ui, "tab_names", {}) or {})

    def abrir(self):
        if self.win is not None and self.win.winfo_exists():
            self.win.lift()
            return
        ui = self.ui
        win = self.win = tk.Toplevel(ui.root)
        win.title("LOL-E · tu uso")
        win.configure(bg=self.c(PAL["bg"]))
        win.geometry("620x520")
        self.pintar()

    def pintar(self):
        win, ui = self.win, self.ui
        for w in win.winfo_children():
            w.destroy()
        tk.Label(win, text="Tu uso de LOL-E", bg=self.c(PAL["bg"]), fg=self.c(PAL["fg"]), font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=16, pady=(16, 0))
        tk.Label(win, text="Solo en tu ordenador: tiempo mirando cada pantalla, sin nombres ni partidas. No se envía nada.", bg=self.c(PAL["bg"]), fg=self.c(PAL["dim"]),
                 font=("Segoe UI", 9), wraplength=580, justify="left").pack(anchor="w", padx=16, pady=(2, 8))
        data, nombres = ui.uso.data, self.nombres()
        filas = [f for f in uso.filas(data) if f[1] >= 1]
        if not filas:
            tk.Label(win, text="Todavía no hay datos: usa LOL-E un rato y vuelve.", bg=self.c(PAL["bg"]), fg=self.c(PAL["fg"]), font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=24)
        top = max((f[1] for f in filas), default=1)
        for page, total, veces, por in filas:
            row = tk.Frame(win, bg=self.c(PAL["bg"]))
            row.pack(fill="x", padx=16, pady=4)
            tk.Label(row, text=nombres.get(page, page), width=14, anchor="w", bg=self.c(PAL["bg"]), fg=self.c(PAL["fg"]), font=("Segoe UI", 10, "bold")).pack(side="left")
            c = tk.Canvas(row, width=300, height=16, bg=self.c(PAL["bg"]), highlightthickness=0)
            c.pack(side="left")
            x = 0
            for m in uso.MOMENTOS:
                w = 300 * por.get(m, 0) / top
                if w >= 1:
                    c.create_rectangle(x, 0, x + w, 16, fill=self.c(PAL.get(COLOR[m], PAL["fg"])), outline="")
                    x += w
            tk.Label(row, text=f"{uso.tiempo(total)} · {veces} veces", bg=self.c(PAL["bg"]), fg=self.c(PAL["dim"]), font=("Segoe UI", 9)).pack(side="left", padx=8)
        leyenda = tk.Frame(win, bg=self.c(PAL["bg"]))
        leyenda.pack(fill="x", padx=16, pady=(12, 0))
        for m in uso.MOMENTOS:
            tk.Label(leyenda, text="■ " + uso.ETIQUETA[m], bg=self.c(PAL["bg"]), fg=self.c(PAL.get(COLOR[m], PAL["fg"])), font=("Segoe UI", 9)).pack(side="left", padx=(0, 12))
        botones = tk.Frame(win, bg=self.c(PAL["bg"]))
        botones.pack(fill="x", padx=16, pady=16)
        tk.Button(botones, text="Copiar resumen", command=self.copiar).pack(side="left")
        tk.Button(botones, text="Borrar mis contadores", command=self.borrar).pack(side="left", padx=8)

    def copiar(self):
        self.win.clipboard_clear()
        self.win.clipboard_append(uso.resumen(self.ui.uso.data, self.nombres()))
        self.ui.status("Resumen copiado.")

    def borrar(self):
        self.ui.uso.borrar()
        self.pintar()
