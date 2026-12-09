"""Pestaña «Historial»: el resumen de arriba (estadísticas, tu año, mapa de muertes y las sesiones de juego).
"""
import time
import tkinter as tk
from collections import Counter
import customtkinter as ctk
import asesor
import history
import muertes
import nucleo
import patrones
import sesion
import wrapped
from ui_kit import PAL, mix
from ui_controles import small_btn, mini_bar


def mode_of(e):
    """Tipo de partida: se mira primero el modo y el tipo que da el cliente (Arena, personalizadas) y después la cola."""
    if e.get("gt") == "CUSTOM_GAME":
        return "Personalizada"
    if e.get("gm") == "CHERRY":
        return "Arena"
    return asesor.queue_group(e["q"])


def es(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


class ResumenDelHistorial:
    def render_summary(self, games):
        ui = self.ui
        self.ui.clear(self.summary_host)
        if not games:
            ui.lbl(self.summary_host, "Sin partidas con estos filtros." if self.all else
                   "Cuando juegues, aquí verás tus estadísticas: victorias, KDA, rachas y tus campeones más jugados.", 11, "dim",
                   anchor="w", justify="left", wraplength=min(self.width - 90, 700)).pack(anchor="w")
            return
        s = history.summary(games)
        cols = 2 if self.level == 0 else 5
        grid = ui.frame(self.summary_host)
        grid.pack(fill="x")
        for k in range(cols):
            grid.columnconfigure(k, weight=1, uniform="hs")
        ordered = sorted((e for e in games if not e.get("rm")), key=lambda e: -e["t"])
        cur_win, n = (ordered[0]["w"], 0) if ordered else (True, 0)
        for e in ordered:
            if e["w"] != cur_win:
                break
            n += 1
        tiles = [("Partidas", str(s["n"]), f"{s['wins']} {'victoria' if s['wins'] == 1 else 'victorias'} · {s['n'] - s['wins']} {'derrota' if s['n'] - s['wins'] == 1 else 'derrotas'}", "fg"),
                 ("Victorias", f"{round(s['wr'] * 100)} %", "de las partidas mostradas", "good" if s["wr"] >= .5 else "bad")]
        if s["kda"] is not None:
            a = s["avg"]
            tiles.append(("KDA medio", es(s["kda"], 2), f"{es(a[0])} / {es(a[1])} / {es(a[2])} por partida", "good" if s["kda"] >= 3 else "fg"))
        durs = [e["d"] for e in games if e.get("d")]
        if durs:
            m = sum(durs) / len(durs)
            tiles.append(("Duración media", f"{int(m // 60)}:{int(m % 60):02d}", "minutos por partida", "fg"))
        if n:
            tiles.append(("Racha", f"{n} {'victoria' if cur_win else 'derrota'}{'s' if n != 1 else ''}", "las más recientes seguidas",
                          "good" if cur_win else "bad"))
        for i, t in enumerate(tiles):
            self.tile(grid, i, cols, *t, span=(cols - i % cols) if i == len(tiles) - 1 else 1)   # la última ficha, si queda sola en su fila, ocupa todo el ancho
        strip = ui.frame(self.summary_host)
        strip.pack(fill="x", pady=(8, 0))
        ui.lbl(strip, "ÚLTIMAS 20", 10, "dim", True).pack(side="left", padx=(4, 12))
        ui.dots(strip, [e["w"] for e in ordered[:20][::-1]]).pack(side="left")
        self.session_lines(self.all)
        self.wrapped_block()
        self.deaths_block()
        # campeones más jugados y reparto por modo
        two = ui.frame(self.summary_host)
        if self.level >= 1:
            two.pack(fill="x", pady=(12, 0))
        else:   # ventana estrecha: campeones y modos plegados, para que las partidas empiecen en la primera pantalla
            folds = ui.conf.setdefault("folds", {})
            more = ui.lbl(self.summary_host, "", 10, "info", True, anchor="w")
            more.pack(anchor="w", padx=4, pady=(12, 0))

            def paint():
                if folds.get("hist_more"):
                    more.configure(text="▾ Ocultar campeones y modos")
                    two.pack(fill="x", pady=(12, 0))
                else:
                    more.configure(text="▸ Campeones más jugados y modos")
                    two.pack_forget()

            def flip(_e=None):
                folds["hist_more"] = not folds.get("hist_more")
                nucleo.save_conf(ui.conf)
                paint()
            more.configure(cursor="hand2")
            more.bind("<Button-1>", flip)
            paint()
        two.columnconfigure(0, weight=1, uniform="two")
        if self.level >= 1:
            two.columnconfigure(1, weight=1, uniform="two")
        left = ui.frame(two)
        left.grid(row=0, column=0, sticky="nsew", padx=(4, 12))
        ui.lbl(left, "CAMPEONES MÁS JUGADOS", 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 4))
        cnt, win = Counter(e["c"] for e in games), Counter(e["c"] for e in games if e["w"])
        for cid, g in cnt.most_common(5):
            row = ui.frame(left)
            row.pack(fill="x", pady=2)
            ui.champ(row, cid, 26, False).pack(side="left")
            ui.lbl(row, ui.champs.get(cid, {}).get("name", "—"), 11, "fg", True, width=110, anchor="w").pack(side="left", padx=8)
            ui.lbl(row, f"{g} partida{'s' if g != 1 else ''}", 10, "dim", width=70, anchor="w").pack(side="left")
            wr = win[cid] / g
            ui.lbl(row, f"{round(wr * 100)} %", 11, "good" if wr >= .5 else "bad", True, width=44, anchor="w").pack(side="left")
        right = ui.frame(two)
        if self.level >= 1:
            right.grid(row=0, column=1, sticky="nsew", padx=(12, 4))
        else:
            right.grid(row=1, column=0, sticky="nsew", padx=4, pady=(12, 0))
        ui.lbl(right, "POR MODO", 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 4))
        modes = Counter(mode_of(e) for e in games)
        mw = Counter(mode_of(e) for e in games if e["w"])
        for name, g in modes.most_common(6):
            row = ui.frame(right)
            row.pack(fill="x", pady=2)
            wr = mw[name] / g
            ui.lbl(row, name, 11, "fg", True, width=150, anchor="w").pack(side="left")   # «Clasificatorias de 5» no cabía en 96
            mini_bar(ui, row, g / modes.most_common(1)[0][1], "good" if wr >= .5 else "bad", 90 if self.level else 60).pack(side="left", padx=(0, 8))
            ui.lbl(row, f"{g}", 10, "dim", width=34, anchor="w").pack(side="left")
            ui.lbl(row, f"{round(wr * 100)} %", 11, "good" if wr >= .5 else "bad", True, width=44, anchor="w").pack(side="left")

    def wrapped_block(self):
        """«Tu año en LoL»: un resumen sobrio de la temporada, plegado, y un botón que lo guarda como imagen para compartirlo."""
        ui = self.ui
        folds = ui.conf.setdefault("folds", {})
        mode = {"w": "year"}
        head = ui.lbl(self.summary_host, "", 10, "info", True, anchor="w")
        head.pack(anchor="w", padx=4, pady=(8, 0))
        ui.reg("hist.anio", head)
        body = ui.frame(self.summary_host)

        def stats():
            return wrapped.compute(self.all, int(time.time() * 1000), mode["w"])

        def champ_name(cid):
            return ui.champs.get(cid, {}).get("name", "?")

        def fill():
            ui.clear(body)
            top = ui.frame(body)
            top.pack(fill="x", pady=(8, 4))
            ui.seg(top, ["Este año", "Todo el historial"], "Este año" if mode["w"] == "year" else "Todo el historial", pick, height=24).pack(side="left")
            s = stats()
            if not s:
                ui.lbl(body, "Aún no hay suficientes partidas guardadas (hacen falta 10) para un resumen.", 10, "dim", anchor="w").pack(anchor="w", pady=(8, 0))
                return
            ui.lbl(body, f"Periodo: {wrapped.period(s)}", 10, "dim", anchor="w").pack(anchor="w", pady=(2, 8))
            cols = 1 if self.width < 640 else 2
            tw = max(200, (self.width - 110) // cols - 24)

            def section(title, rows):
                ui.lbl(body, title, 10, "dim", True, anchor="w").pack(anchor="w", pady=(8, 2))
                grid = ui.frame(body)
                grid.pack(fill="x")
                for k in range(cols):
                    grid.columnconfigure(k, weight=1, uniform="wr")
                for n, r in enumerate(rows):
                    cell = ctk.CTkFrame(grid, fg_color=PAL["card2"], corner_radius=12)
                    cell.grid(row=n // cols, column=n % cols, sticky="nsew", padx=4, pady=4)
                    inner = ui.frame(cell)
                    inner.pack(fill="x", padx=12, pady=8)
                    ui.lbl(inner, r["title"].upper(), 10, "dim", True, anchor="w").pack(anchor="w")
                    ui.lbl(inner, r["value"], 15, r["tone"] if r["tone"] != "dim" else "fg", True, True, anchor="w", wraplength=tw, justify="left").pack(anchor="w")
                    ui.lbl(inner, r["detail"], 10, "dim", anchor="w", wraplength=tw, justify="left").pack(anchor="w")
            section("LO ÚTIL PARA MEJORAR", wrapped.useful(s, champ_name))
            section("CURIOSIDADES", wrapped.curious(s, champ_name))
            msg = ui.lbl(body, "", 10, "good", anchor="w")

            def save():
                from tkinter import filedialog
                year = s["year"] if s["mode"] == "year" else "historial"
                path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("Imagen PNG", "*.png")], initialfile=f"LOL-E-{year}.png",
                                                    title="Guardar el resumen como imagen")
                if not path:
                    return
                try:
                    icon = lambda cid: nucleo.ruta("icons", f"{ui.champs[cid]['icon']}.png") if cid in ui.champs and ui.champs[cid].get("icon") else None
                    wrapped.render(s, champ_name, icon, path)
                    msg.configure(text=f"Guardada en {path}")
                except Exception as e:
                    nucleo.log_exc("Guardar el resumen del año")
                    msg.configure(text=f"No se ha podido guardar ({type(e).__name__}).", text_color=ui.hexm(PAL["bad"]))
            small_btn(ui, body, "Guardar como imagen", save, 170).pack(anchor="w", pady=(8, 0))
            msg.pack(anchor="w", pady=(4, 0))

        def pick(v):
            mode["w"] = "year" if v == "Este año" else "all"
            fill()

        def paint():
            opened = bool(folds.get("hist_wrapped"))
            head.configure(text=("▾ " if opened else "▸ ") + "Tu año en LoL (resumen para compartir)")
            if opened:
                fill()
                body.pack(fill="x", padx=4, after=head)   # justo debajo de su título, no al final de todo el resumen
            else:
                body.pack_forget()

        def flip(_e=None):
            folds["hist_wrapped"] = not folds.get("hist_wrapped")
            nucleo.save_conf(ui.conf)
            paint()
        head.configure(cursor="hand2")
        head.bind("<Button-1>", flip)
        paint()

    def deaths_block(self):
        """«Dónde mueres»: tus muertes de la Grieta sobre el mapa (con las partidas ya analizadas), plegado, con filtro por momento de la partida."""
        ui = self.ui
        folds = ui.conf.setdefault("folds", {})
        try:
            deaths = muertes.collect(patrones.load(nucleo.CACHE))
        except Exception:
            nucleo.log_exc("Dónde mueres")
            return
        if not deaths:
            return   # sin partidas analizadas de la Grieta no hay nada que enseñar (ni una cabecera vacía)
        head = ui.lbl(self.summary_host, "", 10, "info", True, anchor="w")
        head.pack(anchor="w", padx=4, pady=(8, 0))
        ui.reg("hist.muertes", head)
        body = ui.frame(self.summary_host)
        sel = {"p": "todas"}
        labels = [("Todas", "todas")] + [(lab, key) for key, lab, _lo, _hi in muertes.PHASES]
        colors = {"temprana": "bad", "media": "warn", "tardía": "info"}

        def fill():
            ui.clear(body)
            if len(deaths) < muertes.MIN_DEATHS or len({d.get("game") for d in deaths}) < muertes.MIN_GAMES:
                ui.lbl(body, f"Llevas {len(deaths)} {'muerte localizada' if len(deaths) == 1 else 'muertes localizadas'}; hacen falta {muertes.MIN_DEATHS} (de al menos {muertes.MIN_GAMES} partidas) para decir algo con sentido.", 10, "dim", anchor="w",
                       wraplength=max(240, self.width - 60), justify="left").pack(anchor="w", pady=(8, 0))
                return
            ui.seg(body, [l for l, _k in labels], next(l for l, k in labels if k == sel["p"]), pick, height=24).pack(anchor="w", pady=(8, 8))
            size = max(200, min(360, self.width - 90))
            sx = ui.scale_px()
            S = lambda v: int(v * sx)
            cv = tk.Canvas(body, width=S(size), height=S(size), bg=ui.hexm(PAL["card2"]), highlightthickness=0, bd=0)
            cv.pack(anchor="w", pady=(0, 4))
            pad = 10
            span = size - 2 * pad
            cx = lambda x: pad + x / muertes.MAP * span
            cy = lambda y: pad + (1 - y / muertes.MAP) * span
            edge, fg = ui.hexm(PAL["border"]), ui.hexm("dim")
            cv.create_line(S(cx(0)), S(cy(muertes.MAP)), S(cx(muertes.MAP)), S(cy(0)), fill=mix(ui.hexm(PAL["card2"]), ui.hexm("info"), 0.18), width=S(12))   # el río
            cv.create_line(S(cx(0)), S(cy(0)), S(cx(muertes.MAP)), S(cy(muertes.MAP)), fill=edge, dash=(4, 4))      # línea central
            cv.create_line(S(cx(0)), S(cy(0)), S(cx(0)), S(cy(muertes.MAP)), S(cx(muertes.MAP)), S(cy(muertes.MAP)), fill=edge, dash=(4, 4))   # superior
            cv.create_line(S(cx(0)), S(cy(0)), S(cx(muertes.MAP)), S(cy(0)), S(cx(muertes.MAP)), S(cy(muertes.MAP)), fill=edge, dash=(4, 4))   # inferior
            for base in ((900, 900), (muertes.MAP - 900, muertes.MAP - 900)):   # las dos bases, con el color neutro para que no se confundan con las fases
                bx, by = cx(base[0]), cy(base[1])
                cv.create_oval(S(bx - 9), S(by - 9), S(bx + 9), S(by + 9), outline=fg, width=S(2))
            shown = [d for d in deaths if sel["p"] == "todas" or d["phase"] == sel["p"]]
            for d in shown:
                x, y = cx(d["x"]), cy(d["y"])
                col, line = ui.hexm(colors[d["phase"]]), ui.hexm(PAL["card2"])
                if d["phase"] == "temprana":      # la forma también cambia con la fase, para no depender solo del color: ● antes del 15, ■ 15 a 25, ◆ después del 25
                    it = cv.create_oval(S(x - 5), S(y - 5), S(x + 5), S(y + 5), fill=col, outline=line)
                elif d["phase"] == "media":
                    it = cv.create_rectangle(S(x - 5), S(y - 5), S(x + 5), S(y + 5), fill=col, outline=line)
                else:
                    it = cv.create_polygon(S(x), S(y - 6), S(x + 6), S(y), S(x), S(y + 6), S(x - 6), S(y), fill=col, outline=line)
                ui.canvas_tip(cv, it, f"Minuto {d['t']:.0f} · {muertes.ZONE_ES.get(d['zone'], d['zone'])}" + ("" if d["exact"] else " (aprox.)"))
            ui.lbl(body, "Tu base abajo a la izquierda y la rival arriba a la derecha, también si jugaste en el equipo rojo. ● rojo: antes del 15 · ■ ámbar: 15 a 25 · ◆ azul: después del 25.",
                   10, "dim", anchor="w", wraplength=max(240, self.width - 60), justify="left").pack(anchor="w")
            s = muertes.summary(deaths, sel["p"])
            for text, col in (muertes.lines(deaths) if sel["p"] == "todas" else
                              ([(f"{s['total']} muertes en esta franja: " + ", ".join(f"{muertes.share(n, s['total'])} en {muertes.ZONE_ES.get(z, z)}" for z, n in sorted(s["zones"].items(), key=lambda kv: -kv[1])) + "."
                                + ("" if s["exact"] == s["total"] else f" {s['exact']} de {s['total']} con el punto exacto."), "dim")] if s
                               else [(f"Hacen falta {muertes.MIN_PHASE} muertes en esta franja para decir algo; hay {len(shown)}.", "dim")])):
                ui.lbl(body, text, 10, col, anchor="w", wraplength=max(240, self.width - 60), justify="left").pack(anchor="w", pady=(8, 0))

        def pick(v):
            sel["p"] = next(k for l, k in labels if l == v)
            fill()

        def paint():
            opened = bool(folds.get("hist_muertes"))
            head.configure(text=("▾ " if opened else "▸ ") + "Dónde mueres (mapa de tus muertes)")
            if opened:
                fill()
                body.pack(fill="x", padx=4, after=head)
            else:
                body.pack_forget()

        def flip(_e=None):
            folds["hist_muertes"] = not folds.get("hist_muertes")
            nucleo.save_conf(ui.conf)
            paint()
        head.configure(cursor="hand2")
        head.bind("<Button-1>", flip)
        paint()

    def session_lines(self, games):
        """Tu sesión y tu forma: derrotas seguidas con tu propio dato, y la franja horaria en la que mejor rindes. Solo si hay muestra suficiente."""
        ui = self.ui
        sess = sesion.current(games, int(time.time() * 1000))
        after = sesion.after_losses(games)
        lines = []
        if sess and sess["n"] >= 2:
            note = sesion.tilt_note(sess, after)
            lines.append((note or f"Sesión de hoy: {sess['w']}V {sess['l']}D en {sess['n']} partidas seguidas.", "bad" if note else "dim"))
        best = sesion.best_slot(sesion.by_hour(games))
        if best:
            lines.append((f"Tu mejor franja horaria es la {best[0]}: {round(best[1] * 100)} % de victorias en {best[2]} partidas.", "dim"))
        try:   # el patrón que se repite en tus derrotas (solo con suficientes partidas analizadas)
            pat = patrones.sentence(patrones.current(nucleo.CACHE))
        except Exception:
            pat = None
        if pat:
            lines.append((pat, "warn"))
        try:   # en positivo: lo que se te da bien de forma sostenida
            for good in patrones.strengths(patrones.load(nucleo.CACHE)):
                lines.append((good, "good"))
        except Exception:
            nucleo.log_exc("Tus puntos fuertes")
        try:   # dónde mueres, si una zona (río o jungla) concentra buena parte
            dsent = patrones.death_sentence(patrones.death_map(patrones.load(nucleo.CACHE)))
        except Exception:
            dsent = None
        if dsent:
            lines.append((dsent, "dim"))
        try:   # ¿te va mejor cuando sigues la recomendación? (el resultado sale del historial; solo con muestra suficiente)
            import reclog
            rec = reclog.resolve_and_save(nucleo.CACHE, games)
            sent = reclog.sentence(rec)
            if sent:
                lines.append((sent, "dim"))
        except Exception:
            nucleo.log_exc("Registro de selecciones")
        for text, col in lines:
            lab = ui.lbl(self.summary_host, text, 10, col, anchor="w", justify="left", wraplength=max(240, self.width - 60))
            lab.pack(anchor="w", padx=4, pady=(8, 0))
            if text.startswith("Patrón"):
                ui.reg("hist.patron", lab)
