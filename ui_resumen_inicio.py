"""Inicio: la tarjeta con pestañas «Rango y logros» y «Modos» (rango, gráfica de PL, rachas, maestría y tus modos de juego).
"""
import json
import tkinter as tk
from collections import Counter
import customtkinter as ctk
import history
import lpseries
import lol_advisor as core
import nucleo
from players import TIERS_ES
from ui_kit import PAL, TIER_COLORS, partidas
from ui_history import mode_of
from ui_controles import mini_bar
from ui_recs import TABS
from ui_section import Section


class SummaryCard(Section):
    """Resumen interactivo de la pantalla principal: rango y logros y modos en una sola tarjeta con pestañas (el repertorio tiene ya su pestaña).

    Cada ficha enseña una previsualización al pasar el ratón y, al pulsarla, un detalle que se despliega con animación.
    """
    TABS = ["Rango y logros", "Modos"]
    CATS = {"COLLECTION": "Colección", "TEAMWORK": "Trabajo en equipo", "EXPERTISE": "Pericia", "VETERANCY": "Veteranía",
            "IMAGINATION": "Imaginación"}
    DIVS = {"IV": "III", "III": "II", "II": "I"}

    def __init__(self, ui, parent):
        super().__init__(ui, parent)
        self.tab, self.sel, self.tiles, self.slot, self.body = self.TABS[0], None, {}, None, None
        self.hist = []

    # ---- datos ----
    def load_hist(self):
        try:
            self.hist = [e for e in history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
                         if not e.get("rm")]
        except Exception:
            self.hist = []

    def streaks(self):
        games = self.hist
        if not games:
            return None
        cur, n = games[0]["w"], 0
        for e in games:
            if e["w"] != cur:
                break
            n += 1
        best = run = 0
        for e in reversed(games):
            run = run + 1 if e["w"] else 0
            best = max(best, run)
        return {"cur_win": cur, "cur": n, "best": best, "n": len(games)}

    def key(self, ctx):
        info = ctx["info"] or {}
        self.load_hist()
        return (json.dumps((info.get("profile") or {}).get("extra"), sort_keys=True, default=str), json.dumps(info.get("modes"), default=str),
                json.dumps(info.get("pool"), default=str), json.dumps(self.streaks()), self.lp_key(), ctx["width"] // 300)

    def lp_key(self):
        """Datos de la gráfica de rango (lp.json y las fotos de op.gg) y su huella, para repintar solo si cambian."""
        lp, snaps = lpseries.load_all(nucleo.CACHE, core.snaps_path(self.ui.conf))
        ranked = any(lpseries.ranked_results(self.hist or [], q) for q in ("solo", "flex"))
        self.lp = (lp, snaps) if len(lp) + len(snaps) >= 3 or ranked else None
        return (len(lp), len(snaps), max(snaps) if snaps else "", self.hist[0]["id"] if self.hist else "") if self.lp else None

    # ---- estructura ----
    def build(self, ctx):
        ui = self.ui
        self.ctx, self.sel, self.tiles = ctx, None, {}
        c = ui.card(self.box)
        ui.seg(c, self.TABS, self.tab, self.switch, height=30).pack(fill="x")
        self.body = ui.frame(c)
        self.body.pack(fill="x", pady=(12, 0))
        self.paint_tab(False)

    def switch(self, name):
        if name == self.tab:
            return
        self.tab, self.sel, self.tiles = name, None, {}
        self.paint_tab(True)

    def paint_tab(self, animate):
        ui = self.ui
        self.ui.clear(self.body)
        fn = {"Rango y logros": self.tab_logros, "Modos": self.tab_modos}.get(self.tab, self.tab_logros)   # (una pestaña recordada de otra versión)
        if animate and ui.anim_on():
            ui.reveal(self.body, fn)
        else:
            fn(self.body)

    def cols(self, small=2, mid=3, big=4):
        w = self.ctx["width"]
        return small if w < 600 else mid if w < 960 else big

    # ---- ficha con previsualización y pulsación ----
    def tile(self, grid, i, cols, key, label, value, sub="", color="fg", preview="", span=1):
        ui = self.ui
        cell = ctk.CTkFrame(grid, fg_color=PAL["card2"], corner_radius=12, border_width=1, border_color=PAL["card2"])
        cell.grid(row=i // cols, column=i % cols, columnspan=span, sticky="nsew", padx=4, pady=4)
        inner = ui.frame(cell)
        inner.pack(fill="x", padx=12, pady=12)
        wl = max(100, min(220, (self.ctx["width"] - 110) // cols - 40))
        head = ui.frame(inner)
        head.pack(fill="x")
        ui.lbl(head, label.upper(), 10, "dim", True, anchor="w", wraplength=wl, justify="left").pack(side="left")
        ui.lbl(head, "▸", 10, "dim").pack(side="right")
        ui.lbl(inner, value, 15, color, True, True, anchor="w", wraplength=wl, justify="left").pack(anchor="w", pady=(4, 0))
        if sub:
            ui.lbl(inner, sub, 10, "dim", anchor="w", wraplength=wl, justify="left").pack(anchor="w")
        self.tiles[key] = cell
        ui.clickable(cell, lambda k=key: self.toggle(k))
        if preview:
            ui.tip(cell, preview)
        hi, lo = ui.hexm(ui.acc), ui.hexm(PAL["card2"])

        def over(_e, c=cell, k=key):
            if self.sel != k:
                c.configure(border_color=hi)

        def out(_e, c=cell, k=key):
            if self.sel != k:
                c.configure(border_color=lo)
        cell.bind("<Enter>", over, add="+")
        cell.bind("<Leave>", out, add="+")
        return cell

    def mark(self):
        hi, lo = self.ui.hexm(self.ui.acc), self.ui.hexm(PAL["card2"])
        for k, c in self.tiles.items():
            try:
                c.configure(border_color=hi if k == self.sel else lo)
            except Exception:
                pass

    def toggle(self, key):
        ui = self.ui
        if self.slot is None or not self.slot.winfo_exists():
            return
        same = self.sel == key
        self.sel = None if same else key
        self.mark()
        self.ui.clear(self.slot)
        if same:
            return
        fn = self.details.get(key)
        if fn is None:
            return
        wrap = ctk.CTkFrame(self.slot, fg_color=PAL["card2"], corner_radius=12)
        wrap.pack(fill="x", padx=4, pady=(4, 2))
        holder = ui.frame(wrap)
        holder.pack(fill="x", padx=16, pady=12)
        if ui.anim_on():
            ui.reveal(holder, fn)
        else:
            fn(holder)

    # ---- pestaña: rango y logros ----
    def tab_logros(self, parent):
        ui = self.ui
        pr = (self.ctx["info"] or {}).get("profile") or {}
        ex = pr.get("extra") or {}
        self.pr, self.ex = pr, ex
        st = self.streaks()
        es = lambda x: f"{x:.1f}".replace(".", ",")
        miles = lambda n: f"{int(n):,}".replace(",", ".")
        tiles, self.details = [], {}
        if getattr(self, "lp", None):   # tu rango en el tiempo: siempre visible, sin pulsar nada
            import ui_lp
            try:
                marks = []
                for key, name in (("peak", "Pico de la temporada"), ("prev", "Fin de la temporada anterior")):
                    r = ex.get(key)
                    v = lpseries.value_of(r["key"], r.get("div") or "", 0) if r else None
                    if v is not None:
                        marks.append((v, name))
                self.lp_chart = ui_lp.LpChart(ui, parent, self.ctx["width"], self.hist, self.lp[0], self.lp[1], marks=marks)
                ui.frame(parent, height=10).pack()
            except Exception:
                nucleo.log_exc("Gráfica de rango")
        if ex.get("peak"):
            p = ex["peak"]
            tiles.append(("peak", "Mejor rango de la temporada", f"{p['tier']} {p['div']}".strip(), "tu punto más alto este año",
                          TIER_COLORS.get(p["key"], "fg"), "Pulsa para ver tus rangos y cuánto te falta para subir"))
            self.details["peak"] = self.d_peak
        if ex.get("prev"):
            p = ex["prev"]
            tiles.append(("prev", "Temporada anterior", f"{p['tier']} {p['div']}".strip(), "rango con el que acabaste",
                          TIER_COLORS.get(p["key"], "fg"), "Pulsa para ver tus rangos"))
            self.details["prev"] = self.d_prev
        lad = (self.ctx["info"] or {}).get("ladder")
        if lad:  # tu puesto entre todos los jugadores clasificados de tu servidor (op.gg)
            reg = (self.ui.conf.get("opgg_region") or "").upper()
            tiles.append(("ladder", f"Tu puesto en {reg}" if reg else "Tu puesto", f"Top {es(lad['top'])} %",
                          f"puesto {miles(lad['rank'])} de la clasificación de tu servidor", "info",
                          "Posición entre los jugadores con partidas clasificatorias (op.gg)"))
            self.details["ladder"] = self.d_rank
        if ex.get("mastery_score"):
            tiles.append(("mast", "Maestría total", miles(ex["mastery_score"]), "suma de los niveles de tus campeones", "fg",
                          "Pulsa para ver tus campeones con más maestría"))
            self.details["mast"] = self.d_mastery
        if st:
            txt = (f"{st['cur']} victoria{'s' if st['cur'] != 1 else ''}" if st["cur_win"] else f"{st['cur']} derrota{'s' if st['cur'] != 1 else ''}")
            tiles.append(("streak", "Racha actual", txt, f"Mejor racha de victorias guardada: {st['best']}", "good" if st["cur_win"] else "bad",
                          "Pulsa para ver tus últimas partidas"))
            self.details["streak"] = self.d_streak
        if not tiles:
            ui.lbl(parent, "Aún no hay datos de rango o logros: abre el cliente de LoL con tu cuenta.", 11, "dim").pack(anchor="w")
            self.slot = None
            return
        cols = self.cols()
        grid = ui.frame(parent)
        grid.pack(fill="x")
        for k in range(cols):
            grid.columnconfigure(k, weight=1, uniform="lg")
        for i, (key, label, value, sub, color, prev) in enumerate(tiles):
            self.tile(grid, i, cols, key, label, value, sub, color, prev, span=(cols - i % cols) if i == len(tiles) - 1 else 1)
        self.slot = ui.frame(parent)
        self.slot.pack(fill="x")
        ui.lbl(parent, "Datos de tu cliente de LoL. Pulsa cualquier ficha para ver el detalle. La posición exacta en el ranking de tu servidor "
                       "no la da el cliente; el puesto general es de op.gg.", 10, "dim", anchor="w",
               wraplength=min(self.ctx["width"] - 90, 760), justify="left").pack(anchor="w", pady=(8, 0))

    def next_rank(self, rk):
        order = list(TIERS_ES)
        if rk["key"] in ("MASTER", "GRANDMASTER", "CHALLENGER"):
            return None
        if rk["div"] in self.DIVS:
            return f"{rk['tier']} {self.DIVS[rk['div']]}"
        i = order.index(rk["key"]) + 1 if rk["key"] in order else None
        if i is None or i >= len(order):
            return None
        nk = order[i]
        return f"{TIERS_ES[nk]} IV" if nk not in ("MASTER", "GRANDMASTER", "CHALLENGER") else TIERS_ES[nk]

    DIV_VAL = {"IV": 0, "III": 1, "II": 2, "I": 3}

    def rank_val(self, rk):
        """Número para comparar rangos: hierro IV = 0, y +1 por cada división. Los rangos altos (sin divisiones) cuentan como la división I."""
        order = list(TIERS_ES)
        if not rk or rk.get("key") not in order:
            return None
        return order.index(rk["key"]) * 4 + self.DIV_VAL.get(rk.get("div"), 3)

    def d_compare(self, parent, rk, title, verb_up, verb_down, verb_same):
        """Compara un rango de referencia (tu pico o tu final de temporada) con el que tienes ahora."""
        ui = self.ui
        pr = self.pr
        cur = pr.get("solo") or pr.get("flex")
        row = ui.frame(parent)
        row.pack(fill="x", pady=4)
        ui.lbl(row, title.upper(), 10, "dim", True, width=110, anchor="w").pack(side="left")
        em = ui.emblem(rk["key"], 34)
        if em:
            ctk.CTkLabel(row, image=em, text="").pack(side="left", padx=(0, 8))
        ui.lbl(row, f"{rk['tier']} {rk['div']}".strip(), 13, TIER_COLORS.get(rk["key"], "fg"), True, anchor="w").pack(side="left")
        if cur:
            row2 = ui.frame(parent)
            row2.pack(fill="x", pady=4)
            ui.lbl(row2, "AHORA", 10, "dim", True, width=110, anchor="w").pack(side="left")
            em2 = ui.emblem(cur["key"], 34)
            if em2:
                ctk.CTkLabel(row2, image=em2, text="").pack(side="left", padx=(0, 8))
            ui.lbl(row2, f"{cur['tier']} {cur['div']}".strip() + f"  ·  {cur['lp']} PL", 13, TIER_COLORS.get(cur["key"], "fg"), True, anchor="w").pack(side="left")
            a, b = self.rank_val(cur), self.rank_val(rk)
            if a is not None and b is not None:
                d = a - b
                msg = (f"{verb_same}" if d == 0 else f"{verb_up}: {d} {'divisiones' if d > 1 else 'división'} por encima" if d > 0
                       else f"{verb_down}: {'te faltan' if -d > 1 else 'te falta'} {-d} {'divisiones' if -d > 1 else 'división'} para igualarlo")
                ui.lbl(parent, msg, 11, "good" if d >= 0 else "warn", True, anchor="w").pack(anchor="w", pady=(8, 0))

    def d_peak(self, parent):
        rk = (self.ex or {}).get("peak")
        if rk:
            self.d_compare(parent, rk, "Tu pico", "Estás por encima de tu pico", "Aún por debajo de tu pico", "Estás justo en tu pico")
        self.d_rank(parent, lines=False)

    def d_prev(self, parent):
        rk = (self.ex or {}).get("prev")
        if rk:
            self.d_compare(parent, rk, "Fin de la anterior", "Has subido respecto a la temporada pasada", "Has bajado respecto a la temporada pasada",
                           "Igual que al acabar la temporada pasada")
        self.d_rank(parent, lines=False)

    def d_rank(self, parent, lines=True):
        ui = self.ui
        pr, ex = self.pr, self.ex
        for title, rk in (("Solo / Dúo", pr.get("solo")), ("Flexible", pr.get("flex"))):
            row = ui.frame(parent)
            row.pack(fill="x", pady=4)
            ui.lbl(row, title.upper(), 10, "dim", True, width=84, anchor="w").pack(side="left")
            if not rk:
                ui.lbl(row, "Sin clasificar", 11, "dim").pack(side="left")
                continue
            em = ui.emblem(rk["key"], 34)
            if em:
                ctk.CTkLabel(row, image=em, text="").pack(side="left", padx=(0, 8))
            box = ui.frame(row)
            box.pack(side="left")
            ui.lbl(box, f"{rk['tier']} {rk['div']}".strip() + f"  ·  {rk['lp']} PL", 12, TIER_COLORS.get(rk["key"], "fg"), True, anchor="w").pack(anchor="w")
            nxt = self.next_rank(rk)
            if nxt:
                mini_bar(ui, box, min(rk["lp"], 100) / 100, "good", 200, 6).pack(anchor="w", pady=(4, 2))
                ui.lbl(box, f"Te faltan {max(0, 100 - rk['lp'])} PL para {nxt}", 10, "dim", anchor="w").pack(anchor="w")
            else:
                ui.lbl(box, f"{rk['w']}V {rk['l']}D · {round(rk['wr'] * 100)} %", 10, "dim", anchor="w").pack(anchor="w")
        info = []
        if lines and ex.get("peak"):
            info.append(f"Tu mejor rango de esta temporada: {ex['peak']['tier']} {ex['peak']['div']}".strip())
        if lines and ex.get("prev"):
            info.append(f"Acabaste la temporada anterior en {ex['prev']['tier']} {ex['prev']['div']}".strip())
        if info:
            ui.lbl(parent, "  ·  ".join(info), 10, "dim", anchor="w", wraplength=min(self.ctx["width"] - 130, 700), justify="left").pack(anchor="w", pady=(8, 0))

    def d_challenges(self, parent):
        ui = self.ui
        ch = (self.ex or {}).get("challenges") or {}
        es = lambda x: f"{x:.1f}".replace(".", ",")
        for c in sorted(ch.get("cats", []), key=lambda c: (c.get("pct") is None, c.get("pct") or 0)):
            row = ui.frame(parent)
            row.pack(fill="x", pady=4)
            ui.lbl(row, self.CATS.get(c["cat"], c["cat"].title()), 11, "fg", True, width=120 if self.ctx["width"] < 640 else 140, anchor="w").pack(side="left")
            ui.lbl(row, TIERS_ES.get(c["level"], c["level"].title()), 11, TIER_COLORS.get(c["level"], "fg"), True,
                   width=70 if self.ctx["width"] < 640 else 84, anchor="w").pack(side="left")
            narrow = self.ctx["width"] < 640
            mini_bar(ui, row, (c.get("pts", 0) / c["max"]) if c.get("max") else 0, "good", 60 if narrow else 110, 7).pack(side="left", padx=(0, 8))
            if not narrow:
                ui.lbl(row, f"{c.get('pts', 0)} / {c.get('max', '?')}", 10, "dim", width=90, anchor="w").pack(side="left")
            if c.get("pct") is not None:
                ui.lbl(row, f"top {es(c['pct'])} %" if narrow else f"entre el {es(c['pct'])} % mejor", 10,
                       "good" if c["pct"] <= 5 else "dim", anchor="w").pack(side="left")
        if ch.get("next"):
            ui.lbl(parent, f"Para el siguiente rango global de Retos te faltan {int(ch['next']):,} puntos.".replace(",", "."), 10, "dim", anchor="w").pack(
                anchor="w", pady=(8, 0))

    def d_mastery(self, parent):
        ui = self.ui
        top = (self.ctx["info"] or {}).get("mastery_top") or []
        if not top:
            ui.lbl(parent, "Sin datos de maestría por campeón: abre el cliente de LoL con tu cuenta y se leerán solos.", 11, "dim").pack(anchor="w")
            return
        mx = max(p for _, p in top) or 1
        for cid, pts in top[:6]:
            row = ui.frame(parent)
            row.pack(fill="x", pady=4)
            ui.champ(row, cid, 28, False).pack(side="left")
            ui.lbl(row, nucleo.name(cid, ui.champs), 11, "fg", True, width=120, anchor="w").pack(side="left", padx=8)
            mini_bar(ui, row, pts / mx, "good", 160, 7).pack(side="left", padx=(0, 8))
            ui.lbl(row, f"{pts // 1000} k" if pts >= 1000 else str(pts), 11, ui.acc, True, anchor="w").pack(side="left")

    def d_honor(self, parent):
        ui = self.ui
        lv = int((self.ex or {}).get("honor") or 0)
        row = ui.frame(parent)
        row.pack(anchor="w")
        for i in range(1, 6):
            tk.Frame(row, width=int(34 * ui.scale_px()), height=int(10 * ui.scale_px()),
                     bg=ui.hexm(ui.acc if i <= lv else PAL["border"])).pack(side="left", padx=2)
        ui.lbl(parent, f"Nivel {lv} de 5. El honor lo dan tus compañeros y rivales al acabar una partida si te has portado bien. Sube con el "
                       "tiempo y con buen comportamiento.", 10, "dim", anchor="w", justify="left", wraplength=min(self.ctx["width"] - 130, 640)).pack(
            anchor="w", pady=(8, 0))

    def d_streak(self, parent):
        ui = self.ui
        games = self.hist[:20]
        st = self.streaks() or {}
        ui.lbl(parent, "ÚLTIMAS 20 PARTIDAS", 10, "dim", True, anchor="w").pack(anchor="w")
        ui.dots(parent, [e["w"] for e in games[::-1]], 12).pack(anchor="w", pady=(4, 8))
        w = sum(1 for e in games if e["w"])
        ui.lbl(parent, f"{w} {'victoria' if w == 1 else 'victorias'} y {len(games) - w} {'derrota' if len(games) - w == 1 else 'derrotas'} ({round(w / max(1, len(games)) * 100)} %). Mejor racha de victorias guardada: "
                       f"{st.get('best', 0)}. Partidas guardadas: {st.get('n', 0)}.", 10, "dim", anchor="w", justify="left",
               wraplength=min(self.ctx["width"] - 130, 640)).pack(anchor="w")

    # ---- pestaña: modos ----
    def tab_modos(self, parent):
        ui = self.ui
        modes = (self.ctx["info"] or {}).get("modes") or []
        self.slot = None
        if not modes:
            ui.lbl(parent, "Aún no hay partidas guardadas por modo. LOL-E guarda las que ve: aparecerán cuando juegues con la app abierta.", 11, "dim").pack(anchor="w")
            return
        self.mode_slots = {}
        for m in modes:
            box = ui.frame(parent)
            box.pack(fill="x")
            row = ctk.CTkFrame(box, fg_color=PAL["card2"], corner_radius=10, border_width=1, border_color=PAL["card2"])
            row.pack(fill="x", pady=4)
            inner = ui.frame(row)
            inner.pack(fill="x", padx=12, pady=8)
            wr = m["wins"] / m["games"]
            ui.lbl(inner, m["name"], 12, "fg", True, True, width=150, anchor="w").pack(side="left")
            ui.lbl(inner, partidas(m["games"]), 10, "dim", width=76, anchor="w").pack(side="left")
            ui.lbl(inner, f"{wr * 100:.0f} %", 13, "good" if wr >= .5 else "bad", True, True, width=44).pack(side="left")
            ui.lbl(inner, "▸", 10, "dim").pack(side="right", padx=(8, 0))
            ui.dots(inner, m["last"]).pack(side="right")
            slot = ui.frame(box)
            slot.pack(fill="x")
            self.mode_slots[m["name"]] = slot
            ui.clickable(row, lambda n=m["name"], s=slot, r=row: self.open_mode(n, s, r))
            ui.tip(row, "Pulsa para ver tus últimas partidas y campeones en este modo")
        self.open_row = None

    def open_mode(self, mname, slot, row):
        ui = self.ui
        was = slot.winfo_children()
        for sl in self.mode_slots.values():  # un solo detalle abierto a la vez
            for ch in sl.winfo_children():
                ch.destroy()
        if was:
            return
        games = [e for e in self.hist if mode_of(e) == mname]
        wrap = ctk.CTkFrame(slot, fg_color=PAL["card"], corner_radius=10, border_width=1, border_color=PAL["border"])
        wrap.pack(fill="x", padx=8, pady=(0, 8))
        holder = ui.frame(wrap)
        holder.pack(fill="x", padx=12, pady=12)

        def fill(p):
            s = history.summary(games)
            if not games:
                ui.lbl(p, "No hay partidas guardadas con detalle en este modo.", 10, "dim").pack(anchor="w")
                return
            line = f"{partidas(s['n'])} {'guardada' if s['n'] == 1 else 'guardadas'} · {s['wins']}V {s['n'] - s['wins']}D"
            if s["kda"] is not None:
                line += f" · KDA {s['kda']:.2f}".replace(".", ",")
            durs = [e["d"] for e in games if e.get("d")]
            if durs:
                m_ = sum(durs) / len(durs)
                line += f" · {int(m_ // 60)}:{int(m_ % 60):02d} de media"
            ui.lbl(p, line, 11, "fg", anchor="w", wraplength=min(self.ctx["width"] - 140, 640), justify="left").pack(anchor="w")
            ui.dots(p, [e["w"] for e in games[:20][::-1]], 11).pack(anchor="w", pady=(8, 8))
            cnt, win = Counter(e["c"] for e in games), Counter(e["c"] for e in games if e["w"])
            r2 = ui.frame(p)
            r2.pack(anchor="w")
            for cid, g in cnt.most_common(4):
                cell = ui.frame(r2)
                cell.pack(side="left", padx=(0, 12))
                ui.champ(cell, cid, 30, False).pack(side="left")
                ui.lbl(cell, f" {g} · {round(win[cid] / g * 100)} %", 10, "good" if win[cid] * 2 >= g else "bad", True).pack(side="left")
        if ui.anim_on():
            ui.reveal(holder, fill)
        else:
            fill(holder)
