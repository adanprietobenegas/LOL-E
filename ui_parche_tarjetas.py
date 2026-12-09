"""Tarjetas «Suben este parche» (Inicio y selección)."""
import threading, time
from collections import Counter
import nucleo
from ui_kit import PAL
from ui_controles import small_btn
from ui_section import Section, history_cached


class PatchRisers(Section):
    """Inicio: los campeones que más suben en victorias este parche (en tu línea de siempre), con un enlace a todas las estadísticas del parche.
    Solo lee lo guardado en disco; si falta, lo pide en segundo plano (como al abrir Parche › Estadísticas) y aparece en el siguiente repintado."""
    ASKED = {}

    LANES = [("top", "Superior"), ("jungle", "Jungla"), ("middle", "Central"), ("bottom", "Tirador"), ("support", "Apoyo")]

    def __init__(self, ui, parent, gui):
        super().__init__(ui, parent)
        self.gui = gui
        self.sel, self.ctx = None, None   # la línea que has elegido mirar (None: la tuya de siempre)
        self.ref = None   # parche del que son las cifras cuando el actual aún no tiene

    @staticmethod
    def usual():
        """Tu línea de las últimas partidas guardadas (la que más repites), o None."""
        try:
            games = [g for g in history_cached() if not g.get("rm") and g.get("r")][:30]
            top = Counter(g["r"] for g in games).most_common(1)
            return {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}.get(top[0][0]) if top else None
        except Exception:
            return None

    def lane(self):
        """La línea que se enseña: la que has elegido en la tarjeta o, si no, la tuya de siempre."""
        return self.sel or self.usual()

    def choose(self, lane):
        """Cambia de línea sin salir de Inicio. Volver a tu línea de siempre la deja sin elegir."""
        self.sel = None if lane == self.usual() else lane
        if self.ctx is not None:
            self.refresh(self.ctx, True)

    def where(self, ctx):
        """(versión pública del parche, elo de referencia) o (None, None) si aún no se sabe."""
        import meta, parche_stats
        v = parche_stats.public(nucleo.parche_juego()) if nucleo.parche_juego() else None
        solo = (((ctx.get("info") or {}).get("profile") or {}).get("solo") or {}).get("key")
        return v, meta.tier_for(solo)

    def data(self, ctx):
        import parche_stats
        v, tier = self.where(ctx)
        if not v:
            return None
        out = parche_stats.risers(nucleo.CACHE, v, tier, self.lane(), 5)
        previo = nucleo.parche_anterior(nucleo.parche_juego())
        previo = parche_stats.public(previo) if previo else None
        self.ref = None
        if out is None and previo:   # el parche aún no tiene cifras: de referencia, lo que subió en el anterior
            antes = nucleo.parche_anterior(parche_stats.internal(previo))
            out = parche_stats.risers(nucleo.CACHE, previo, tier, self.lane(), 5, parche_stats.public(antes) if antes else None)
            self.ref = previo if out is not None else None
        key = (v, tier)
        if (out is None or self.ref) and time.time() - self.ASKED.get(key, 0) > 1800:   # sin datos guardados: se piden en segundo plano, como mucho cada media hora
            self.ASKED[key] = time.time()
            def ask():
                try:
                    parche_stats.snapshot(nucleo.CACHE, v, tier, current=True)
                    pv = nucleo.parche_anterior(parche_stats.internal(v))
                    for _ in range(2):   # el anterior (con el que se compara) y el de antes (por si hay que tirar de referencia)
                        if not pv:
                            break
                        parche_stats.snapshot(nucleo.CACHE, parche_stats.public(pv), tier)
                        pv = nucleo.parche_anterior(pv)
                except Exception:
                    pass
            threading.Thread(target=ask, daemon=True).start()
        return out

    def key(self, ctx):
        self.ctx = ctx
        out = self.data(ctx)
        return (self.lane(), self.ref, tuple((r["cid"], r["dwr"]) for r in out[0]) if out else None)

    def estrecha(self):
        return bool(self.ctx and self.ctx.get("width", 999) < 620)

    def lane_picker(self, c):
        """Chips con las cinco líneas para mirar las demás sin salir de Inicio (la tuya marcada con un punto)."""
        import parche_stats
        row = self.ui.frame(c)
        row.pack(fill="x", pady=(0, 8))
        mine, cur = self.usual(), self.lane()
        estrecha = self.estrecha()
        for lane, label in self.LANES:
            txt = label + (" ●" if lane == mine else "")
            ancho = (74 if lane == mine else 62) if estrecha else (92 if lane == mine else 82)
            chip = small_btn(self.ui, row, txt, lambda ln=lane: self.choose(ln), ancho)
            chip.pack(side="left", padx=(0, 4 if estrecha else 8))
            if lane == cur:
                chip.configure(fg_color=self.ui.acc, text_color=PAL["bg"], hover_color=self.ui.acc)

    def build(self, ctx):
        ui = self.ui
        out = self.data(ctx)
        if not out or not out[0]:
            if self.sel:   # sin datos de esa línea: se ofrece volver, en vez de dejar la tarjeta sin salida
                c = ui.card(self.box, "Suben este parche")
                self.lane_picker(c)
                ui.lbl(c, "Aún no hay cambios que superen el margen de error en esta línea.", 10, "dim", anchor="w").pack(anchor="w")
            return
        rows, warn = out
        lane = self.lane()
        import parche_stats
        titulo = f"Subieron en el parche {self.ref}" if self.ref else "Suben este parche"
        c = ui.card(self.box, f"{titulo}{' · ' + parche_stats.LANE_ES[lane] if lane else ''}")
        if self.ref:
            ui.lbl(c, "El parche actual aún no tiene cifras suficientes.", 10, "dim", anchor="w").pack(anchor="w", pady=(0, 8))
        if type(self) is PatchRisers:
            self.lane_picker(c)
        row = ui.frame(c)
        row.pack(fill="x")
        for r in rows:
            cell = ui.frame(row)
            cell.pack(side="left", padx=(0, 6 if self.estrecha() else 16))
            ui.champ(cell, r["cid"], 40, False, ui.hexm(PAL["good"])).pack()
            ui.lbl(cell, nucleo.name(r["cid"], ui.champs) if r["cid"] in ui.champs else "?", 10, "fg", True).pack()
            ui.lbl(cell, f"+{r['dwr']:.1f} %".replace(".", ","), 11, "good", True).pack()
            ui.lbl(cell, f"{r['wr']:.1f} % {'vic.' if self.estrecha() else 'victorias'}".replace(".", ",").replace("vic,", "vic."), 10, "dim").pack()
            ui.tip(cell, f"{nucleo.name(r['cid'], ui.champs) if r['cid'] in ui.champs else ''}: {r['wr']:.1f} % de victorias frente a {r['wr0']:.1f} % en el parche anterior "
                         f"({parche_stats.LANE_ES[r['lane']]}, {r['games']:,} partidas)".replace(",", "."))
        foot = ui.frame(c)
        foot.pack(fill="x", pady=(8, 0))
        ui.lbl(foot, "Solo cambios que superan el margen de error" + (f" · {warn}" if warn else ""), 10, "dim").pack(side="left")
        link = ui.lbl(foot, "Ver todo ›", 10, "info", True)
        link.pack(side="right")
        ui.clickable(link, self.open_all)

    def open_all(self):
        try:
            self.gui.set_page("Parche")
            self.gui.patch_view.set_tab("Estadísticas")
        except Exception:
            nucleo.log_exc("Abrir las estadísticas del parche")


class SelectRisers(PatchRisers):
    """La misma lista en la selección de campeón, en una sola línea y para la línea que te ha tocado (no la de tu historial): quién sube en victorias."""
    LANE_OF = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "UTILITY": "support", "SUPPORT": "support"}
    _lane = None

    def lane(self):
        return self._lane

    def key(self, ctx):
        r = ctx.get("r") or {}
        self._lane = self.LANE_OF.get(r.get("role") or "") if (r.get("mode") or {}).get("kind") == "sr" else None
        return (super().key(ctx), self.fit(ctx)) if self._lane else ("no",)

    @staticmethod
    def fit(ctx):
        """Cuántos campeones caben en la línea sin cortar nombres: unos 150 px cada uno, tras el título y el enlace."""
        return max(2, int((ctx["width"] - 300) // 150))

    @staticmethod
    def short(n):
        """Nombre que cabe en su hueco: hasta 12 letras entero (Twisted Fate, Miss Fortune); más largo, con puntos suspensivos."""
        return n if len(n) <= 12 else n[:11] + "…"

    def build(self, ctx):
        ui = self.ui
        if not self._lane:
            return
        out = self.data(ctx)
        if not out or not out[0]:
            return
        import parche_stats
        rows, warn = out
        c = ui.card(self.box)
        line = ui.frame(c)
        line.pack(fill="x")
        titulo = f"SUBIERON EN EL {self.ref}" if self.ref else "SUBEN ESTE PARCHE"
        ui.lbl(line, f"{titulo} · {parche_stats.LANE_ES[self._lane].upper()}", 10, "dim", True).pack(side="left", padx=(0, 16))
        for r in rows[:self.fit(ctx)]:
            cell = ui.frame(line)
            cell.pack(side="left", padx=(0, 12))
            ui.champ(cell, r["cid"], 30, False, ui.hexm(PAL["good"])).pack(side="left", padx=(0, 4))
            ui.lbl(cell, self.short(nucleo.name(r["cid"], ui.champs) if r["cid"] in ui.champs else "?"), 10, "fg").pack(side="left", padx=(0, 4))
            ui.lbl(cell, f"+{r['dwr']:.1f} %".replace(".", ","), 11, "good", True).pack(side="left")
            ui.tip(cell, f"{nucleo.name(r['cid'], ui.champs) if r['cid'] in ui.champs else ''}: {r['wr']:.1f} % de victorias frente a {r['wr0']:.1f} % en el parche anterior "
                         f"({r['games']:,} partidas)".replace(",", "."))
        link = ui.lbl(line, "Ver todo ›", 10, "info", True)
        link.pack(side="right")
        ui.clickable(link, self.open_all)
