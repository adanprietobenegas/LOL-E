"""Pestaña «Análisis»: cifras clave, comparación por fases, marcador de los dos equipos, consejos y momentos clave.
"""
import tkinter as tk
import customtkinter as ctk
import analysis
import itemtext
from ui_analysis_util import ORDER, SORTS, mix, n, sg
from ui_kit import PAL


class TablasDelAnalisis:
    # ------------------------------------------------------------ marcador de los dos equipos
    def scoreboard(self, host, a, opp):
        ui = self.ui
        self.section(host, "LOS DOS EQUIPOS", "pulsa una columna para ordenar, como en el marcador del juego")
        top = ui.frame(host)
        top.pack(fill="x", pady=(0, 8))
        ui.seg(top, ["Por equipos", "Los 10 juntos"], "Los 10 juntos" if self.together else "Por equipos", self.set_together, height=26, width=240).pack(side="left", padx=(0, 12))
        ui.seg(top, SORTS, self.sort, self.set_sort, height=26).pack(side="left", fill="x", expand=True)
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        W = self.avail()
        wide = W >= 780
        groups = [(None, "LOS 10 JUGADORES")] if self.together else [(a["team"], "TU EQUIPO"), (300 - a["team"], "EQUIPO RIVAL")]
        for team, title in groups:
            keyf = {"Línea": lambda p: ORDER.index(p["role"]) if p["role"] in ORDER else 9, "KDA": lambda p: -(p["k"] + p["a"]) / max(1, p["d"]),
                    "Daño": lambda p: -p["dmg"], "Oro": lambda p: -p["gold"], "Súbditos": lambda p: -p["cs"], "Visión": lambda p: -p["vision"]}[self.sort]
            ps = sorted([p for p in a["players"].values() if team is None or p["team"] == team], key=keyf)
            metric = {"Oro": ("gold", "Oro"), "Súbditos": ("cs", "Súb."), "Visión": ("vision", "Vis.")}.get(self.sort, ("dmg", "Daño"))
            tmax = max((p[metric[0]] for p in a["players"].values()), default=1) or 1
            row_h, head = 36, 24
            H = head + row_h * len(ps) + 6
            cv = tk.Canvas(host, width=S(W), height=S(H), bg=ui.bg(host), highlightthickness=0, bd=0)
            cv.pack(anchor="w", pady=(0, 8))
            cv.image = []
            ui.rrect(cv, 0, 0, S(W) - 1, S(H) - 1, S(10), fill=self.hx("card2"), outline="")
            fb, f9, f11 = ui.tkf(11, True, False), ui.tkf(9, False, False), ui.tkf(11, False, False)
            dim, fg, acc = self.hx("dim"), self.hx("fg"), self.hx(ui.acc)
            bw = max(110, int(W * 0.15))
            x_kda, x_dmg = 190, 290
            x_items = W - 12 - 150
            span_end = (x_items if wide else W - 12) - 20
            x_gold = x_dmg + bw + 30
            gap = max(48, (span_end - x_gold - 40) / 3)
            x_cs, x_vis = x_gold + gap, x_gold + 2 * gap
            cv.create_text(S(12), S(13), text=title, fill=dim, font=ui.tkf(9, True, False), anchor="w")
            for x, t, key in ((x_kda, "K / D / A", "KDA"), (x_dmg, metric[1] if self.sort not in ("Oro", "Súbditos", "Visión") else "Daño", "Daño"),
                              (x_gold, "Oro", "Oro"), (x_cs, "Súb.", "Súbditos"), (x_vis, "Vis.", "Visión")):
                on = self.sort == key
                it = cv.create_text(S(x), S(13), text=t + (" ▾" if on else ""), fill=acc if on else dim, font=ui.tkf(9, on, False), anchor="w", tags=("h_" + key,))
                cv.tag_bind("h_" + key, "<Button-1>", lambda e, k=key: self.set_sort(k))
                cv.tag_bind("h_" + key, "<Enter>", lambda e, c=cv: c.configure(cursor="hand2"))
                cv.tag_bind("h_" + key, "<Leave>", lambda e, c=cv: c.configure(cursor=""))
            for i, p in enumerate(ps):
                y = head + row_h * i
                mine, rival = p["pid"] == a["me"], p["pid"] == opp
                if self.together:  # una franja marca el equipo de cada uno
                    cv.create_rectangle(S(5), S(y + 3), S(8), S(y + row_h - 3), fill=acc if p["team"] == a["team"] else self.hx("bad"), outline="")
                if mine or rival:
                    ui.rrect(cv, S(4), S(y + 1), S(W - 4), S(y + row_h - 1), S(8), fill=mix(self.hx("card2"), acc if mine else self.hx("bad"), 0.18), outline="")
                ph = ui.champ_photo(p["champ"], 26)
                if ph is not None:
                    cv.create_image(S(12), S(y + 5), image=ph, anchor="nw")
                    cv.image.append(ph)
                cv.create_text(S(46), S(y + 11), text=ui.fit(self.cname(p["champ"]), fb, S(130)), fill=fg, font=fb, anchor="w")
                cv.create_text(S(46), S(y + 25), text=self.rl(a, p["role"]) if self.rl(a, p["role"]) != "?" else "", fill=dim, font=f9, anchor="w")
                cv.create_text(S(x_kda), S(y + row_h / 2), text=f"{p['k']} / {p['d']} / {p['a']}", fill=fg, font=f11, anchor="w")
                cv.create_rectangle(S(x_dmg), S(y + 12), S(x_dmg + bw), S(y + 18), fill=self.hx("card"), outline="")
                cv.create_rectangle(S(x_dmg), S(y + 12), S(x_dmg + max(2, bw * p[metric[0]] / tmax)), S(y + 18), fill=acc if p["team"] == a["team"] else self.hx("bad"), outline="")
                cv.create_text(S(x_dmg), S(y + 28), text=n(p[metric[0]]), fill=dim, font=f9, anchor="w")
                cv.create_text(S(x_gold), S(y + row_h / 2), text=n(p["gold"]), fill=fg, font=f11, anchor="w")
                cv.create_text(S(x_cs), S(y + row_h / 2), text=str(p["cs"]), fill=fg, font=f11, anchor="w")
                cv.create_text(S(x_vis), S(y + row_h / 2), text=str(p["vision"]), fill=fg, font=f11, anchor="w")
                if wide:
                    for q, iid in enumerate(p["items"][:6]):
                        iph = ui.item_photo(iid, 22) if iid else None
                        if iph is not None:
                            it = cv.create_image(S(x_items + q * 25), S(y + 7), image=iph, anchor="nw")
                            cv.image.append(iph)
                            info = ui.items.get(iid)
                            if info:
                                ui.canvas_tip(cv, it, itemtext.tip(ui.items, iid))
                        else:
                            cv.create_rectangle(S(x_items + q * 25), S(y + 7), S(x_items + q * 25 + 22), S(y + 29), fill=self.hx("card"), outline="")

    # ------------------------------------------------------------ comparación por fases
    def table(self, host, a, opp):
        ui = self.ui
        o = analysis.player(a, opp)
        self.section(host, f"TÚ FRENTE A {self.cname(o['champ']).upper()}", "diferencia en cada momento · entre paréntesis, tú / rival")
        cp = analysis.checkpoints(a, opp)
        cols = [c for c in (5, 10, 15, 20) if c in cp] + ["final"]
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        W = self.avail()
        lab_w, row_h = 92, 44
        H = 30 + row_h * 4 + 6
        cv = tk.Canvas(host, width=S(W), height=S(H), bg=ui.bg(host), highlightthickness=0, bd=0)
        cv.pack(anchor="w")
        ui.rrect(cv, 0, 0, S(W) - 1, S(H) - 1, S(10), fill=self.hx("card2"), outline="")
        fb, f9, f12b = ui.tkf(10, True, False), ui.tkf(9, False, False), ui.tkf(13, True, False)
        dim, fg = self.hx("dim"), self.hx("fg")
        cw = (W - lab_w - 14) / len(cols)
        for j, c in enumerate(cols):
            cv.create_text(S(lab_w + cw * j + cw / 2), S(16), text="Final" if c == "final" else f"Minuto {c}", fill=dim, font=fb)
        rows = [("gold", "Oro"), ("xp", "Experiencia"), ("cs", "Súbditos"), ("lvl", "Nivel")]
        for i, (k, label) in enumerate(rows):
            y = 30 + row_h * i
            if i:
                cv.create_line(S(10), S(y), S(W - 10), S(y), fill=self.hx("border"))
            cv.create_text(S(14), S(y + row_h / 2), text=label, fill=fg, font=fb, anchor="w")
            for j, c in enumerate(cols):
                v = cp.get(c, {}).get(k)
                cx = S(lab_w + cw * j + cw / 2)
                if not v:
                    cv.create_text(cx, S(y + row_h / 2), text="—", fill=dim, font=f12b)
                    continue
                d = v[0] - v[1]
                col = self.hx("good") if d > 0 else self.hx("bad") if d < 0 else dim
                cv.create_text(cx, S(y + row_h / 2 - 7), text=("=" if d == 0 else sg(d)), fill=col, font=f12b)
                cv.create_text(cx, S(y + row_h / 2 + 11), text=f"({n(v[0])} / {n(v[1])})", fill=dim, font=f9)

    # ------------------------------------------------------------ cifras clave
    def kpis(self, host, a, opp):
        ui = self.ui
        m = analysis.me(a)
        o = analysis.player(a, opp) if opp is not None else None
        team = analysis.mates(a)
        tk_ = sum(1 for k in a["kills"] if (analysis.player(a, k["killer"]) or {}).get("team") == a["team"])
        kp = (m["k"] + m["a"]) / tk_ if tk_ else None
        tdmg = sum(p["dmg"] for p in team)
        vis_avg = sum(p["vision"] for p in team) / max(1, len(team))
        cards = [("K / D / A", f"{m['k']} / {m['d']} / {m['a']}", f"KDA {(m['k'] + m['a']) / max(1, m['d']):.2f}".replace(".", ",") + (f" · {kp * 100:.0f} % de las bajas" if kp is not None else ""), "fg"),
                 ("Oro", n(m["gold"]), (f"{sg(m['gold'] - o['gold'])} vs {self.cname(o['champ'])}" if o else ""), "good" if o and m["gold"] >= o["gold"] else "bad" if o else "fg"),
                 ("Súbditos", n(m["cs"]), (f"{sg(m['cs'] - o['cs'])} vs rival · {m['cs'] / max(1, a['dur'] / 60):.1f}/min".replace(".", ",") if o else ""), "fg"),
                 ("Daño", n(m["dmg"]), f"{m['dmg'] / tdmg * 100:.0f} % de tu equipo" if tdmg else "", "fg"),
                 ("Visión", str(m["vision"]), f"media de tu equipo {vis_avg:.0f}", "fg")]
        if a.get("queue") in analysis.ARAM_QUEUES:   # en ARAM los súbditos y la visión no cuentan: daño recibido y curación sí
            ttk = sum(p["taken"] for p in team) or 1
            cards[2] = ("Daño recibido", n(m["taken"]), f"{m['taken'] / ttk * 100:.0f} % de tu equipo", "fg")
            cards[4] = ("Curación", n(m["heal"]), f"mitigaste {n(m['mit'])}" if m["mit"] else "", "fg")
        row = ui.frame(host)
        row.pack(fill="x", pady=(0, 4))
        ncols = 3 if self.gv.width < 640 else 5   # siempre en rejilla pareja: las fichas salían de distinto alto y ancho
        if ncols:
            for k in range(ncols):
                row.grid_columnconfigure(k, weight=1, uniform="kp")
        for i, (lb, val, sub, col) in enumerate(cards):
            c = ctk.CTkFrame(row, fg_color=PAL["card2"], corner_radius=10)
            if ncols:
                c.grid(row=i // ncols, column=i % ncols, sticky="nsew", padx=(0 if i % ncols == 0 else 8, 0), pady=(0, 8),
                       columnspan=(ncols - i % ncols) if i == len(cards) - 1 else 1)   # la última, si queda sola en su fila, ocupa lo que falta
            else:
                c.pack(side="left", expand=True, fill="x", padx=(0 if i == 0 else 8, 0))
            ui.lbl(c, lb, 10, "dim").pack(anchor="w", padx=12, pady=(8, 0))
            ui.lbl(c, val, 15, col, True, True).pack(anchor="w", padx=12)
            ui.lbl(c, sub, 10, "dim", anchor="w", wraplength=max(56, (self.gv.width - 120) // (ncols or 5) - 14), justify="left").pack(anchor="w", padx=12, pady=(0, 8))

    # ------------------------------------------------------------ consejos
    def advice(self, host, a, opp, items=None):
        ui = self.ui
        items = items if items is not None else analysis.advice(a, opp, ui.champs)
        if not items:
            ui.lbl(host, "No hay nada destacable que decir de esta partida.", 11, "dim").pack(anchor="w")
            return
        for it in items[:9]:
            color = {"good": "good", "bad": "bad"}.get(it["tone"], "info")
            card = tk.Frame(host, bg=self.hx("card2"))
            card.pack(fill="x", pady=4)
            tk.Frame(card, bg=self.hx(color), width=4).pack(side="left", fill="y")
            inner = ui.frame(card)
            inner.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            ui.lbl(inner, it["title"], 12, "fg", True, anchor="w").pack(anchor="w")
            if it["detail"]:
                ui.lbl(inner, it["detail"], 10, "fg", anchor="w", justify="left", wraplength=max(240, self.gv.width - 150)).pack(anchor="w")
            if it["data"]:
                ui.lbl(inner, it["data"], 10, "dim", anchor="w", justify="left", wraplength=max(240, self.gv.width - 150)).pack(anchor="w", pady=(2, 0))
        ui.lbl(host, "Salen de restas y umbrales sencillos sobre la línea de tiempo del cliente; son orientativos y no tienen en cuenta lo que pasó fuera de los datos "
                     "(comunicación, decisiones, composición).", 10, "dim", anchor="w", justify="left", wraplength=max(260, self.gv.width - 110)).pack(anchor="w", pady=(8, 0))

    def events(self, a):
        """Lista de eventos para pintar: {t, kind, mine, cat, champs, text, part}."""
        m = analysis.me(a)
        T = a["team"]
        pl = lambda pid: analysis.player(a, pid)
        who = lambda pid: self.cname(pl(pid)["champ"]) if pl(pid) else "una torre o los súbditos"
        champ_of = lambda pid: [pl(pid)["champ"]] if pl(pid) else []
        ev = []
        for idx, k in enumerate(a["kills"]):
            if k["victim"] == m["pid"]:
                ev.append(dict(t=k["t"], kind="death", mine=False, cat="kd", champs=champ_of(k["killer"]), text="Moriste a manos de una torre o de los súbditos" if str(who(k['killer'])).startswith("una torre") else f"Te mató {who(k['killer'])}", part=True))
            elif k["killer"] == m["pid"]:
                ev.append(dict(t=k["t"], kind="kill", mine=True, cat="kd", champs=champ_of(k["victim"]), text=f"Mataste a {who(k['victim'])}", part=True))
            elif m["pid"] in k["assists"]:
                ev.append(dict(t=k["t"], kind="assist", mine=True, cat="kd", champs=champ_of(k["victim"]), text=f"Asististe en la muerte de {who(k['victim'])}", part=True))
            elif idx == 0:
                ev.append(dict(t=k["t"], kind="first", mine=None, cat="kd", champs=champ_of(k["killer"]), text=f"Primera sangre: {who(k['killer'])} mató a {who(k['victim'])}", part=False))
        for ob in a["objectives"]:
            mine = ob["team"] == T
            kind = {"DRAGON": "dragon", "BARON_NASHOR": "baron", "RIFTHERALD": "herald", "HORDE": "grubs", "ATAKHAN": "baron"}.get(ob.get("type"), "dragon")
            part = mine and (ob["killer"] == m["pid"] or m["pid"] in ob["assists"])
            ev.append(dict(t=ob["t"], kind=kind, mine=mine, cat="obj", champs=champ_of(ob["killer"]),
                           text=f"{ob['what'][:1].upper() + ob['what'][1:]} {'de tu equipo' if mine else 'del rival'}" + (" (participaste)" if part else ""), part=part))
        lanes = {"TOP_LANE": "superior", "MID_LANE": "central", "BOT_LANE": "inferior"}
        for t in a["towers"]:
            mine = t["owner"] != T  # lo derriba tu equipo si el edificio era del rival
            inhib = t["kind"] == "INHIBITOR_BUILDING"
            lane = lanes.get(t.get("lane"), "")
            what = "Inhibidor" if inhib else "Torre"
            ev.append(dict(t=t["t"], kind="inhib" if inhib else "tower", mine=mine, cat="tower", champs=champ_of(t["killer"]),
                           text=(f"{what} {lane} {'derribado' if inhib else 'derribada'} por tu equipo" if mine else f"{what} {lane} de tu equipo {'caído' if inhib else 'caída'}").replace("  ", " "), part=False))
        ev.sort(key=lambda e: e["t"])
        return ev

    def icon(self, cv, x, y, kind, col, r, ring=None):
        """Iconos sencillos dibujados con formas: asesinato ●, asistencia ○, muerte ▼, dragón ◆, Barón ⬢, Heraldo ◇, larvas □, torre ▮, inhibidor ⬡."""
        o = {"fill": col, "outline": ""}
        if ring:
            cv.create_oval(x - r - 3, y - r - 3, x + r + 3, y + r + 3, outline=ring, width=2)
        if kind in ("kill",):
            cv.create_oval(x - r, y - r, x + r, y + r, **o)
        elif kind in ("assist", "first"):
            cv.create_oval(x - r, y - r, x + r, y + r, outline=col, width=2)
        elif kind == "death":
            cv.create_polygon(x - r, y - r * 0.7, x + r, y - r * 0.7, x, y + r, **o)
        elif kind == "dragon":
            cv.create_polygon(x, y - r - 1, x + r + 1, y, x, y + r + 1, x - r - 1, y, **o)
        elif kind == "herald":
            cv.create_polygon(x, y - r - 1, x + r + 1, y, x, y + r + 1, x - r - 1, y, fill="", outline=col, width=2)
        elif kind == "baron":
            k = r + 1
            cv.create_polygon(x - k * 0.5, y - k, x + k * 0.5, y - k, x + k, y, x + k * 0.5, y + k, x - k * 0.5, y + k, x - k, y, **o)
        elif kind == "inhib":
            k = r + 1
            cv.create_polygon(x - k * 0.5, y - k, x + k * 0.5, y - k, x + k, y, x + k * 0.5, y + k, x - k * 0.5, y + k, x - k, y, fill="", outline=col, width=2)
        elif kind == "grubs":
            cv.create_rectangle(x - r + 1, y - r + 1, x + r - 1, y + r - 1, outline=col, width=2)
        else:  # torre
            cv.create_rectangle(x - r + 1, y - r, x + r - 1, y + r, **o)
            cv.create_rectangle(x - r + 3, y - r - 2, x - r + 5, y - r, **o)
            cv.create_rectangle(x + r - 5, y - r - 2, x + r - 3, y - r, **o)

    def set_mfilter(self, v):
        self.mfilter = v
        if not self.rerender("moments"):
            self.gv.sig = None
            self.gv.refresh(self.gui.make_ctx())

    def moments(self, host, a, ev):
        ui, gv = self.ui, self.gv
        if not ev:
            ui.lbl(host, "No hay eventos registrados en esta partida.", 11, "dim").pack(anchor="w")
            return
        cat = self.FILTERS[self.mfilter]
        ui.seg(host, list(self.FILTERS), self.mfilter, self.set_mfilter, height=26, width=min(440, gv.width - 120)).pack(anchor="w", pady=(0, 8))
        W = self.avail()
        self.timeline(host, a, ev, W, cat)
        ui.lbl(host, "● asesinato   ○ asistencia   ▼ muerte   ◆ dragón   ⬢ Barón   ◇ Heraldo   □ larvas   ▮ torre   ·   verde: tuyo o de tu equipo, rojo: rival, "
                     "aro dorado: participaste", 10, "dim", anchor="w", justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w", pady=(0, 8))
        shown = [e for e in ev if cat is None or e["cat"] == cat]
        for i, (name_, lo, hi) in enumerate(self.PHASES):
            part = [e for e in shown if lo <= e["t"] < hi]
            if not part:
                continue
            span = f"{lo}–{hi}'" if hi < 999 else f"{lo}' en adelante"
            ui.fold(host, f"{name_} · {span}", lambda p, part=part: self.rows(p, a, part, W), f"{len(part)} {'evento' if len(part) == 1 else 'eventos'}", f"an_ph{i}", i == 0, padx=0)

    def timeline(self, host, a, ev, W, cat):
        """Línea de tiempo horizontal: arriba objetivos y torres, abajo tus muertes, asesinatos y asistencias."""
        ui = self.ui
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        H, ml, mr = 92, 12, 12
        dur = max(a["minutes"][-1] if a["minutes"] else 1, 1)
        px = lambda t: ml + t / dur * (W - ml - mr)
        cv = tk.Canvas(host, width=S(W), height=S(H), bg=ui.bg(host), highlightthickness=0, bd=0)
        cv.pack(anchor="w", pady=(0, 8))
        card, dim = self.hx("card2"), self.hx("dim")
        for i, (name_, lo, hi) in enumerate(self.PHASES):
            x0, x1 = px(lo), px(min(hi, dur))
            if x1 <= x0:
                continue
            cv.create_rectangle(S(x0), S(0), S(x1), S(H - 18), fill=mix(card, self.hx("fg"), 0.05 if i % 2 else 0.0), outline="")
            cv.create_text(S(x0 + 8), S(10), text=name_.upper(), fill=dim, font=ui.tkf(8, True, False), anchor="w")
        cv.create_line(S(ml), S(H - 18), S(W - mr), S(H - 18), fill=self.hx("border"))
        for t in range(0, int(dur) + 1, 5):
            cv.create_text(S(px(t)), S(H - 8), text=f"{t}'", fill=dim, font=ui.tkf(8, False, False))
        ring = self.hx(ui.acc)
        order = list(ev)
        state = {"i": 0}

        def draw(e):
            y = S(34) if e["cat"] in ("obj", "tower") else S(64)
            col = self.color_of(e)
            if cat is not None and e["cat"] != cat:
                col = mix(card, col, 0.22)
            self.icon(cv, S(px(e["t"])), y, e["kind"], col, S(5), ring if (e["part"] and e["cat"] == "obj" and (cat is None or e["cat"] == cat)) else None)
            hot = cv.create_rectangle(S(px(e["t"]) - 7), y - S(9), S(px(e["t"]) + 7), y + S(9), outline="", fill="")
            ui.canvas_tip(cv, hot, f"{int(e['t'])}' · {e['text']}")

        def step():
            if not cv.winfo_exists():
                return
            n = max(1, len(order) // 22)  # unos 22 pasos: la animación dura menos de medio segundo
            for _ in range(n):
                if state["i"] < len(order):
                    draw(order[state["i"]])
                    state["i"] += 1
            if state["i"] < len(order):
                cv.after(16, step)
        if ui.anim_on():
            step()
        else:
            for e in order:
                draw(e)

    def rows(self, host, a, part, W):
        """Filas de una fase en un solo lienzo: minuto, icono, campeón implicado y texto; resalta la fila bajo el ratón."""
        ui = self.ui
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        RH = 30
        H = RH * len(part) + 4
        cv = tk.Canvas(host, width=S(W), height=S(H), bg=ui.bg(host), highlightthickness=0, bd=0)
        cv.pack(anchor="w", pady=(2, 4))
        cv.image = []
        card, fg, dim, acc = self.hx("card2"), self.hx("fg"), self.hx("dim"), self.hx(ui.acc)
        hl = cv.create_rectangle(0, 0, 0, 0, fill=mix(card, fg, 0.10), outline="")
        fb, f10 = ui.tkf(10, True, False), ui.tkf(10, False, False)
        for i, e in enumerate(part):
            y = i * RH + 2
            cv.create_line(S(8), S(y + RH), S(W - 8), S(y + RH), fill=self.hx("border"))
            cv.create_text(S(14), S(y + RH / 2), text=f"{int(e['t'])}'", fill=dim, font=fb, anchor="w")
            self.icon(cv, S(64), S(y + RH / 2), e["kind"], self.color_of(e), S(5), acc if e["part"] and e["cat"] == "obj" else None)
            x = 92
            for cid in e["champs"][:1]:
                ph = ui.champ_photo(cid, 22)
                if ph is not None:
                    cv.create_image(S(x), S(y + 4), image=ph, anchor="nw")
                    cv.image.append(ph)
                    x += 30
            cv.create_text(S(x), S(y + RH / 2), text=ui.fit(e["text"], f10, S(W - x - 20)), fill=fg, font=f10, anchor="w")

        def move(ev):
            i = int(ev.y / sx // RH)
            if 0 <= i < len(part):
                cv.coords(hl, 0, S(i * RH + 2), S(W), S(i * RH + 2 + RH))
        cv.bind("<Motion>", move)
        cv.bind("<Leave>", lambda e: cv.coords(hl, 0, 0, 0, 0))
