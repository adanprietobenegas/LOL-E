"""La pestaña «Estadísticas» de la pantalla Parche: cómo se mueven los campeones con el parche. Es un trozo de `PatchView` (usa `self`)."""
import tkinter as tk

import meta as metamod
import nucleo
import parche
import parche_stats
from ui_kit import ON_FILL

VERDICT = {"buff": ("▲  Mejora", "good"), "nerf": ("▼  Debilitación", "bad"), "mixed": ("◆  Mixto", "warn"), "adjust": ("●  Ajuste", "dim"), "new": ("★  Novedad", "info")}


def es_num(x, d=1, sign=False):
    if x is None:
        return "—"
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace(".", ",").replace("-", "−")


def es_int(n):
    return f"{int(n):,}".replace(",", ".")


class EstadisticasDelParche:
    # ------------------------------------------------------------ pestaña Estadísticas
    def stats_tab(self, v):
        ui = self.ui
        st = self.want_stats(v)
        if st == "cargando":
            self.msg("Descargando las estadísticas del parche (Lolalytics)…")
            return
        if isinstance(st, tuple):
            self.msg("No se han podido leer las estadísticas ahora mismo. Se reintenta solo en un par de minutos.", "warn")
            self.retry_later(125000)
            return
        cur, prev = st["cur"], st["prev"]
        if not cur:
            self.msg(f"Lolalytics aún no tiene partidas del parche {v}. Suelen aparecer a las pocas horas de salir el parche; se vuelve a mirar solo cada 10 minutos.")
            self.retry_later(610000)
            return
        rel, warn = parche_stats.reliability(cur, prev)
        self.st_data = (cur, prev, rel)
        self.st_ref = st.get("ref")
        if self.st_ref:
            warn = f"El {v} aún no tiene partidas: de referencia, las del parche {self.st_ref}. Se vuelve a mirar solo cada 10 minutos."
            self.retry_later(610000)
        tier_name = metamod.TIER_NAMES.get(self.tier(), self.tier())
        c = ui.card(self.content)
        row = ui.frame(c)
        row.pack(fill="x")
        left = ui.frame(row)
        left.pack(side="left", fill="x", expand=True)
        self.label(left, f"{parche_stats.summary_line(cur, prev)}", 12, "fg", True).pack(anchor="w")
        self.label(left, f"Partidas clasificatorias en solitario · {tier_name}, según tu rango · fuente: Lolalytics · se compara con el parche {st.get('pv') or '—'}",
                   9, "dim", wrap=max(260, self.width - 200)).pack(anchor="w", pady=(2, 0))
        if warn:
            w = tk.Frame(c, bg=self.hexm("well"))
            w.pack(fill="x", pady=(12, 0))
            tk.Frame(w, width=4, bg=self.hexm("warn")).pack(side="left", fill="y")
            tk.Label(w, text=warn, font=ui.tkf(10, False, False), fg=self.hexm("warn"), bg=self.hexm("well"), justify="left", anchor="w",
                     wraplength=int((self.width - 170) * ui.scale_px())).pack(side="left", padx=12, pady=8, fill="x")
        if not prev:
            self.label(c, f"Sin datos del parche anterior: se enseña el estado actual pero no se pueden calcular cambios.", 10, "dim").pack(anchor="w", pady=(8, 0))
        # filtros
        card = ui.card(self.content)
        lanes = [("all", "Todas las líneas")] + [(k, parche_stats.LANE_ES[k]) for k in parche_stats.LANES]
        narrow = self.width < 760
        r1 = self.pill_row(card, lanes, self.lane, self.set_lane, "lane", reserve=90 if narrow else 150)
        r1.pack(side="top" if narrow else "left", anchor="w")
        ui.reg("parche.lineas", r1)
        tail = ui.frame(card)
        tail.pack(side="top" if narrow else "right", anchor="w" if narrow else "e", pady=(8, 0) if narrow else 0)
        if self.mine():
            tg = self.pill(tail, "Solo mis campeones", self.only_mine, lambda: None)
            tg.pack(side="left", padx=(0, 8))
            tg.bind("<Button-1>", lambda e, t=tg: (self.flip_mine_stats(t)))
        self.stats_host = ui.frame(self.content)
        self.stats_host.pack(fill="x")
        self.render_stats()

    def flip_mine_stats(self, lab):
        self.only_mine = not self.only_mine
        lab._on = self.only_mine
        lab.configure(bg=self.hexm(self.ui.acc) if self.only_mine else self.hexm("well"), fg=self.hexm(ON_FILL) if self.only_mine else self.hexm("fg"))
        self.render_stats()

    def set_lane(self, k):
        self.lane = k
        self.render_stats()

    def render_stats(self):
        ui = self.ui
        self._tok += 1
        host = self.stats_host
        ui.clear(host)
        cur, prev, rel = self.st_data
        rows = parche_stats.compare(cur, prev)
        only = self.mine() if self.only_mine else None
        lane = None if self.lane == "all" else self.lane
        rk = parche_stats.rankings(rows, lane=lane, only=only, n=6, scale=rel)
        wid = max(280, (self.width - 150) / (2 if self.width >= 900 else 1))
        grid = ui.frame(host)
        grid.pack(fill="x", padx=0)
        cards = [
            ("SUBEN EN VICTORIAS", rk["wr_up"], "wr", "good", "Solo cambios que superan el margen de error"),
            ("BAJAN EN VICTORIAS", rk["wr_dn"], "wr", "bad", "Solo cambios que superan el margen de error"),
            ("SUBEN EN USO", rk["pr_up"], "pr", "info", "Puntos de uso en su línea"),
            ("BAJAN EN USO", rk["pr_dn"], "pr", "warn", "Puntos de uso en su línea"),
            ("LOS MÁS BANEADOS", rk["bans"], "br", "fg", "Porcentaje de partidas en que se banea"),
            ("MÁS BANEADOS QUE ANTES", rk["ban_up"], "bru", "warn", "Subida del baneo frente al parche anterior"),
        ]
        cols = 2 if self.width >= 900 else 1
        colf = []
        for i in range(cols):
            f = ui.frame(grid)
            f.pack(side="left", fill="both", expand=True, anchor="n", padx=(0, 8) if i < cols - 1 else 0)
            colf.append(f)
        for i, (title, data, kind, color, note) in enumerate(cards):
            if not prev and kind in ("wr", "pr", "bru"):
                continue
            self.stat_card(colf[i % cols], title, data, kind, color, note, wid)
        # evolución dentro del parche en curso (solo si LOL-E guardó fotos de varios días)
        if self.current() == (self.versions[0] if self.versions else None):
            mv, d0, d1 = parche_stats.movers(parche_stats.days(nucleo.CACHE, self.current(), self.tier()), lane=lane, only=only)
            if mv:
                fmt = lambda d: f"{int(d[8:10])}/{int(d[5:7])}"
                wid2 = max(280, self.width - 150)
                one = ui.frame(host)
                one.pack(fill="x", padx=0)
                self.stat_card(one, "EVOLUCIÓN DENTRO DEL PARCHE", mv, "wr", None, f"Victorias del {fmt(d0)} al {fmt(d1)}: solo cambios que superan el margen de error", wid2)
        # cambios de línea
        if prev:
            shifts = parche_stats.lane_shifts(rows, lane=lane, only=only)
            if shifts:
                self.shift_card(host, shifts)
            # efecto de las notas
            base = self.st_ref or self.current()   # las notas del parche del que son las cifras
            d = self.notes.get(base)
            if isinstance(d, dict):
                self.effects_card(host, rows, d, only, lane)
            elif d is None:
                self.want_notes(base)

    def stat_card(self, parent, title, data, kind, color, note, wid):
        ui = self.ui
        bg = self.hexm("card2")
        outer = tk.Frame(parent, bg=ui.bg(parent))
        outer.pack(fill="x", pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        inner = tk.Frame(card, bg=bg)
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text=title, font=ui.tkf(9, True, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w")
        tk.Label(inner, text=note, font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(0, 8))
        if not data:
            tk.Label(inner, text="Nada destacable con los filtros actuales.", font=ui.tkf(10, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=4)
            return
        for r in data:
            self.stat_row(inner, r, kind, color or ("good" if (r.get("dwr") or 0) > 0 else "bad"), bg)

    def stat_row(self, parent, r, kind, color, bg):
        ui = self.ui
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", pady=4)
        ph = ui.champ_photo(r["cid"], 32)
        ic = tk.Label(row, image=ph, bd=0, bg=bg) if ph is not None else tk.Frame(row, width=int(32 * ui.scale_px()), height=int(32 * ui.scale_px()), bg=self.hexm("well"))
        ic.image = ph
        ic.pack(side="left", padx=(0, 12))
        mid = tk.Frame(row, bg=bg)
        mid.pack(side="left", fill="x", expand=True)
        top = tk.Frame(mid, bg=bg)
        top.pack(anchor="w")
        tk.Label(top, text=nucleo.name(r["cid"], ui.champs), font=ui.tkf(11, True, False), fg=self.hexm("fg"), bg=bg).pack(side="left")
        tk.Label(top, text="  " + parche_stats.LANE_ES.get(r["lane"], r["lane"]), font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(side="left")
        if kind == "wr":
            big, sub = es_num(r["dwr"], 1, True) + " pts", f"{es_num(r['wr0'])} % → {es_num(r['wr'])} %  ·  {es_int(r['games'])} partidas"
        elif kind == "pr":
            big, sub = es_num(r["dpr"], 1, True) + " pts", f"uso {es_num(r['pr0'])} % → {es_num(r['pr'])} %  ·  victorias {es_num(r['wr'])} %"
        elif kind == "br":
            big, sub = es_num(r["br"]) + " %", (f"{es_num(r['dbr'], 1, True)} pts frente al anterior" if r["dbr"] is not None else "") + f"  ·  victorias {es_num(r['wr'])} %"
        else:
            big, sub = es_num(r["dbr"], 1, True) + " pts", f"baneo {es_num(r['br0'])} % → {es_num(r['br'])} %"
        tk.Label(mid, text=sub, font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w")
        tk.Label(row, text=big, font=ui.tkf(14, True, True), fg=self.hexm(color), bg=bg).pack(side="right", padx=(8, 0))
        self.pulsable(row, r["cid"], r["lane"])

    def pulsable(self, w, cid, lane):
        """Todo lo de esa fila abre la ficha del campeón en esa línea."""
        try:
            w.configure(cursor="hand2")
        except Exception:
            pass
        w.bind("<Button-1>", lambda e: self.gui.abrir_ficha(cid, lane))
        for h in w.winfo_children():
            self.pulsable(h, cid, lane)

    def shift_card(self, host, shifts):
        ui = self.ui
        bg = self.hexm("card2")
        outer = tk.Frame(host, bg=ui.bg(host))
        outer.pack(fill="x", padx=0, pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        inner = tk.Frame(card, bg=bg)
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text="CAMPEONES QUE CAMBIAN DE SITIO", font=ui.tkf(9, True, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w")
        tk.Label(inner, text="Cambia el reparto de las partidas de un campeón entre líneas (parche anterior → este)", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(0, 8))
        cols = 2 if self.width >= 900 else 1
        g = tk.Frame(inner, bg=bg)
        g.pack(fill="x")
        for i in range(cols):
            g.columnconfigure(i, weight=1, uniform="sh")
        for i, s in enumerate(shifts[:8]):
            cell = tk.Frame(g, bg=bg)
            cell.grid(row=i // cols, column=i % cols, sticky="ew", pady=4, padx=(0, 12))
            ph = ui.champ_photo(s["cid"], 32)
            ic = tk.Label(cell, image=ph, bd=0, bg=bg) if ph is not None else tk.Frame(cell, width=int(32 * ui.scale_px()), height=int(32 * ui.scale_px()), bg=self.hexm("well"))
            ic.image = ph
            ic.pack(side="left", padx=(0, 12))
            mid = tk.Frame(cell, bg=bg)
            mid.pack(side="left")
            tk.Label(mid, text=nucleo.name(s["cid"], ui.champs), font=ui.tkf(11, True, False), fg=self.hexm("fg"), bg=bg).pack(anchor="w")
            lane = parche_stats.LANE_ES.get(s["lane"], s["lane"])
            txt = (f"Pasa a jugarse sobre todo en {lane.lower()} ({es_num(s['share0'], 0)} % → {es_num(s['share'], 0)} %)" if s["kind"] == "main"
                   else f"{lane}: {es_num(s['share0'], 0)} % → {es_num(s['share'], 0)} % de sus partidas")
            tk.Label(mid, text=txt, font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg, justify="left", anchor="w").pack(anchor="w")
            tk.Label(cell, text=es_num(s["dshare"], 0, True) + " pts", font=ui.tkf(12, True, True), fg=self.hexm("info" if s["dshare"] > 0 else "warn"), bg=bg).pack(side="right", padx=(8, 0))
            self.pulsable(cell, s["cid"], s["lane"])

    def effects_card(self, host, rows, d, only, lane):
        """Qué ha pasado con los campeones que tocaron las notas: veredicto de Riot (estimado) frente a la variación real de su línea principal."""
        ui = self.ui
        eff = parche_stats.note_effects(parche.changes(d), rows, parche_stats.champion_index(ui.champs))
        eff = [e for e in eff if (only is None or e["cid"] in only) and (lane is None or e["lane"] == lane)]
        if not eff:
            return
        bg = self.hexm("card2")
        outer = tk.Frame(host, bg=ui.bg(host))
        outer.pack(fill="x", padx=0, pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        inner = tk.Frame(card, bg=bg)
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text="EFECTO DE LOS CAMBIOS DE LAS NOTAS", font=ui.tkf(9, True, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w")
        tk.Label(inner, text="Campeones tocados en este parche y cómo se mueve su línea principal. Una mejora que sube o una debilitación que baja es lo esperado; "
                             "con pocas partidas puede ser solo ruido.", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg, justify="left", anchor="w",
                 wraplength=int((self.width - 190) * ui.scale_px())).pack(anchor="w", pady=(0, 8))
        head = tk.Frame(inner, bg=bg)
        head.pack(fill="x")
        for text, w in (("Campeón", 0), ("Nota", 14), ("Victorias", 11), ("Uso", 9), ("Partidas", 9), ("", 3)):
            pass
        for e in eff:
            row = tk.Frame(inner, bg=bg)
            row.pack(fill="x", pady=4)
            ph = ui.champ_photo(e["cid"], 28)
            ic = tk.Label(row, image=ph, bd=0, bg=bg) if ph is not None else tk.Frame(row, width=int(28 * ui.scale_px()), height=int(28 * ui.scale_px()), bg=self.hexm("well"))
            ic.image = ph
            ic.pack(side="left", padx=(0, 12))
            tk.Label(row, text=nucleo.name(e["cid"], ui.champs), font=ui.tkf(11, True, False), fg=self.hexm("fg"), bg=bg, width=14, anchor="w").pack(side="left")
            vk, vcol = VERDICT.get(e["verdict"], VERDICT["adjust"])
            tk.Label(row, text=vk, font=ui.tkf(10, True, False), fg=self.hexm(vcol), bg=bg, width=15, anchor="w").pack(side="left")
            tk.Label(row, text=parche_stats.LANE_ES.get(e["lane"], e["lane"]), font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg, width=9, anchor="w").pack(side="left")
            dw = e["dwr"]
            tk.Label(row, text=("victorias " + es_num(dw, 1, True) + " pts") if dw is not None else "—", font=ui.tkf(10, True, False),
                     fg=self.hexm("good" if (dw or 0) > 0.3 else "bad" if (dw or 0) < -0.3 else "dim"), bg=bg, width=20, anchor="w").pack(side="left")
            tk.Label(row, text=("uso " + es_num(e["dpr"], 1, True) + " pts") if e["dpr"] is not None else "", font=ui.tkf(10, False, False), fg=self.hexm("dim"), bg=bg, width=14, anchor="w").pack(side="left")
            tk.Label(row, text=f"{es_int(e['games'])} partidas", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg, anchor="w").pack(side="left", padx=(0, 12))
            ex = e["expected"]
            mark, mcol, tip = (("✔", "good", "El cambio de victorias va en el sentido de la nota") if ex else
                               ("✖", "bad", "El cambio de victorias va al revés de lo que decía la nota") if ex is False else ("·", "dim", "Sin conclusión: cambio pequeño o nota con efectos mezclados"))
            m = tk.Label(row, text=mark, font=ui.tkf(12, True, False), fg=self.hexm(mcol), bg=bg)
            m.pack(side="right")
            ui.tip(m, tip)
