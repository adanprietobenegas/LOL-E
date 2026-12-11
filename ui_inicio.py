"""Tarjetas de Inicio y de la cabecera: perfil, recorrido, espera, modos, logros, forma, resumen de partida, repertorio y la franja de perfil."""
import json, time
import customtkinter as ctk
import form
import history
import players
import lol_advisor as core
import nucleo
import ui_aspecto
import ui_semana
from players import TIERS_ES
from ui_kit import PAL, TIER_COLORS, ROLES_ES, ON_FILL, partidas
from ui_history import mode_of
from ui_section import Section, ago_text, history_cached
from ui_resumen_inicio import SummaryCard  # noqa: F401  (siguen siendo de este módulo para quien las importe de aquí)


# ------------------------------------------------------------------ pantalla de espera

def racha_derrotas(form):
    """«Racha: N derrotas seguidas», contando las últimas de tus 5 partidas (no solo «3»: con 4 o 5 decía 3), o "" si no llegan a 3. No es la de la sesión, que cuenta
    desde que empezaste a jugar hoy (aviso de sesión): por eso lo dice así."""
    n = 0
    for w in reversed(list(form or [])):
        if w:
            break
        n += 1
    if n < 3:
        return ""
    return f"Racha: {n}{'+' if n >= len(form) else ''} derrotas seguidas (de tus últimas 5)"


def rank_block(ui, parent, title, rk):
    box = ctk.CTkFrame(parent, fg_color=PAL["card2"], corner_radius=12)
    inner = ui.frame(box)
    inner.pack(fill="x", padx=12, pady=12)
    ui.lbl(inner, title.upper(), 10, "dim", True).pack(anchor="w")
    row = ui.frame(inner)
    row.pack(anchor="w", pady=(4, 0))
    if rk:
        em = ui.emblem(rk["key"], 44)
        if em:
            ctk.CTkLabel(row, image=em, text="").pack(side="left", padx=(0, 12))
        txt = ui.frame(row)
        txt.pack(side="left")
        ui.lbl(txt, f"{rk['tier']} {rk['div']}".strip(), 15, TIER_COLORS.get(rk["key"], "fg"), True, True).pack(anchor="w")
        ui.lbl(txt, f"{rk['lp']} PL  ·  {rk['w']}V {rk['l']}D  ·  {rk['wr'] * 100:.0f} %", 10, "dim", anchor="w", wraplength=170,
               justify="left").pack(anchor="w")
        note = players.rank_note(rk)
        if note:
            ui.lbl(inner, note, 10, "warn", True, anchor="w", justify="left", wraplength=260).pack(anchor="w", pady=(8, 0))
    else:
        ui.lbl(row, "Sin clasificar", 13, "dim", True).pack(anchor="w", pady=12)
    return box


class ProfileCard(Section):
    def key(self, ctx):
        i = ctx["info"] or {}
        return (json.dumps(i.get("profile"), sort_keys=True, default=str), tuple(i.get("form", [])), i.get("games"), self.narrow(ctx))

    @staticmethod
    def narrow(ctx):
        return ctx.get("width", 1000) < 700

    def build(self, ctx):
        ui = self.ui
        info = ctx["info"] or {}
        pr = info.get("profile") or {}
        c = ui.card(self.box, hero=True)
        ui.reg("inicio.perfil", c)
        if not ctx["info"]:   # aún sin cuenta (cliente cerrado o iniciando sesión): nada de rangos «Sin clasificar» que parezcan un dato tuyo
            ui.lbl(c, "Sin conexión con el cliente", 16, "fg", True).pack(anchor="w")
            ui.lbl(c, "Abre el cliente de League e inicia sesión: aquí aparecerán tu perfil, tus rangos y tus últimas partidas.", 11, "dim",
                   anchor="w", justify="left", wraplength=max(240, ctx.get("width", 1000) - 120)).pack(anchor="w", pady=(4, 0))
            return
        top = ui.frame(c)
        top.pack(fill="x")
        img = ui.profile_icon(pr["icon"], 56) if pr.get("icon") else None
        if img:
            ctk.CTkLabel(top, image=img, text="").pack(side="left", padx=(0, 16))
        mid = ui.frame(top)
        mid.pack(side="left")
        ui.lbl(mid, pr.get("name") or "Invocador", 20, "fg", True, True).pack(anchor="w")
        sub = f"#{pr['tag']}   ·   Nivel {pr['level']}" if pr.get("tag") else ""
        ui.lbl(mid, sub, 11, "dim").pack(anchor="w")
        narrow = self.narrow(ctx)   # en estrecho el nombre y las 5 partidas no caben en la misma fila, ni los rangos en dos columnas
        side = "w" if narrow else "e"
        right = ui.frame(c if narrow else top)
        if narrow:
            right.pack(fill="x", pady=(8, 0))
        else:
            right.pack(side="right", anchor="n")
        ui.lbl(right, "ÚLTIMAS 5 PARTIDAS", 10, "dim", True).pack(anchor=side)
        row = ui.frame(right)
        row.pack(anchor=side, pady=(4, 0))
        for w in info.get("form") or []:
            ctk.CTkLabel(row, text="V" if w else "D", width=26, height=24, corner_radius=7, font=ui.font(11, True, True),
                         fg_color=PAL["good" if w else "bad"], text_color=ON_FILL).pack(side="left", padx=2)
        if not info.get("form"):
            ui.lbl(row, "—", 12, "dim").pack()
        racha = racha_derrotas(info.get("form"))
        if racha:
            ui.lbl(right, racha, 10, "warn", True).pack(anchor=side, pady=(4, 0))
        grid = ui.frame(c)
        grid.pack(fill="x", pady=(12, 0))
        cols = 1 if narrow else 2
        for k in range(cols):
            grid.columnconfigure(k, weight=1, uniform="rk")
        rank_block(ui, grid, "Solo / Dúo", pr.get("solo")).grid(row=0, column=0, sticky="ew", padx=(0, 0 if narrow else 4))
        rank_block(ui, grid, "Flexible", pr.get("flex")).grid(row=1 if narrow else 0, column=cols - 1, sticky="ew",
                                                             padx=(0 if narrow else 4, 0), pady=(8 if narrow else 0, 0))
        if pr.get("prem"):
            rank_block(ui, grid, "Clasificatorias de 5", pr["prem"]).grid(row=2 if narrow else 1, column=0, columnspan=cols, sticky="ew", pady=(8, 0))


class TourOffer(Section):
    """Una tarjeta pequeña, una sola vez, para quien acaba de instalar la app (sin historial guardado): ofrece el recorrido guiado de la demostración. «Ahora no» no vuelve a preguntar
    (el botón «?» de la cabecera siempre lleva a la guía). Nunca sale en la propia demostración ni con partidas ya guardadas."""

    def wanted(self):
        try:
            if self.ui.conf.get("tour_offered") or getattr(core, "DEMO_MODE", False):
                return False
            return bool(self.ui.conf.get("tour_pending")) or not history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
        except Exception:
            return False

    def key(self, ctx):
        return (self.wanted(), ui_aspecto.quiere(self.ui) if not self.wanted() else False)

    def build(self, ctx):
        if not self.wanted():
            if ui_aspecto.quiere(self.ui):
                ui_aspecto.franja(self, ctx)
            return
        ui = self.ui
        c = ui.card(self.box, pad=4)
        ui.lbl(c, "¿Primera vez en LOL-E?", 15, "fg", True, True).pack(anchor="w")
        ui.autowrap(ui.lbl(c, "Te enseño la app en 3 o 4 minutos con una demostración: datos de ejemplo, todo lo que verás al buscar partida, elegir campeón, jugar y revisar. "
                              "No toca tus datos.", 11, "dim", anchor="w", justify="left"), c).pack(anchor="w", pady=(4, 8))
        row = ui.frame(c)
        row.pack(anchor="w")

        def done(launch):
            ui.conf["tour_offered"] = True
            nucleo.save_conf(ui.conf)
            if launch:
                ui.launch_demo()
            self.refresh(ctx, force=True)
        ctk.CTkButton(row, text="Ver el recorrido guiado", height=34, corner_radius=10, font=ui.font(12, True), fg_color=ui.acc, text_color=PAL["bg"], hover_color=ui.acc,
                      command=lambda: done(True)).pack(side="left")
        ctk.CTkButton(row, text="Ahora no", height=34, corner_radius=10, font=ui.font(12), fg_color=PAL["card2"], text_color=PAL["fg"], hover_color=PAL["border"],
                      command=lambda: done(False)).pack(side="left", padx=(8, 0))


class WaitCard(Section):
    def session_line(self):
        """«Esta sesión: 1V 3D · −41 PL» (2 o más partidas seguidas, la última hace menos de 2 horas); '' si no toca."""
        try:
            import analysis, sesion
            games = history_cached()
            return sesion.summary_line(sesion.current(games, int(time.time() * 1000)), lambda gid: analysis.lp_for(nucleo.CACHE, gid))
        except Exception:
            return ""

    def tilt(self):
        """Aviso de sesión (2+ derrotas seguidas) con tu propio dato, para antes de entrar en otra cola; None si no toca."""
        try:
            import sesion
            games = history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
            return sesion.tilt_note(sesion.current(games, int(time.time() * 1000)), sesion.after_losses(games))
        except Exception:
            return None

    def last_game(self):
        """(partida, PL ganados o perdidos | None, objetivo | None) de lo último que jugaste, o None. Solo lee lo que ya está guardado."""
        try:
            games = history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
            e = next((g for g in games if not g.get("rm") and g.get("t")), None)
            if e is None:
                return None
            import analysis
            lp = analysis.lp_for(nucleo.CACHE, e.get("id"))
            goal = None
            try:
                import patrones
                role = e.get("r") or ""
                goal = None if ui_semana.hay_elegido() else patrones.goal(patrones.current_for(nucleo.CACHE, role), role)
            except Exception:
                pass
            return e, (lp or {}).get("d"), goal
        except Exception:
            nucleo.log_exc("Tu última partida")
            return None

    def key(self, ctx):
        last = self.last_game()
        return (ctx["msg"], ctx["linked"], ctx.get("phase"), self.tilt(), self.session_line(), last and (last[0].get("id"), last[1], last[2], ago_text(last[0].get("t", 0))), ui_semana.clave())

    def draw_last(self, ctx):
        last = self.last_game()
        if last is None:
            return
        ui, (e, lp, goal) = self.ui, last
        c = ui.card(self.box, "Tu última partida")
        row = ui.frame(c)
        row.pack(fill="x")
        if e.get("c") in ui.champs:
            ui.champ(row, e["c"], 44, False, "#3ddc84" if e.get("w") else "#ff5a5f").pack(side="left", padx=(0, 12))
        if e.get("id") is not None:
            ctk.CTkButton(row, text="Ver análisis", width=110, height=30, corner_radius=10, font=ui.font(11, True), fg_color=PAL["card2"], text_color=PAL["fg"],
                          hover_color=PAL["border"], command=lambda g=str(e["id"]): ui.open_analysis(g)).pack(side="right")
        mid = ui.frame(row)
        mid.pack(side="left", fill="x", expand=True)
        title = "Victoria" if e.get("w") else "Derrota"
        if lp is not None:
            title += f"  ·  {'+' if lp > 0 else '−' if lp < 0 else '±'}{abs(lp)} PL"
        ui.lbl(mid, title, 15, "good" if e.get("w") else "bad", True, True).pack(anchor="w")
        bits = [nucleo.name(e["c"], ui.champs) if e.get("c") in ui.champs else "", mode_of(e)]
        if e.get("k") is not None:
            bits.append(f"{e['k']} / {e['de']} / {e['a']}")
        bits.append(ago_text(e.get("t", 0)))
        ui.lbl(mid, "  ·  ".join(x for x in bits if x), 10, "dim", anchor="w").pack(anchor="w")
        ui_semana.linea(self, ctx, c, goal)

    def build(self, ctx):
        ui = self.ui
        c = ui.card(self.box, pad=4)
        row = ui.frame(c)
        row.pack(fill="x")
        ui.lbl(row, "●", 12, "good" if ctx["linked"] else "warn").pack(side="left", padx=(0, 8))
        # el título dice lo que toca hacer ahora; la pista va debajo, en su propia línea (al lado se montaba sobre el título en ventanas estrechas)
        ui.lbl(row, "Esperando la selección de campeón" if ctx["linked"] else "Abre League of Legends", 13, "fg", True, True).pack(side="left")
        queued = {"Matchmaking": "Buscando partida: esta ventana se activa sola al empezar la selección.",
                  "ReadyCheck": "Partida encontrada: en cuanto aceptéis todos, aquí aparece la selección."}.get(ctx.get("phase"))
        hint = ((queued or "Entra en una cola: esta ventana se activa sola al empezar la selección.") if ctx["linked"]
                else "Después entra en una cola: esta ventana se activa sola al empezar la selección.")
        ui.autowrap(ui.lbl(c, hint, 10, "dim", anchor="w", justify="left"), c).pack(anchor="w", pady=(4, 0))
        sess = self.session_line()
        if sess and ctx["linked"]:
            ui.lbl(c, sess, 11, "fg", True, anchor="w").pack(anchor="w", pady=(8, 0))
        note = self.tilt()
        if note and ctx["linked"]:
            lab = ui.autowrap(ui.lbl(c, note, 10, "warn", True, anchor="w", justify="left"), c)
            lab.pack(anchor="w", pady=(8, 0))
            ui.reg("inicio.sesion", lab)
        msg = ctx["msg"] or ""
        if msg and not any(s in msg for s in ("Conectado al cliente", "Abre el cliente", "Esperando al cliente", "Historial cargado")):
            ui.autowrap(ui.lbl(c, msg, 10, "dim", anchor="w", justify="left"), c).pack(anchor="w", pady=(2, 0))
        self.draw_last(ctx)


class ModesCard(Section):
    def key(self, ctx):
        return json.dumps((ctx["info"] or {}).get("modes"), default=str)

    def build(self, ctx):
        ui = self.ui
        modes = (ctx["info"] or {}).get("modes") or []
        if not modes:
            return
        c = ui.card(self.box, "Tus modos de juego")
        for m in modes:
            row = ui.frame(c)
            row.pack(fill="x", pady=4)
            wr = m["wins"] / m["games"]
            ui.lbl(row, m["name"], 12, "fg", True, True, width=92, anchor="w").pack(side="left")
            ui.lbl(row, partidas(m["games"]), 10, "dim", width=76, anchor="w").pack(side="left")
            ui.lbl(row, f"{wr * 100:.0f} %", 13, "good" if wr >= .5 else "bad", True, True, width=44).pack(side="left")
            ui.dots(row, m["last"]).pack(side="right")


class AchievementsCard(Section):
    """Rango y logros: lo que el cliente sabe de ti (rango máximo, retos y su percentil, maestría, honor) y tus rachas guardadas."""
    CATS = {"COLLECTION": "Colección", "TEAMWORK": "Trabajo en equipo", "EXPERTISE": "Pericia", "VETERANCY": "Veteranía",
            "IMAGINATION": "Imaginación"}

    def streaks(self):
        try:
            games = [e for e in history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
                     if not e.get("rm")]
        except Exception:
            return None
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
        ex = ((ctx["info"] or {}).get("profile") or {}).get("extra")
        st = self.streaks()
        return (json.dumps(ex, sort_keys=True, default=str), json.dumps(st, sort_keys=True), ctx["width"] // 300)

    def tile(self, grid, i, cols, label, value, sub="", color="fg", span=1):
        ui = self.ui
        cell = ctk.CTkFrame(grid, fg_color=PAL["card2"], corner_radius=12)
        cell.grid(row=i // cols, column=i % cols, columnspan=span, sticky="nsew", padx=4, pady=4)
        inner = ui.frame(cell)
        inner.pack(fill="x", padx=12, pady=12)
        wl = getattr(self, "tile_wl", 200)
        ui.lbl(inner, label.upper(), 10, "dim", True, anchor="w", wraplength=wl, justify="left").pack(anchor="w")
        ui.lbl(inner, value, 15, color, True, True, anchor="w", wraplength=wl, justify="left").pack(anchor="w", pady=(4, 0))
        if sub:
            ui.lbl(inner, sub, 10, "dim", anchor="w", wraplength=wl, justify="left").pack(anchor="w")

    def build(self, ctx):
        ui = self.ui
        pr = (ctx["info"] or {}).get("profile") or {}
        ex = pr.get("extra") or {}
        st = self.streaks()
        es = lambda x: f"{x:.1f}".replace(".", ",")
        miles = lambda n: f"{int(n):,}".replace(",", ".")
        tiles = []
        if ex.get("peak"):
            p = ex["peak"]
            tiles.append(("Mejor rango de la temporada", f"{p['tier']} {p['div']}".strip(), "tu punto más alto este año",
                          TIER_COLORS.get(p["key"], "fg")))
        if ex.get("prev"):
            p = ex["prev"]
            tiles.append(("Temporada anterior", f"{p['tier']} {p['div']}".strip(), "rango con el que acabaste",
                          TIER_COLORS.get(p["key"], "fg")))
        ch = ex.get("challenges")
        if ch:
            lv = TIERS_ES.get(ch["level"], ch["level"].title())
            sub = (f"Entre el {es(ch['pct'])} % mejor · " if ch.get("pct") is not None else "") + f"{miles(ch['points'])} puntos"
            tiles.append(("Retos", lv, sub, TIER_COLORS.get(ch["level"], "fg")))
            cats = [c for c in ch.get("cats", []) if c.get("pct") is not None]
            if cats:
                b = min(cats, key=lambda c: c["pct"])
                tiles.append(("Tu mejor categoría de retos", self.CATS.get(b["cat"], b["cat"].title()),
                              f"{TIERS_ES.get(b['level'], b['level'].title())} · entre el {es(b['pct'])} % mejor",
                              TIER_COLORS.get(b["level"], "fg")))
        if ex.get("mastery_score"):
            tiles.append(("Maestría total", miles(ex["mastery_score"]), "suma de los niveles de todos tus campeones", "fg"))
        if ex.get("honor") is not None:
            tiles.append(("Nivel de honor", str(ex["honor"]), "cómo te valoran tus compañeros", "fg"))
        if st:
            txt = (f"{st['cur']} victoria{'s' if st['cur'] != 1 else ''}" if st["cur_win"] else
                   f"{st['cur']} derrota{'s' if st['cur'] != 1 else ''}")
            tiles.append(("Racha actual", txt, f"Mejor racha de victorias guardada: {st['best']}", "good" if st["cur_win"] else "bad"))
        if not tiles:
            return
        c = ui.card(self.box, "Rango y logros")
        cols = 2 if ctx["width"] < 740 else 3 if ctx["width"] < 1040 else 4
        self.tile_wl = max(100, min(220, (ctx["width"] - 110) // cols - 34))  # el texto se ajusta al ancho de cada ficha
        grid = ui.frame(c)
        grid.pack(fill="x")
        for k in range(cols):
            grid.columnconfigure(k, weight=1, uniform="lg")
        for i, (label, value, sub, color) in enumerate(tiles):
            self.tile(grid, i, cols, label, value, sub, color, span=(cols - i % cols) if i == len(tiles) - 1 else 1)   # la última, si queda sola, ocupa todo el ancho
        ui.lbl(c, "Datos de tu cliente de LoL. La posición exacta en el ranking de tu servidor no la da el cliente; el porcentaje de los "
                  "retos sí es de tu servidor.", 10, "dim", anchor="w", wraplength=min(ctx["width"] - 90, 760), justify="left").pack(
            anchor="w", pady=(8, 0))


class FormCard(Section):
    """Inicio: «Tu forma reciente». Qué ha cambiado en tus últimas partidas de la Grieta frente a las anteriores (visión, muertes, súbditos, daño),
    con una frase arriba que dice lo más importante. Todo sale de tu historial guardado (ver `form.py`); sin muestra suficiente no aparece."""

    ROLES = ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")
    role = None   # la línea elegida en el selector (None: todas)
    ctx = None

    def roles(self):
        """Las líneas con partidas suficientes para sacar una tendencia propia."""
        try:
            games = history_cached()
            return [r for r in self.ROLES if form.trends(games, role=r)]
        except Exception:
            return []

    def trends(self):
        try:
            if self.role and self.role not in self.roles():
                self.role = None
            return form.trends(history_cached(), role=self.role)
        except Exception:
            nucleo.log_exc("Tu forma reciente")
            return None

    def key(self, ctx):
        self.ctx = ctx
        t = self.trends()
        if not t:
            return None
        return (self.role, tuple(self.roles()), tuple((r["key"], round(r["now"], 2), r["tone"]) for r in t["rows"]), t["wins"])

    SHORT = {"TOP": "Sup.", "JUNGLE": "Jng.", "MIDDLE": "Cen.", "BOTTOM": "Tir.", "UTILITY": "Apo.", "SUPPORT": "Apo."}   # en ventana estrecha los seis botones no caben con el nombre entero

    def label(self, r, narrow):
        return self.SHORT.get(r, ROLES_ES[r]) if narrow else ROLES_ES[r]

    def pick_role(self, name):
        narrow = bool(self.ctx and self.ctx.get("width", 999) < 620)
        self.role = next((r for r in self.ROLES if self.label(r, narrow) == name), None)
        if self.ctx is not None:
            self.refresh(self.ctx, True)

    def build(self, ctx):
        ui = self.ui
        t = self.trends()
        if not t:
            return
        c = ui.card(self.box, f"Tu forma reciente · últimas {t['n']} partidas" + (f" de {ROLES_ES[self.role].lower()}" if self.role else " de la Grieta"))
        roles = self.roles()
        if len(roles) >= 2:   # con partidas de más de una línea, se puede ver la tendencia de cada una por separado
            narrow = ctx["width"] < 620
            names = ["Todas"] + [self.label(r, narrow) for r in roles]
            cur = self.label(self.role, narrow) if self.role else "Todas"
            seg = ui.seg(c, names, cur, self.pick_role, height=26)
            seg.pack(anchor="w", pady=(0, 8))
            seg.set(cur)
        tone = "bad" if any(r["tone"] == "bad" for r in t["rows"]) else "good" if any(r["tone"] == "good" for r in t["rows"]) else "dim"
        def frase(texto, tam, color, negrita, pady):   # partida al ancho real de la tarjeta: con un ancho fijo se salía en ventana estrecha
            ui.autowrap(ui.lbl(c, texto, tam, color, negrita, anchor="w", justify="left"), c).pack(anchor="w", pady=pady)

        frase(form.headline(t), 12, tone, True, (0, 8))
        grid = ui.frame(c)
        grid.pack(anchor="w")
        for i, r in enumerate(t["rows"]):
            ui.lbl(grid, r["label"], 11, "fg", anchor="w").grid(row=i, column=0, sticky="w", padx=(0, 16), pady=2)
            ui.lbl(grid, r["now_txt"], 12, r["tone"] if r["tone"] != "dim" else "fg", True, anchor="e").grid(row=i, column=1, sticky="e", padx=(0, 12), pady=2)
            arrow = "" if r["tone"] == "dim" else ("▲" if r["change"] > 0 else "▼")
            ui.lbl(grid, f"{arrow} {abs(r['change']) * 100:.0f} %".strip() if arrow else "≈", 11, r["tone"], True, anchor="w").grid(row=i, column=2, sticky="w", padx=(0, 12), pady=2)
            ui.lbl(grid, f"antes {r['prev_txt']}", 11, "dim", anchor="w").grid(row=i, column=3, sticky="w", pady=2)
        goal = form.next_goal(t)
        if goal:
            frase(goal, 11, ui.acc, True, (8, 0))
        favor = form.strengths(t)
        if favor and any(r["tone"] == "bad" for r in t["rows"]):   # si nada ha empeorado, la frase de arriba ya habla de lo bueno
            frase(favor, 11, "good", True, (4, 0))
        try:
            strong = form.champion_strength(history_cached())
        except Exception:
            strong = None
        if strong and strong[0] in ui.champs:
            cid, (n1, w1), (n2, w2) = strong
            frase(f"Tu campeón de confianza: {nucleo.name(cid, ui.champs)}, {w1} de {n1} ganadas frente a {w2} de {n2} con el resto.", 11, "good", True, (4, 0))
        w, n = t["wins"]
        pw, pn = t["prev_wins"]
        frase(f"Victorias: {w} de {n} (antes {pw} de {pn}). Se compara tu media de las últimas {n} partidas con la de las {pn} anteriores, solo de la Grieta y de más de 15 minutos.",
              9, "dim", False, (8, 0))


class PoolCard(Section):
    def key(self, ctx):
        return json.dumps((ctx["info"] or {}).get("pool"), default=str)

    def build(self, ctx):
        ui = self.ui
        pool = (ctx["info"] or {}).get("pool") or []
        if not pool:
            return
        c = ui.card(self.box, "Tu repertorio de la temporada")
        grid = ui.frame(c)
        grid.pack(fill="x")
        for k in range(3):
            grid.columnconfigure(k, weight=1, uniform="pool")
        for n, (cid, g, w) in enumerate(pool):
            cell = ctk.CTkFrame(grid, fg_color=PAL["card2"], corner_radius=12)
            cell.grid(row=n // 3, column=n % 3, sticky="ew", padx=4, pady=4)
            inner = ui.frame(cell)
            inner.pack(padx=8, pady=12)
            ui.champ(inner, cid, 48, True).pack()
            wr = w / g
            ui.lbl(inner, f"{wr:.0%}", 20, "good" if wr >= .5 else "bad", True, True).pack(pady=(4, 0))
            ui.lbl(inner, f"{w} de {partidas(g)}", 10, "dim").pack(pady=(0, 4))
            ui.bar(inner, [(wr, "good" if wr >= .5 else "bad")], 5, True).pack(fill="x", padx=8)


# ------------------------------------------------------------------ selección de campeón
class ProfileStrip(Section):
    """Resumen en una línea mientras se elige: lo importante ocupa el sitio de lo recomendado."""

    def key(self, ctx):
        r = ctx["r"]
        return (json.dumps(r["profile"], sort_keys=True, default=str), tuple(r["form"]), ctx["width"] // 100)

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        pr = r["profile"] or {}
        c = ui.card(self.box, pad=4)
        row = ui.frame(c)
        row.pack(fill="x")
        right = ui.frame(row)  # se coloca primero: si falta sitio, se recorta lo de la izquierda y los resultados siempre se ven
        right.pack(side="right")
        img = ui.profile_icon(pr["icon"], 30) if pr.get("icon") else None
        if img:
            ctk.CTkLabel(row, image=img, text="").pack(side="left", padx=(0, 12))
        solo = pr.get("solo")
        ui.lbl(row, r["rank"] or "Sin clasificar", 15, TIER_COLORS.get(solo["key"], "fg") if solo else "dim", True, True).pack(side="left")
        if r["record"] and ctx["width"] >= 600:
            ui.lbl(row, f"   {r['record']}", 11, "dim").pack(side="left")
        if r["form"][-3:] == [False] * 3 and ctx["width"] >= 820:  # el aviso solo cabe en ventanas anchas
            ui.lbl(right, "Cuidado con el tilt  ", 10, "warn", True).pack(side="left")
        for w in r["form"]:
            ctk.CTkLabel(right, text="V" if w else "D", width=22, height=20, corner_radius=6, font=ui.font(10, True, True),
                         fg_color=PAL["good" if w else "bad"], text_color=ON_FILL).pack(side="left", padx=2)
