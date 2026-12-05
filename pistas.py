"""Pistas de la primera vez: la primera vez que aparece de verdad (con tus datos) un elemento que el tour explica, sale una pista pequeña con su borde ámbar y «AQUÍ»,
una frase y «Entendido». No vuelve a salir. En Ajustes se pueden desactivar o volver a ver.

La lógica (qué pista toca) es pura y se prueba sin ventana; `Pistas` es la parte de Tk. Los textos salen de las lecciones del tour (`tour.LESSONS`): una sola fuente.
Solo se muestran dentro de la ventana de LOL-E, nunca en otra ventana, y nunca mientras corre el tour de la demostración.
"""
import tour

ORDEN = ("inicio.perfil", "inicio.grafica", "hist.resumen", "analisis.cabecera", "hist.patron", "inicio.sesion")   # solo pantallas de reposo: en la selección y en la partida no hay tiempo ni sitio para una tarjeta encima
ESPERA = 4.0   # segundos mínimos entre una pista y la siguiente


def texto(tid):
    """(título, frase) de la lección del tour que señala `tid`, o None."""
    for lesson in tour.LESSONS.values():
        for s in lesson["steps"]:
            if s.get("target") == tid:
                return s["title"], s["text"]
    return None


def toca(conf, visibles, now, last=0.0):
    """El id de la pista que toca enseñar ahora, o None. `visibles`: los ids que están en pantalla. Respeta el interruptor, las ya vistas y la espera."""
    if not conf.get("pistas", True) or now - last < ESPERA:
        return None
    vistas = set(conf.get("pistas_vistas") or [])
    for tid in ORDEN:
        if tid in visibles and tid not in vistas and texto(tid):
            return tid
    return None


def marcar(conf, tid):
    """Anota la pista como vista (lista sin repetidos)."""
    vistas = list(conf.get("pistas_vistas") or [])
    if tid not in vistas:
        vistas.append(tid)
    conf["pistas_vistas"] = vistas


def reiniciar(conf):
    conf["pistas_vistas"] = []


def en_vista(ui, tid):
    """¿El elemento se ve ahora de verdad? Existe, está en una página que se ve (`winfo_viewable` mira también a sus padres) y cae dentro del cuerpo de la ventana (no
    desplazado fuera por el lienzo)."""
    w = tour.find(ui, tid)
    try:
        if w is None or not w.winfo_viewable():
            return False
        b = getattr(ui.body, "_parent_canvas", ui.body)   # el lienzo visible (el marco interior mide todo el contenido y se mueve con el desplazamiento)
        x, y = w.winfo_rootx(), w.winfo_rooty()
        return b.winfo_rootx() <= x < b.winfo_rootx() + b.winfo_width() and b.winfo_rooty() <= y < b.winfo_rooty() + b.winfo_height()
    except Exception:
        return False


class Pistas:
    """La pista en pantalla: borde ámbar alrededor del elemento, «AQUÍ» y una tarjeta con «Entendido»."""

    def __init__(self, ui, save):
        self.ui, self.save = ui, save
        self.marks, self.card, self.tid, self.last = [], None, None, 0.0

    def activa(self):
        return self.tid is not None

    def tick(self, now):
        """Llamar a menudo desde el hilo de la ventana. Enseña una pista nueva si toca; si la que se ve ya no está en pantalla, la quita sin darla por vista."""
        ui = self.ui
        if self.tid:
            if not en_vista(ui, self.tid) or not ui.en_reposo():
                self.quitar()
            return
        if ui.hidden() or not ui.en_reposo():
            return
        visibles = {t for t in ORDEN if en_vista(ui, t)}
        tid = toca(ui.conf, visibles, now, self.last)
        if tid:
            self.mostrar(tid)

    def mostrar(self, tid):
        import tkinter as tk
        import customtkinter as ctk
        from ui_kit import PAL
        ui, k = self.ui, self.ui.kit
        w = tour.find(ui, tid)
        title, text = texto(tid)
        try:
            ui.root.update_idletasks()
            x, y = w.winfo_rootx() - ui.root.winfo_rootx(), w.winfo_rooty() - ui.root.winfo_rooty()
            ww, hh = w.winfo_width(), w.winfo_height()
        except Exception:
            return
        if ww < 8 or hh < 8:
            return
        self.tid = tid
        color, t = "#ff9f43", 3
        for gx, gy, gw, gh in ((x - t, y - t, ww + 2 * t, t), (x - t, y + hh, ww + 2 * t, t), (x - t, y, t, hh), (x + ww, y, t, hh)):
            f = tk.Frame(ui.root, bg=color)
            f.place(x=gx, y=gy, width=gw, height=gh)
            f.lift()
            self.marks.append(f)
        tag = tk.Label(ui.root, text=" AQUÍ ", bg=color, fg="#111111", font=("Segoe UI", 9, "bold"))
        tag.place(x=max(0, x), y=max(0, y - 22))
        tag.lift()
        self.marks.append(tag)
        width = max(340, min(560, ui.root.winfo_width() - 40))
        self.card = card = ctk.CTkFrame(ui.root, fg_color=PAL["card"], corner_radius=14, border_width=2, border_color=PAL["warn"], width=width)
        inner = k.frame(card)
        inner.pack(fill="x", padx=14, pady=10)
        k.clbl(inner, "PISTA · " + title.upper(), 9, "dim", True).pack(anchor="w")
        k.clbl(inner, text, 12, "fg", wraplength=width - 44, justify="left").pack(anchor="w", pady=(2, 8))
        row = k.frame(inner)
        row.pack(fill="x")
        ctk.CTkButton(row, text="Entendido", width=104, height=30, corner_radius=9, font=k.font(12, True), fg_color=k.acc, text_color=PAL["bg"],
                      hover_color=k.acc, command=self.entendido).pack(side="right")
        top = (w.winfo_rooty() - ui.root.winfo_rooty()) > ui.root.winfo_height() * 0.45
        card.place(relx=0.5, y=118, anchor="n") if top else card.place(relx=0.5, rely=1.0, y=-38, anchor="s")
        card.lift()

    def entendido(self):
        if self.tid:
            marcar(self.ui.conf, self.tid)
            self.save(self.ui.conf)
        self.quitar()

    def quitar(self):
        for w in self.marks + ([self.card] if self.card is not None else []):
            try:
                w.destroy()
            except Exception:
                pass
        self.marks, self.card, self.tid, self.last = [], None, None, __import__("time").time()
