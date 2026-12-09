"""Vista rápida para un segundo monitor: una ventanita siempre visible con letra grande y solo tres cosas (hora de la partida, siguiente compra y el aviso que toca).

Lee lo que ya calcula «En vivo» (`LiveView.glance`); no pide nada nuevo al juego. La abre el usuario desde Ajustes; no se abre sola nunca.
"""
import tkinter as tk

from ui_kit import PAL

COLORES = {"ok": "good", "normal": "fg"}


def contenido(glance):
    """(reloj, compra, aviso, compra_lista) a partir de `LiveView.glance` (o None sin partida). Puro: se prueba sin ventana."""
    if not glance:
        return "", "Sin partida en curso", "", False
    t = int(glance.get("t") or 0)
    reloj = f"{t // 60}:{t % 60:02d}"
    compra = glance.get("compra") or "Sin compra que proponer"
    return reloj, compra, glance.get("aviso") or "", bool(glance.get("lista"))


class Vistazo:
    def __init__(self, ui):
        self.ui, self.win, self.lbls = ui, None, {}

    def c(self, color):
        """Color en el tema actual: la paleta trae (claro, oscuro) y las ventanas sencillas de Tk piden uno solo."""
        return (getattr(self.ui, "kit", None) or self.ui).hexm(color)   # el color se resuelve en el kit de la interfaz (la ventana principal no lo tiene)

    def abierta(self):
        return self.win is not None and self.win.winfo_exists()

    def abrir(self):
        if self.abierta():
            self.win.lift()
            return
        ui = self.ui
        win = self.win = tk.Toplevel(ui.root)
        win.title("LOL-E · vista rápida")
        win.attributes("-topmost", True)
        win.configure(bg=self.c(PAL["bg"]))
        win.geometry("460x260")
        win.protocol("WM_DELETE_WINDOW", self.cerrar)
        for key, size, bold in (("reloj", 34, True), ("compra", 20, True), ("aviso", 16, False)):
            lab = tk.Label(win, text="", bg=self.c(PAL["bg"]), fg=self.c(PAL["fg"]), font=("Segoe UI", size, "bold" if bold else "normal"), wraplength=420, justify="left", anchor="w")
            lab.pack(fill="x", padx=16, pady=(16 if key == "reloj" else 8, 0))
            self.lbls[key] = lab
        self.tick()

    def cerrar(self):
        try:
            if self.win is not None:
                self.win.destroy()
        finally:
            self.win, self.lbls = None, {}

    def tick(self):
        if not self.abierta():
            return
        try:
            gv = getattr(self.ui, "game_view", None)
            lv = getattr(gv, "live_view", None)
            reloj, compra, aviso, lista = contenido(getattr(lv, "glance", None))
            self.lbls["reloj"].configure(text=reloj)
            self.lbls["compra"].configure(text=compra, fg=self.c(PAL["good"] if lista else PAL["fg"]))
            self.lbls["aviso"].configure(text=aviso)
        except Exception:
            pass
        self.win.after(1000, self.tick)
