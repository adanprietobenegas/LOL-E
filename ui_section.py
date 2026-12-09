"""Base de las secciones de la ventana (`Section`) y ayudas que comparten varias pantallas: fecha del historial, partidas guardadas y «hace x»."""
import os, time
import history
import nucleo
from ui_history import fecha as history_fecha_full


class Section:
    def __init__(self, ui, parent):
        self.ui = ui
        self.box = ui.frame(parent)
        self.box.pack(fill="x")
        self.sig = None

    def refresh(self, ctx, force=False):
        sig = (self.key(ctx), self.ui.epoch)
        if sig == self.sig and not force:
            return False
        self.sig = sig
        self.ui.clear(self.box)
        self.build(ctx)
        if not self.box.winfo_children():
            self.box.configure(height=1)  # un contenedor vacío de Tk conserva su último tamaño: se colapsa a mano
        return True

    def key(self, ctx):
        raise NotImplementedError

    def build(self, ctx):
        raise NotImplementedError


def ago_text(t_ms, now=None):
    """«hace 5 min», «hace 3 h», «ayer», «hace 4 días» a partir de la hora de inicio de una partida (milisegundos)."""
    if not t_ms:
        return ""
    s = max(0, (now if now is not None else time.time()) - t_ms / 1000)
    if s < 3600:
        return f"hace {max(1, int(s // 60))} min"
    if s < 86400:
        return f"hace {int(s // 3600)} h"
    d = int(s // 86400)
    return "ayer" if d == 1 else f"hace {d} días"


def history_fecha(ms):
    return history_fecha_full(ms, False)[:5]


_HIST = {"sig": None, "games": []}


def history_cached():
    """El historial completo (`history.load_all`), releído solo si cambió el archivo: las tarjetas de Inicio lo piden en cada repintado."""
    hp, gp = history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE)
    try:
        sig = tuple((os.path.getmtime(p), os.path.getsize(p)) if os.path.exists(p) else None for p in (hp, gp))
    except OSError:
        sig = None
    if sig is None or sig != _HIST["sig"]:
        _HIST["games"] = history.load_all(hp, gp)
        _HIST["sig"] = sig
    return _HIST["games"]
