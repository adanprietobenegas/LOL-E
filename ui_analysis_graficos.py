"""Pestaña «Análisis»: los gráficos minuto a minuto y la ruta en el mapa.
"""
import tkinter as tk
import analysis
import patrones
from ui_analysis_util import CHARTS, mix, n, nice, sg


class GraficosDelAnalisis:
    # ------------------------------------------------------------ gráficos
    def charts(self, host, a, opp):
        ui, gv = self.ui, self.gv
        o = analysis.player(a, opp) if opp is not None else None
        names = [c for c in CHARTS if opp is not None or c in ("Oro del equipo", "Ruta en el mapa")]
        if a.get("queue") in analysis.ARAM_QUEUES:
            names = ["Oro del equipo"]   # sin rival de línea: solo la ventaja de oro de los equipos
        if gv.chart not in names:
            gv.chart = names[0]
        self.section(host, "EVOLUCIÓN DE LA PARTIDA")
        ui.seg(host, names, gv.chart, gv.set_chart, height=28).pack(fill="x", pady=(0, 8))
        self.hover = ui.lbl(host, "Pasa el ratón por el gráfico para ver cada minuto.", 10, "dim", anchor="w")
        self.hover.pack(anchor="w", pady=(0, 2))
        W = self.avail()
        if gv.chart == "Ruta en el mapa":
            self.path(host, a, min(W, 460))
        else:
            self.chart(host, a, opp, gv.chart, W)
        legend = {"Oro del equipo": "Ventaja de oro de tu equipo sobre el rival (verde = vais por delante, rojo = por detrás).",
                  "Oro vs rival": f"Tu oro menos el de {self.cname(o['champ']) if o else 'tu rival'}.",
                  "Experiencia": f"Tu experiencia menos la de {self.cname(o['champ']) if o else 'tu rival'}.",
                  "Súbditos": f"Súbditos y monstruos: tú (color) y {self.cname(o['champ']) if o else 'tu rival'} (gris).",
                  "Ruta en el mapa": "Tu posición al inicio de cada minuto; la cifra marca los minutos 0, 5, 10… Las bases están en las esquinas; ▲ son tus muertes."}[gv.chart]
        extra = "   ▲ tus muertes   ● tus asesinatos   ◆ objetivos épicos (verde: tuyos, rojo: rivales)" if gv.chart != "Ruta en el mapa" else ""
        ui.lbl(host, legend + extra, 10, "dim", anchor="w", justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w", pady=(2, 0))

    def chart(self, host, a, opp, which, W):
        ui = self.ui
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        H, ml, mb, mt, mr = 250, 56, 28, 14, 14
        mins = a["minutes"]
        m, o = analysis.me(a), analysis.player(a, opp) if opp is not None else None
        acc, good, bad, dim = self.hx(ui.acc), self.hx("good"), self.hx("bad"), self.hx("dim")
        card, border = self.hx("card2"), self.hx("border")
        if which == "Oro del equipo":
            data, diff = analysis.team_gold_diff(a), True
        elif which == "Oro vs rival":
            data, diff = analysis.diff(a, "gold_s", m["pid"], opp), True
        elif which == "Experiencia":
            data, diff = analysis.diff(a, "xp_s", m["pid"], opp), True
        else:
            data, diff = m["cs_s"], False
        second = o["cs_s"] if which == "Súbditos" and o else None
        vals = list(data) + (list(second) if second else [])
        if diff:
            top = nice(max(max(abs(v) for v in vals), 1))
            lo, hi = -top, top
        else:
            lo, hi = 0, nice(max(max(vals), 1) * 1.02)
        x0, x1 = mins[0], max(mins[-1], 1)
        px = lambda t: ml + (t - x0) / (x1 - x0) * (W - ml - mr)
        py = lambda v: mt + (hi - v) / (hi - lo) * (H - mt - mb)
        cv = tk.Canvas(host, width=S(W), height=S(H), bg=ui.bg(host), highlightthickness=0, bd=0)
        cv.pack(anchor="w", pady=(4, 0))
        cv.create_rectangle(S(ml), S(mt), S(W - mr), S(H - mb), fill=card, outline="")
        f9 = ui.tkf(9, False, False)
        for i in range(5):  # líneas horizontales y su escala
            v = lo + (hi - lo) * i / 4
            cv.create_line(S(ml), S(py(v)), S(W - mr), S(py(v)), fill=border)
            cv.create_text(S(ml - 6), S(py(v)), text=n(v) if which != "Súbditos" else str(int(v)), fill=dim, font=f9, anchor="e")
        step = 5 if x1 <= 40 else 10
        for t in range(0, int(x1) + 1, step):
            cv.create_text(S(px(t)), S(H - mb + 13), text=f"{t}'", fill=dim, font=f9)
        if diff:  # áreas: verde por encima de cero, rojo por debajo
            fp, fn = mix(card, good, 0.28), mix(card, bad, 0.28)
            for i in range(len(data) - 1):
                xa, xb, va, vb = px(mins[i]), px(mins[i + 1]), data[i], data[i + 1]
                if va * vb >= 0:
                    col = fp if (va + vb) >= 0 else fn
                    cv.create_polygon(S(xa), S(py(0)), S(xa), S(py(va)), S(xb), S(py(vb)), S(xb), S(py(0)), fill=col, outline="")
                else:
                    xc = xa + (xb - xa) * (va / (va - vb))
                    cv.create_polygon(S(xa), S(py(0)), S(xa), S(py(va)), S(xc), S(py(0)), fill=fp if va > 0 else fn, outline="")
                    cv.create_polygon(S(xc), S(py(0)), S(xb), S(py(vb)), S(xb), S(py(0)), fill=fp if vb > 0 else fn, outline="")
            cv.create_line(S(ml), S(py(0)), S(W - mr), S(py(0)), fill=dim)
        series = [(second, dim)] if second else []
        series.append((data, acc))
        for s, col in series:
            pts = [c for i, v in enumerate(s) for c in (S(px(mins[i])), S(py(v)))]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=col, width=max(2, S(2)))
        for c in analysis.CHECK:  # puntos de control: minutos 5, 10, 15 y 20
            v = analysis.at(a, data, c)
            if v is not None:
                cv.create_oval(S(px(c) - 3), S(py(v) - 3), S(px(c) + 3), S(py(v) + 3), fill=acc, outline="")
        # marcadores
        who = lambda pid: self.cname((analysis.player(a, pid) or {}).get("champ")) if analysis.player(a, pid) else "una torre o los súbditos"
        for k in a["kills"]:
            if k["victim"] == m["pid"]:
                x, y = S(px(k["t"])), S(H - mb)
                it = cv.create_polygon(x, y - S(10), x - S(6), y, x + S(6), y, fill=bad, outline="")
                ui.canvas_tip(cv, it, f"Minuto {k['t']:.0f}: te mató {who(k['killer'])}")
            elif k["killer"] == m["pid"]:
                x, y = S(px(k["t"])), S(H - mb - 6)
                it = cv.create_oval(x - S(4), y - S(4), x + S(4), y + S(4), fill=good, outline="")
                ui.canvas_tip(cv, it, f"Minuto {k['t']:.0f}: mataste a {who(k['victim'])}")
        for ob in a["objectives"]:
            x, y = S(px(ob["t"])), S(mt + 9)
            mine = ob["team"] == a["team"]
            it = cv.create_polygon(x, y - S(7), x + S(7), y, x, y + S(7), x - S(7), y, fill=good if mine else bad, outline="")
            ui.canvas_tip(cv, it, f"Minuto {ob['t']:.0f}: {ob['what']} ({'tu equipo' if mine else 'rival'})")
        guide = []
        ref = (analysis.team_gold_diff(a), None)

        def move(e):
            for it in guide:
                cv.delete(it)
            guide.clear()
            i = min(range(len(mins)), key=lambda k: abs(px(mins[k]) - e.x / sx))
            x = S(px(mins[i]))
            guide.append(cv.create_line(x, S(mt), x, S(H - mb), fill=dim, dash=(3, 3)))
            guide.append(cv.create_oval(x - S(4), S(py(data[i])) - S(4), x + S(4), S(py(data[i])) + S(4), fill=acc, outline=""))
            if which == "Súbditos":
                txt = f"minuto {mins[i]:.0f}: tú {data[i]} · {self.cname(o['champ']) if o else 'rival'} {second[i] if second else '-'}"
            elif which == "Oro del equipo":
                txt = f"minuto {mins[i]:.0f}: tu equipo {sg(data[i])} de oro"
            else:
                txt = f"minuto {mins[i]:.0f}: {sg(data[i])} frente a {self.cname(o['champ']) if o else 'tu rival'}" + \
                      (f"  (tú {n(m['gold_s' if which == 'Oro vs rival' else 'xp_s'][i])} · rival {n(o['gold_s' if which == 'Oro vs rival' else 'xp_s'][i])})" if o else "")
            if self.hover is not None and self.hover.winfo_exists():
                self.hover.configure(text=txt)
        cv.bind("<Motion>", move)

    def path(self, host, a, W):
        ui = self.ui
        sx = ui.scale_px()
        S = lambda v: int(v * sx)
        m = analysis.me(a)
        cv = tk.Canvas(host, width=S(W), height=S(W), bg=self.hx("card2"), highlightthickness=0, bd=0)
        cv.pack(anchor="w", pady=(4, 0))
        top = float(patrones.MAP)
        pts = [(p[0], p[1]) for p in m["pos"] if p[0] is not None]
        if len(pts) < 2:
            return
        cx = lambda x: x / top * (W - 24) + 12
        cy = lambda y: (1 - y / top) * (W - 24) + 12
        cv.create_line(S(10), S(W - 10), S(W - 10), S(10), fill=self.hx("border"), dash=(4, 4))
        for base, col in (((900, 900), self.hx("info")), ((14000, 14000), self.hx("bad"))):  # las dos bases
            cv.create_oval(S(cx(base[0]) - 9), S(cy(base[1]) - 9), S(cx(base[0]) + 9), S(cy(base[1]) + 9), outline=col, width=S(2))
        # un punto por minuto, del azul (inicio) al dorado (final); el trazo entre puntos es solo una guía tenue
        xy = [c for x, y in pts for c in (S(cx(x)), S(cy(y)))]
        cv.create_line(*xy, fill=mix(self.hx("card2"), self.hx("fg"), 0.22), width=max(1, S(1)))
        f9 = ui.tkf(9, True, False)
        first, last = self.hx("info"), self.hx(ui.acc)
        for i, (x, y) in enumerate(pts):
            col = mix(first, last, i / max(1, len(pts) - 1))
            r = 5 if i % 5 == 0 else 3
            it = cv.create_oval(S(cx(x) - r), S(cy(y) - r), S(cx(x) + r), S(cy(y) + r), fill=col, outline="")
            ui.canvas_tip(cv, it, f"Minuto {i}")
            if i % 5 == 0:
                cv.create_text(S(cx(x) + 12), S(cy(y) - 10), text=f"{i}'", fill=self.hx("fg"), font=f9)
        deaths = [k for k in a.get("kills") or [] if k.get("victim") == a["me"] and k.get("x") is not None and k.get("y") is not None]
        for k in deaths:   # tus muertes, en el punto exacto donde ocurrieron
            x, y = cx(k["x"]), cy(k["y"])
            tri = cv.create_polygon(S(x), S(y - 7), S(x - 6), S(y + 5), S(x + 6), S(y + 5), fill=self.hx("bad"), outline=self.hx("card2"))
            ui.canvas_tip(cv, tri, f"Muerte en el minuto {k['t']:.0f}")
        self.hover.configure(text="Cada punto es un minuto; las cifras marcan los minutos 0, 5, 10…" + (f" Los triángulos rojos son {'tu única muerte' if len(deaths) == 1 else f'tus {len(deaths)} muertes'}." if deaths else ""))

    def color_of(self, e):
        if e["kind"] == "first":
            return self.hx("dim")
        if e["kind"] == "death":
            return self.hx("bad")
        return self.hx("good") if e["mine"] else self.hx("bad")
