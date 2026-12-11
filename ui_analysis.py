"""Pestaña «Partida → Análisis»: cabecera con tu rival directo, cifras clave, gráficos minuto a minuto, comparación en cada fase,
marcador de los dos equipos, consejos con su dato y momentos clave. Los datos salen de analysis.py (línea de tiempo del cliente)."""
import tkinter as tk

import customtkinter as ctk

import analysis
import history
import lol_advisor as core
import modos
import nucleo
import patrones
import relato
from ui_history import fecha
from ui_kit import PAL
from ui_analysis_util import ORDER, n, sg
from ui_analysis_graficos import GraficosDelAnalisis
from ui_analysis_tablas import TablasDelAnalisis

ROLE_ES = analysis.ROLE_ES


SUMMARY_WIDE = 760   # desde este ancho el resumen va en tres columnas; por debajo, en franja y frases


def menu_games(games, gid, n=15):
    """Las partidas del desplegable: las `n` últimas y, si la que se está mirando es más antigua, también ella (antes el menú decía otra partida)."""
    shown = list(games[:n])
    return shown + [g for g in games[n:] if g["id"] == gid]


def lane_rival(a, opp):
    """El rival que se puede nombrar como «contra X»: tu rival de línea en una partida con líneas; None si se eligió otro para comparar."""
    try:
        return opp if a.get("queue") in analysis.SR_QUEUES and opp is not None and opp == analysis.default_opp(a) else None
    except Exception:
        return None


def summary_rows(a, adv, goal_result, goal_text):
    """Las frases del resumen de fin de partida: [(rótulo, frase, color)] con lo mejor, lo que mejorar y qué llevarte a la siguiente. Sale de los
    mismos consejos que el análisis; la fila sin contenido no aparece."""
    def junta(tone):
        titles = [x["title"] for x in adv or [] if x.get("tone") == tone][:2]
        return " · ".join(titles)
    rows = []
    if junta("good"):
        rows.append(("LO MEJOR", junta("good"), "good"))
    bad = [x["title"] for x in adv or [] if x.get("tone") == "bad"]
    if bad:
        rows.append(("PARA PULIR" if a.get("win") else "A MEJORAR", bad[0], "warn"))   # una sola cosa: la que más pesó
    next_ = goal_result[1] if goal_result else goal_text
    if next_:
        rows.append(("PARA LA SIGUIENTE", next_, "acc"))
    return rows


def low_vision_note(cmp):
    """Una frase si la visión por minuto de esta partida es la mitad (o menos) de tu media: no es lo que más pesó, pero se repite y es fácil de arreglar.
    '' si no hay datos o no es tan baja. `cmp`: el resultado de `analysis.vs_average`."""
    vp = (cmp or {}).get("vpm")
    if not vp or not vp[0] or not vp[1] or vp[0] > 0.5 * vp[1]:
        return ""
    f = lambda x: f"{x:.1f}".replace(".", ",")
    return f"Además, tu visión fue de {f(vp[0])} por minuto, menos de la mitad de tu media ({f(vp[1])})."


def summary_columns(adv, goal_result, goal_text, extra="", win=False):
    """Las columnas que acompañan al resultado en la ventana ancha: [(rótulo, titular, detalle, color)]. El objetivo (cumplido o no, o el de la
    siguiente) y UNA cosa a mejorar; si falta alguna de las dos, entra «Lo mejor»."""
    def sentence(t):
        t = (t or "").split(": ", 1)[-1]
        return t[:1].upper() + t[1:]
    cols = []
    if goal_result:
        cols.append(("TU OBJETIVO", "Cumplido" if goal_result[0] else "No cumplido", sentence(goal_result[1]), "good" if goal_result[0] else "warn"))
    elif goal_text:
        cols.append(("PARA LA SIGUIENTE", "Tu objetivo", sentence(goal_text), "acc"))
    bad = next((x for x in adv or [] if x.get("tone") == "bad"), None)
    if bad:
        cols.append(("PARA PULIR" if win else "A MEJORAR", bad["title"], (bad.get("detail", "") + (" " + extra if extra else "")).strip(), "warn"))
    good = [x for x in adv or [] if x.get("tone") == "good"]
    good.sort(key=lambda x: not x.get("detail"))   # primero los que traen explicación: una tarjeta sin texto no dice nada
    if good and len(cols) < 2:
        cols.append(("LO MEJOR", good[0]["title"], good[0].get("detail", ""), "good"))
    return cols


class AnalysisView(TablasDelAnalisis, GraficosDelAnalisis):
    def __init__(self, ui, gui, gv):
        self.ui, self.gui, self.gv = ui, gui, gv
        self.hover = None
        self.sort = "Línea"   # orden del marcador de equipos
        self.together = False  # marcador: por equipos o los 10 juntos
        self.mfilter = "Todo"  # filtro de los momentos clave
        self.nosec = False
        self.hosts, self.folds, self.cur = {}, {}, None   # cuerpo y cabecera de cada sección plegable, y los datos con que se pintó
        self.full = set()   # partidas de las que ya pediste el análisis completo

    # ------------------------------------------------------------ utilidades
    def rl(self, a, role):
        """Texto de la línea de un jugador; en ARAM no hay líneas."""
        return "" if a.get("queue") in analysis.ARAM_QUEUES else ROLE_ES.get(role, "?")

    def avail(self):
        """Ancho útil para lienzos, en unidades lógicas: el ancho de la ventana está en píxeles reales y los lienzos se escalan después."""
        return max(300, min(self.gv.width - 90, 1100))

    def hx(self, c):
        return self.ui.hexm(PAL[c]) if isinstance(c, str) and c in PAL else self.ui.hexm(c)

    def cname(self, cid):
        return self.ui.champs.get(cid, {}).get("name", "?")

    # ------------------------------------------------------------ entrada
    def render(self, host, ctx):
        ui, gv = self.ui, self.gv
        gv.load_games()
        if not gv.games:
            ui.empty(host, "Juega una con LoL abierto y aparecerá aquí con su análisis.", "Todavía no hay partidas guardadas", "JUNGLE")
            return
        ids = [g["id"] for g in gv.games]
        if gv.gid not in ids:
            gv.gid = ids[0]
        labels = {f"{fecha(g['t'])} · {ui.champs.get(g['c'], {}).get('name', g['c'])} · {'Victoria' if g['w'] else 'Derrota'}": g["id"] for g in menu_games(gv.games, gv.gid)}
        cur = next((k for k, v in labels.items() if v == gv.gid), list(labels)[0])
        bar = ui.frame(host)
        bar.pack(fill="x", pady=(0, 12))
        ui.lbl(bar, "Partida", 10, "dim").pack(side="left", padx=(0, 8))
        ui.menu(bar, list(labels), cur, lambda v: gv.pick_game(labels[v]), min(430, gv.width - 160)).pack(side="left")
        a = gv.data.get(gv.gid)
        if a is None:
            gv.data[gv.gid] = "cargando"
            self.gui.cmds.put(("analysis", int(gv.gid)))
            a = "cargando"
        if a == "cargando":
            # sin cliente la lectura no puede terminar: se dice, en vez de dejar «Leyendo…» para siempre
            ui.lbl(host, "Leyendo la línea de tiempo de la partida…" if ctx.get("linked") else
                   "Para analizar esta partida hace falta el cliente de League of Legends abierto: ábrelo y se leerá sola.",
                   11, "dim", anchor="w", justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w", pady=8)
            return
        if a == "no":
            ui.lbl(host, "El cliente ya no guarda la línea de tiempo de esta partida (solo conserva las más recientes) o LoL está cerrado.",
                   11, "dim", anchor="w", justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w", pady=(8, 4))
            have = [g for g in gv.games if isinstance(gv.data.get(g["id"]), dict)]
            if have:
                from ui_controles import small_btn
                small_btn(ui, host, "Ir a la última partida con análisis", lambda: gv.pick_game(have[0]["id"]), 240).pack(anchor="w", pady=4)
            else:
                ui.lbl(host, "Se analizan solas las partidas que acaban con LOL-E abierto; también puedes abrir una reciente desde el menú de arriba.",
                       10, "dim", anchor="w", justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w")
            return
        self.body(host, a)

    def body(self, host, a):
        ui, gv = self.ui, self.gv
        if a.get("queue") in analysis.ARAM_QUEUES:   # ARAM: sin rival de línea, todos los jugadores (ui_aram.py)
            import ui_aram
            ui_aram.body(self, host, a)
            return
        opp = gv.opp.get(gv.gid) or analysis.default_opp(a)
        if opp is None or analysis.player(a, opp) is None:
            opp = (analysis.enemies(a) or [{"pid": None}])[0]["pid"]
        self.nosec = True
        self.hosts, self.folds, self.cur = {}, {}, (a, opp)
        adv = analysis.advice(a, opp, ui.champs)
        if self.wants_summary():
            self.summary(host, a, opp, adv)
            return
        if str(gv.gid) in self.full and gv.games and str(gv.gid) == str(gv.games[0]["id"]):
            from ui_controles import small_btn
            small_btn(ui, host, "‹ Volver al resumen", self.show_summary, 180).pack(anchor="w", pady=(0, 8))
        self.header(host, a, opp, adv)
        self.media(host, a)
        self.kpis(host, a, opp)
        ev = self.events(a)
        nb, ng = sum(1 for x in adv if x["tone"] == "bad"), sum(1 for x in adv if x["tone"] == "good")
        if a.get("queue") in analysis.ARAM_QUEUES:
            ui.fold(host, "Lo más interesante de la partida", lambda p: self.advice(p, a, opp, adv), f"{len(adv)} datos", "an_advice", True, padx=0)
        else:
            ui.fold(host, "Consejos de esta partida", lambda p: self.advice(p, a, opp, adv),
                    f"{nb} a mejorar · {ng} bien" if adv else "sin nada destacable", "an_advice", True, padx=0)
        if a.get("queue") in modos.MAYHEM_QUEUES and any(p.get("aug") for p in a["players"].values()):
            import ui_mayhem
            ui.fold(host, "Mejoras elegidas", lambda p: ui_mayhem.analysis_block(ui, p, a, gv.width), "las de los 10 jugadores", "an_aug", True, padx=0)
        line, moments = relato.story(a)
        if line or moments:
            ui.fold(host, "Cómo se decidió", lambda p: self.story(p, line, moments), f"{len(moments)} {'momento' if len(moments) == 1 else 'momentos'}" if moments else "", "an_story", True, padx=0)
        mine = sum(1 for e in ev if e["cat"] == "kd" and e.get("part"))
        self.cur = (a, opp, ev)
        self.folds["moments"] = ui.fold(host, "Momentos clave", lambda p: self.mount("moments", p, a, opp, ev), f"{len(ev)} {'evento' if len(ev) == 1 else 'eventos'} · {mine} {'tuyo' if mine == 1 else 'tuyos'}", "an_moments", True, padx=0)
        self.folds["charts"] = ui.fold(host, "Evolución de la partida", lambda p: self.mount("charts", p, a, opp, ev), gv.chart, "an_charts", True, padx=0)
        if opp is not None:
            o = analysis.player(a, opp)
            g10 = analysis.at(a, analysis.diff(a, "gold_s", a["me"], opp), 10)
            ui.fold(host, f"Tú frente a {self.cname(o['champ'])}", lambda p: self.table(p, a, opp),
                    f"oro en el minuto 10: {sg(g10)}" if g10 is not None else "", "an_table", False, padx=0)
        self.folds["teams"] = ui.fold(host, "Los dos equipos", lambda p: self.mount("teams", p, a, opp, ev), f"orden: {self.sort.lower()}", "an_teams", False, padx=0)

    def story(self, p, line, moments):
        """Cómo se decidió la partida: la frase de arriba y los momentos que la inclinaron (de `relato.py`, solo con lo ya guardado)."""
        ui = self.ui
        if line:
            ui.lbl(p, line, 11, "fg", True, anchor="w", justify="left", wraplength=max(240, self.gv.width - 90)).pack(anchor="w", pady=(0, 8))
        for x in moments:
            ui.lbl(p, "•  " + x["text"], 10, {"good": "good", "bad": "bad"}.get(x["tone"], "dim"), anchor="w", justify="left", wraplength=max(240, self.gv.width - 90)).pack(anchor="w", pady=2)

    def wants_summary(self):
        """El resumen corto sale en tu partida más reciente hasta que pides el análisis completo (las antiguas se abren enteras; en la demostración, también)."""
        gv = self.gv
        return bool(gv.games) and str(gv.gid) == str(gv.games[0]["id"]) and str(gv.gid) not in self.full and not getattr(core, "DEMO_MODE", False)

    def show_full(self):
        self.full.add(str(self.gv.gid))
        self.gv.sig = None
        self.gv.refresh(self.gui.make_ctx(), True)

    def show_summary(self):
        self.full.discard(str(self.gv.gid))
        self.gv.sig = None
        self.gv.refresh(self.gui.make_ctx(), True)

    def summary(self, host, a, opp, adv):
        """Lo que se lee entre dos colas. Ancha: tres columnas (summary_wide); estrecha: franja con el resultado y los PL, y tres frases (summary_rows)."""
        ui, gv = self.ui, self.gv
        if gv.width >= SUMMARY_WIDE:
            self.summary_wide(host, a, opp, adv)
            return
        m = analysis.me(a)
        tone = "good" if a["win"] else "bad"
        card = ctk.CTkFrame(host, fg_color=PAL["card2"], corner_radius=12)
        card.pack(fill="x", pady=(0, 8))
        ui.reg("analisis.resumen", card)
        tk.Frame(card, width=int(5 * ui.scale_px()), bg=self.hx(tone)).pack(side="left", fill="y", padx=(8, 0), pady=12)
        row = ui.frame(card)
        row.pack(side="left", fill="x", expand=True, padx=12, pady=12)
        ui.champ(row, m["champ"], 48, False, self.hx(ui.acc)).pack(side="left", padx=(0, 12))
        lp = analysis.lp_for(nucleo.CACHE, gv.gid)
        if lp:   # primero lo de la derecha: si falta sitio se recorta el texto central, no los puntos
            right = ui.frame(row)
            right.pack(side="right")
            d = lp["d"]
            ui.lbl(right, f"{'+' if d > 0 else '−' if d < 0 else ''}{abs(d)} PL", 18, "good" if d > 0 else "bad" if d < 0 else "dim", True, True).pack(anchor="e")
            ui.lbl(right, analysis.rank_text(lp), 10, "dim").pack(anchor="e")
        mid = ui.frame(row)
        mid.pack(side="left")
        ui.lbl(mid, "Victoria" if a["win"] else "Derrota", 18, tone, True, True).pack(anchor="w")
        rival = lane_rival(a, opp)
        vs = f" contra {self.cname(analysis.player(a, rival)['champ'])}" if rival is not None else ""
        ui.lbl(mid, f"{self.cname(m['champ'])}{vs}  ·  {m['k']} / {m['d']} / {m['a']}", 10, "dim", anchor="w").pack(anchor="w")
        result = goal = None
        try:
            import patrones
            result, goal = self.goal_pair(a)
        except Exception:
            nucleo.log_exc("Objetivo en el resumen")
        narrow = gv.width < 640
        for title, text, color in summary_rows(a, adv, result, goal):
            line = ctk.CTkFrame(host, fg_color=PAL["card2"], corner_radius=10)
            line.pack(fill="x", pady=4)
            inner = ui.frame(line)
            inner.pack(fill="x", padx=16, pady=8)
            head = ui.lbl(inner, title, 9, ui.acc if color == "acc" else color, True, width=136 if not narrow else 0, anchor="w")
            head.pack(side="top" if narrow else "left", anchor="w")
            ui.lbl(inner, text, 12, "fg", anchor="w", justify="left", wraplength=max(220, gv.width - (140 if narrow else 290))).pack(side="top" if narrow else "left", anchor="w")
        self.summary_average(host)
        from ui_controles import small_btn
        small_btn(ui, host, "Ver el análisis completo", self.show_full, 220).pack(anchor="w", pady=(12, 4))

    def goal_pair(self, a):
        """(resultado del objetivo en esta partida | None, objetivo para la siguiente | None), según tu línea y tu campeón de esa partida."""
        import patrones
        m = analysis.me(a)
        role, cid = m.get("role") or "", m.get("champ") or 0
        pattern = patrones.current_for(nucleo.CACHE, role, cid)
        return patrones.result(a, pattern), patrones.goal(pattern, role, self.cname(cid) if cid else "")

    def goal_now(self, a):
        """(¿se cumplió? y frase | None, objetivo para la siguiente | None) según tu patrón de derrotas."""
        if a.get("queue") in modos.ARENA_QUEUES:   # sin línea ni objetivos de la Grieta: el patrón general salía igualmente («muertes antes del 15»)
            return None, None
        try:
            return self.goal_pair(a)
        except Exception:
            nucleo.log_exc("Objetivo en el resumen")
            return None, None

    def summary_wide(self, host, a, opp, adv):
        ui, gv = self.ui, self.gv
        m = analysis.me(a)
        try:
            extra = low_vision_note(self.average()[1])
        except Exception:
            extra = ""
        cols = summary_columns(adv, *self.goal_now(a), extra=extra, win=bool(a.get("win")))
        grid = ui.frame(host)
        grid.pack(fill="x")
        ui.reg("analisis.resumen", grid)
        total = len(cols) + 1
        wrap = max(150, (gv.width - 110) // total - 44)

        def column(i, title, color):
            c = ctk.CTkFrame(grid, fg_color=PAL["card2"], corner_radius=12)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if not i else 8, 0 if i == total - 2 else 8))
            grid.columnconfigure(i, weight=1, uniform="resumen")
            inner = ui.frame(c)
            inner.pack(fill="both", expand=True, padx=16, pady=16)
            head = ui.frame(inner)
            head.pack(anchor="w", pady=(0, 12))
            tk.Frame(head, width=int(4 * ui.scale_px()), height=int(14 * ui.scale_px()), bg=self.hx(color)).pack(side="left", padx=(0, 8))
            ui.lbl(head, title, 10, "dim", True).pack(side="left")
            return inner

        def line(parent, text, size, color, bold=False, pady=0):
            ui.lbl(parent, text, size, color, bold, bold and size >= 16, anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=(pady, 0))
        tone = "good" if a["win"] else "bad"
        first = column(0, "RESULTADO", tone)
        line(first, "Victoria" if a["win"] else "Derrota", 26, tone, True)
        lp = analysis.lp_for(nucleo.CACHE, gv.gid)
        if lp:
            d = lp["d"]
            line(first, f"{'+' if d > 0 else '−' if d < 0 else ''}{abs(d)} PL", 20, "fg", True, 4)
            line(first, analysis.rank_text(lp), 11, "dim", pady=2)
        who = ui.frame(first)
        who.pack(anchor="w", pady=(12, 0))
        ui.champ(who, m["champ"], 36, False, self.hx(ui.acc)).pack(side="left", padx=(0, 12))
        rival = lane_rival(a, opp)
        vs = f" contra {self.cname(analysis.player(a, rival)['champ'])}" if rival is not None else ""
        ui.lbl(who, f"{self.cname(m['champ'])}{vs}\n{m['k']} / {m['d']} / {m['a']}", 10, "dim", anchor="w", justify="left").pack(side="left")
        for i, (title, big, detail, color) in enumerate(cols, 1):
            color = ui.acc if color == "acc" else color
            box = column(i, title, color)
            line(box, big, 18, color, True)
            if detail:
                line(box, detail, 12, "fg", pady=8)
        self.summary_average(host)
        ctk.CTkButton(host, text="Ver el análisis completo", width=240, height=34, corner_radius=9, font=ui.font(12, True), fg_color=ui.acc,
                      text_color=PAL["bg"], hover_color=ui.acc, command=self.show_full).pack(pady=(16, 4))

    def mount(self, name, host, a, opp, ev):
        """Pinta una sección y guarda su contenedor para poder repintar solo esa."""
        self.hosts[name] = host
        {"moments": lambda: self.moments(host, a, ev), "charts": lambda: self.charts(host, a, opp), "teams": lambda: self.scoreboard(host, a, opp)}[name]()

    def rerender(self, name, summary=None):
        """Repinta una sola sección (si existe). Devuelve False si hay que reconstruir la pestaña entera."""
        host = self.hosts.get(name)
        if host is None and name in self.folds and self.folds[name].winfo_exists():
            if summary is not None:  # la sección está plegada y aún sin construir: se pintará bien al abrirla
                self.folds[name].set_summary(summary)
            return True
        if host is None or not host.winfo_exists() or not self.cur:
            return False
        a, opp = self.cur[0], self.cur[1]
        ev = self.cur[2] if len(self.cur) > 2 else []
        self.ui.clear(host)
        self.mount(name, host, a, opp, ev)
        if summary is not None and name in self.folds:
            self.folds[name].set_summary(summary)
        return True

    def section(self, host, title, sub=None):
        if self.nosec:
            return
        ui = self.ui
        row = ui.frame(host)
        row.pack(fill="x", pady=(16, 8))
        ui.lbl(row, title, 10, "dim", True).pack(side="left")
        if sub:
            ui.lbl(row, "   " + sub, 10, "dim").pack(side="left")

    # ------------------------------------------------------------ cabecera: tú contra tu rival
    def headline(self, host, a, adv):
        """La conclusión en una frase, antes de las cifras: lo primero que se lee al acabar la partida."""
        txt = analysis.headline(a, adv)
        if txt:
            self.ui.lbl(host, txt, 12, "fg", True, anchor="w", justify="left",
                        wraplength=max(260, self.gv.width - 110)).pack(anchor="w", pady=(0, 12))

    def share_button(self, host, e, extra):
        """«Guardar tarjeta de la partida»: una imagen sobria de esta partida para compartirla."""
        ui = self.ui
        msg = ui.lbl(host, "", 10, "good", anchor="w")

        def save():
            from tkinter import filedialog
            import wrapped
            path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("Imagen PNG", "*.png")], initialfile=f"LOL-E-partida-{e['id']}.png",
                                                title="Guardar la tarjeta de la partida")
            if not path:
                return
            try:
                champs = ui.champs
                icon = lambda cid: nucleo.ruta("icons", f"{champs[cid]['icon']}.png") if cid in champs and champs[cid].get("icon") else None
                wrapped.render_game(e, lambda cid: champs.get(cid, {}).get("name", "?"), icon, path, analysis.lp_for(nucleo.CACHE, e["id"]), extra)
                msg.configure(text=f"Guardada en {path}")
            except Exception as ex:
                nucleo.log_exc("Guardar la tarjeta de la partida")
                msg.configure(text=f"No se ha podido guardar ({type(ex).__name__}).", text_color=ui.hexm(PAL["bad"]))
        from ui_controles import small_btn
        btn = small_btn(ui, host, "Guardar tarjeta de la partida", save, 220)
        btn.pack(anchor="w", pady=(4, 8))
        ui.reg("analisis.tarjeta", btn)
        msg.pack(anchor="w")

    def average_bars(self, host, cmp, champ_name):
        """Cada dato de esta partida como una barra, con una marca donde está tu media: se ve de un vistazo en qué has estado por debajo."""
        rows = analysis.average_rows(cmp)
        if not rows:
            return
        ui = self.ui
        where = analysis.average_where(cmp, champ_name)
        ui.lbl(host, f"Frente a tu media {where}", 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 4))
        box = ui.frame(host)
        box.pack(anchor="w", pady=(0, 8))
        px = ui.scale_px()
        w, h = int(max(110, min(260, self.gv.width - 420)) * px), int(14 * px)
        for i, (label, now, avg, t_now, t_avg, tone) in enumerate(rows):
            ui.lbl(box, label, 11, "fg", anchor="w").grid(row=i, column=0, sticky="w", padx=(0, 12), pady=2)
            cv = tk.Canvas(box, width=w, height=h, bd=0, highlightthickness=0, bg=ui.bg(box))
            cv.grid(row=i, column=1, sticky="w", pady=2)
            top = max(now, avg) * 1.1 or 1
            cv.create_rectangle(0, int(3 * px), w, h - int(3 * px), fill=ui.hexm(PAL["well"]), width=0)
            cv.create_rectangle(0, int(3 * px), int(w * now / top), h - int(3 * px), fill=ui.hexm(PAL[tone]), width=0)
            x = int(w * avg / top)
            cv.create_rectangle(x - int(px), 0, x + int(px), h, fill=ui.hexm(PAL["fg"]), width=0)   # tu media
            ui.lbl(box, t_now, 11, "fg" if tone == "dim" else tone, True, anchor="w").grid(row=i, column=2, sticky="w", padx=(12, 8))
            ui.lbl(box, f"media {t_avg}", 10, "dim", anchor="w").grid(row=i, column=3, sticky="w")

    def average(self):
        """(esta partida en el historial | None, comparación con tu media, nombre de tu campeón)."""
        todas = history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
        este = next((g for g in todas if str(g["id"]) == str(self.gv.gid)), None)
        nombre = self.ui.champs.get((este or {}).get("c"), {}).get("name", "")
        return este, analysis.vs_average(este, todas), nombre

    def summary_average(self, host):
        """En el resumen de fin de partida, las barras frente a tu media en su propia tarjeta; sin muestra suficiente no aparece."""
        try:
            _, cmp, nombre = self.average()
            if not analysis.average_rows(cmp):
                return
            card = ctk.CTkFrame(host, fg_color=PAL["card2"], corner_radius=12)
            card.pack(fill="x", pady=(8, 0))
            inner = self.ui.frame(card)
            inner.pack(anchor="w", padx=16, pady=(12, 2))
            self.average_bars(inner, cmp, nombre)
        except Exception:
            nucleo.log_exc("Tu media en el resumen")

    def media(self, host, a):
        """Tu partida frente a tu media (con ese campeón si hay partidas suficientes): una barra por dato bajo el titular."""
        try:
            este, cmp, nombre = self.average()
            lineas = analysis.average_lines(cmp, nombre)
            self.average_bars(host, cmp, nombre)
            if este:
                self.share_button(host, este, [t for t, _ in lineas])
        except Exception:
            nucleo.log_exc("Tu partida frente a tu media")

    def header(self, host, a, opp, adv=None):
        ui, gv = self.ui, self.gv
        m = analysis.me(a)
        card = ctk.CTkFrame(host, fg_color=PAL["card2"], corner_radius=14)
        ui.reg("analisis.cabecera", card)
        card.pack(fill="x", pady=(0, 8))
        row = ui.frame(card)
        row.pack(fill="x", padx=16, pady=12)
        left = ui.frame(row)
        left.pack(side="left")
        ui.champ(left, m["champ"], 56, False, self.hx(ui.acc)).pack(side="left", padx=(0, 12))
        t = ui.frame(left)
        t.pack(side="left")
        ui.lbl(t, "TÚ", 10, "dim", True).pack(anchor="w")
        ui.lbl(t, self.cname(m["champ"]), 17, "fg", True, True).pack(anchor="w")
        ui.lbl(t, self.rl(a, m["role"]) or "ARAM", 10, "dim").pack(anchor="w")
        mid = ui.frame(row)
        mid.pack(side="left", expand=True)
        ui.lbl(mid, "Victoria" if a["win"] else "Derrota", 20, "good" if a["win"] else "bad", True, True).pack()
        ui.lbl(mid, f"{a['dur'] // 60}:{a['dur'] % 60:02d}", 11, "dim").pack()
        lp = analysis.lp_for(nucleo.CACHE, self.gv.gid)
        if lp:
            d = lp["d"]
            txt = f"{'+' if d > 0 else '−' if d < 0 else ''}{abs(d)} PL"
            ui.lbl(mid, txt, 13, "good" if d > 0 else "bad" if d < 0 else "dim", True).pack(pady=(2, 0))
            ui.lbl(mid, analysis.rank_text(lp, "ahora "), 10, "dim").pack()
        try:   # el objetivo que llevabas (sacado de tu patrón de derrotas): ¿se cumplió?
            res = self.goal_pair(a)[0]
        except Exception:
            res = None
        if res:
            ui.lbl(host, res[1], 11, "good" if res[0] else "warn", True, anchor="w", justify="left", wraplength=max(240, gv.width - 110)).pack(anchor="w", pady=(0, 8))
        if adv is not None:
            self.headline(host, a, adv)   # lo primero tras el resultado: la conclusión; después, con quién comparar
        if opp is None:
            return
        o = analysis.player(a, opp)
        right = ui.frame(row)
        right.pack(side="right")
        t2 = ui.frame(right)
        t2.pack(side="left", padx=(0, 12))
        ui.lbl(t2, "COMPARADO CON", 10, "dim", True, anchor="e").pack(anchor="e")
        ui.lbl(t2, self.cname(o["champ"]), 17, "fg", True, True, anchor="e").pack(anchor="e")
        ui.lbl(t2, (self.rl(a, o["role"]) or "ARAM") + ((" · el que más daño hizo" if a.get("queue") in analysis.ARAM_QUEUES else " · rival directo") if opp == analysis.default_opp(a) else ""),
               10, "dim", anchor="e").pack(anchor="e")
        ui.champ(right, o["champ"], 56, False, self.hx("bad")).pack(side="left")
        # el rival se puede cambiar: por si la línea no se deduce bien o quieres compararte con otro
        labels = {f"{self.cname(p['champ'])}" + (f" · {self.rl(a, p['role'])}" if self.rl(a, p['role']) else ""): p["pid"] for p in sorted(analysis.enemies(a), key=lambda p: ORDER.index(p["role"]) if p["role"] in ORDER else 9)}
        cur = next((k for k, v in labels.items() if v == opp), next(iter(labels), ""))   # con dos rivales de la misma etiqueta el diccionario pierde uno
        sel = ui.frame(host)
        sel.pack(fill="x", pady=(0, 8))
        ui.lbl(sel, "Comparar con", 10, "dim").pack(side="left", padx=(0, 8))
        ui.menu(sel, list(labels), cur, lambda v: self.set_opp(labels[v]), 240).pack(side="left")
        ui.lbl(host, ("En ARAM no hay líneas: por defecto, el rival que más daño hizo." if a.get("queue") in analysis.ARAM_QUEUES else
                      "La línea de cada jugador se deduce de si lleva Aplastar y de dónde estuvo en los minutos 3 a 9."), 10, "dim", anchor="w",
               justify="left", wraplength=max(260, gv.width - 110)).pack(anchor="w", pady=(0, 8))

    def set_together(self, v):
        self.together = v == "Los 10 juntos"
        if not self.rerender("teams"):
            self.gv.sig = None
            self.gv.refresh(self.gui.make_ctx())

    def set_sort(self, v):
        self.sort = v
        if not self.rerender("teams", f"orden: {v.lower()}"):
            self.gv.sig = None
            self.gv.refresh(self.gui.make_ctx())

    def set_opp(self, pid):
        self.gv.opp[self.gv.gid] = pid
        self.gv.sig = None
        self.gv.refresh(self.gui.make_ctx())


    # ------------------------------------------------------------ momentos clave
    PHASES = [("Inicio", 0, 14), ("Medio", 14, 25), ("Final", 25, 999)]
    FILTERS = {"Todo": None, "Mis K/D/A": "kd", "Objetivos": "obj", "Torres": "tower"}


