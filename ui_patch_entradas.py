"""Pantalla «Parche»: cómo se dibujan las entradas de las notas (tarjetas por campeón, objeto o aumento, con sus cambios «antes ⇒ después»).
"""
import re
import tkinter as tk
import unicodedata
import customtkinter as ctk
import nucleo
from ui_kit import ON_FILL
from ui_patch_estadisticas import VERDICT


KIND_LABEL = {"champion": "Campeón", "item": "Objeto", "augment": "Aumento", "rune": "Runa", "other": ""}


LIMIT = 14


def norm(s):
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn"))


def ARROW_OK(ln):
    """¿Se puede enseñar el cambio como «antes → después»? Solo si hay una flecha única (si no, el texto completo es más fiel)."""
    return ln["text"].count("⇒") == 1


class EntradasDelParche:
    def render_entries(self):
        """Repinta la lista según los filtros. Las fichas se dibujan de diez en diez para no congelar la ventana."""
        ui = self.ui
        self._tok += 1
        tok = self._tok
        host = self.entries_host
        ui.clear(host)
        secs = [s for s in self.cur_secs if self.sec in ("all", s["kind"]) or (self.sec == "aram" and s["kind"] == "arena" and False)]
        anything = False
        jobs = []
        for s in secs:
            gs = []
            for g in s["groups"]:
                es = [e for e in g["entries"] if self.match(e)]
                bl = g["bullets"] if (self.verdict == "all" and not self.only_mine and (not self.query or any(norm(self.query) in norm(b["text"]) for b in g["bullets"]))) else []
                if self.query:
                    bl = [b for b in bl if norm(self.query) in norm(b["text"])]
                if es or bl:
                    gs.append((g, es, bl))
            intro_ok = s["intro"] and not gs and self.verdict == "all" and not self.only_mine and (not self.query or any(norm(self.query) in norm(p) for p in s["intro"]))
            if gs or intro_ok:
                anything = True
                jobs.append((s, gs, intro_ok))
        if not anything:
            c = ui.frame(host)
            c.pack(fill="x", padx=0, pady=12)
            self.label(c, "Nada coincide con esos filtros." if (self.query or self.verdict != "all" or self.only_mine) else "No hay cambios en esta categoría.", 11, "dim").pack(anchor="w")
            return
        steps = []
        for s, gs, intro_ok in jobs:
            steps.append(("title", s))
            if intro_ok:
                steps.append(("prose", s))
            for g, es, bl in gs:
                steps.append(("group", (s, g, es, bl)))
        self.run_steps(host, steps, tok)

    def run_steps(self, host, steps, tok, i=0):
        if tok != self._tok or not host.winfo_exists() or i >= len(steps):
            return
        kind, x = steps[i]
        try:
            if kind == "title":
                self.section_title(host, x)
            elif kind == "prose":
                self.prose(host, x)
            else:
                self.group(host, *x, tok)
        except Exception:
            nucleo.log_exc("Notas del parche: dibujar sección")
        self.ui.root.after(1, lambda: self.run_steps(host, steps, tok, i + 1))

    def section_title(self, host, s):
        ui = self.ui
        row = ui.frame(host)
        row.pack(fill="x", padx=12, pady=(16, 4))
        ctk.CTkFrame(row, width=3, height=16, corner_radius=2, fg_color=ui.acc).pack(side="left", padx=(0, 8))
        self.label(row, s["title"].upper(), 11, "fg", True).pack(side="left")
        kind_note = {"aram": "ARAM: Caos y ARAM", "classic": "Modo Classic", "arena": "Arena"}.get(s["kind"])

    def prose(self, host, s):
        c = self.ui.frame(host)
        c.pack(fill="x", padx=12, pady=(0, 8))
        for p in s["intro"]:
            self.label(c, p, 11, "fg", wrap=max(260, self.width - 120)).pack(anchor="w", pady=(0, 8))

    def group(self, host, s, g, entries, bullets, tok):
        ui = self.ui
        wrap = ui.frame(host)
        wrap.pack(fill="x", padx=0)
        if g["title"] and (len(s["groups"]) > 1 or s["kind"] in ("aram", "classic", "arena")):
            self.label(wrap, f"{g['title']}  ·  {len(entries) or len(bullets)}", 10, "dim", True).pack(anchor="w", padx=8, pady=(12, 4))
        if entries:
            key = (s["id"], g["title"])
            lim = self.limits.get(key, LIMIT)
            pl = self.played()
            if pl and g.get("kind") == "champion":   # tus campeones primero (el orden entre ellos y entre el resto no cambia)
                entries = sorted(entries, key=lambda e: self.champ_id(e) not in pl)
            shown = entries[:lim]
            cols = 2 if self.width >= 940 else 1
            cframe = ui.frame(wrap)
            cframe.pack(fill="x")
            colw = (self.width - 150) / cols
            heights = [0] * cols
            columns = []
            for ci in range(cols):
                f = ui.frame(cframe)
                f.pack(side="left", fill="both", expand=True, anchor="n", padx=(0, 8) if ci < cols - 1 else 0)
                columns.append(f)
            for e in shown:
                ci = heights.index(min(heights))
                self.entry_card(columns[ci], e, colw)
                heights[ci] += 3 + sum(len(b["lines"]) + 1 for b in e["blocks"])
            if len(entries) > lim:
                more = tk.Label(wrap, text=f"Mostrar {min(LIMIT, len(entries) - lim)} más  ({len(entries) - lim} sin ver) ▾", font=ui.tkf(10, True, False),
                                fg=self.hexm(ui.acc), bg=ui.bg(wrap), cursor="hand2")
                more.pack(anchor="w", padx=0, pady=(4, 8))
                more.bind("<Button-1>", lambda e, k=key, n=lim: self.show_more(k, n))
        ui.root.after(40, lambda: self.settle(False))
        ui.root.after(400, self.settle)
        if bullets:
            card = tk.Frame(wrap, bg=self.hexm("card2"), highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
            card.pack(fill="x", padx=8, pady=(2, 8))
            inner = tk.Frame(card, bg=self.hexm("card2"))
            inner.pack(fill="x", padx=16, pady=12)
            for b in bullets:
                row = tk.Frame(inner, bg=self.hexm("card2"))
                row.pack(fill="x", pady=2)
                tk.Label(row, text="•", font=ui.tkf(11, True, False), fg=self.hexm("dim"), bg=self.hexm("card2")).pack(side="left", anchor="n", padx=(0, 8))
                self.line_in(row, b, max(240, self.width - 190), card_bg="card2")
            ui.root.after(40, lambda: self.settle(False))
            ui.root.after(400, self.settle)

    def show_more(self, key, n):
        """Enseña diez fichas más sin que la pantalla salte: se recuerda cuántos píxeles había por encima y se vuelve a ellos al repintar."""
        cv = None
        try:
            cv = self.gui.body._parent_canvas
            total = max(1, (cv.bbox("all") or (0, 0, 0, 1))[3])
            off = cv.yview()[0] * total
        except Exception:
            off = None
        self.limits[key] = n + LIMIT
        self.render_entries()

        def back():
            try:
                tot = max(1, (cv.bbox("all") or (0, 0, 0, 1))[3])
                cv.yview_moveto(min(1.0, off / tot))
            except Exception:
                pass
        if off is not None:
            for ms in (60, 250, 700):
                self.ui.root.after(ms, back)

    # ------------------------------------------------------------ una ficha
    def entry_card(self, parent, e, colw):
        ui = self.ui
        vk, vcol = VERDICT.get(e["verdict"], VERDICT["adjust"])
        bg = self.hexm("card2")
        outer = tk.Frame(parent, bg=self.hexm("bg") if False else ui.bg(parent))
        outer.pack(fill="x", pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        tk.Frame(card, width=4, bg=self.hexm(vcol)).pack(side="left", fill="y")
        inner = tk.Frame(card, bg=bg)
        inner.pack(side="left", fill="x", expand=True, padx=12, pady=12)
        head = tk.Frame(inner, bg=bg)
        head.pack(fill="x")
        self.icon_for(head, e, 40).pack(side="left", padx=(0, 12))
        txt = tk.Frame(head, bg=bg)
        txt.pack(side="left", fill="x", expand=True)
        nm = tk.Frame(txt, bg=bg)
        nm.pack(anchor="w")
        titulo = tk.Label(nm, text=e["name"], font=ui.tkf(13, True, False), fg=self.hexm("fg"), bg=bg, anchor="w")
        titulo.pack(side="left")
        cid = self.champ_id(e) if e["kind"] == "champion" else 0
        if cid:   # el nombre de un campeón abre su ficha (builds por línea y habilidades)
            titulo.configure(text=e["name"] + "  ›", cursor="hand2")
            titulo.bind("<Button-1>", lambda ev, c=cid: ui.abrir_ficha(c))
        if e["kind"] == "champion" and self.champ_id(e) in self.played():
            mk = tk.Label(nm, text="  ★ lo juegas", font=ui.tkf(9, True, False), fg=self.hexm(ui.acc), bg=bg)
            mk.pack(side="left")
            ui.tip(mk, "Es uno de tus campeones (los que has jugado en tu historial).")
        subtxt = KIND_LABEL.get(e["kind"], "")
        if e.get("tag") and e["tag"] != "NOVEDAD":
            subtxt = (subtxt + " · " if subtxt else "") + e["tag"].capitalize()
        if subtxt:
            tk.Label(txt, text=subtxt, font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg, anchor="w").pack(anchor="w")
        if e["verdict"] == "mixed":
            vk = f"{vk}  {e.get('up', 0)}▲ {e.get('down', 0)}▼"
        pill = tk.Label(head, text=f" {vk} ", font=ui.tkf(9, True, False), fg=self.hexm(vcol), bg=self.hexm("well"), padx=4, pady=2)
        pill.pack(side="right", anchor="n")
        if e.get("up") or e.get("down"):
            ui.tip(pill, "Estimación automática a partir de los números de cada cambio" + f": {e.get('up', 0)} a favor, {e.get('down', 0)} en contra. No es la opinión de Riot.")
        wrap = max(200, colw - 50)
        if e["note"]:
            note = " ".join(e["note"])
            short = note if len(note) <= 190 else note[:185].rsplit(" ", 1)[0] + "…"
            nl = tk.Label(inner, text=short, font=ui.tkf(10, False, False), fg=self.hexm("fg"), bg=bg, anchor="w", justify="left", wraplength=int(wrap * ui.scale_px()))
            nl.pack(anchor="w", pady=(8, 0), fill="x")
            self.reg_wrap(nl, inner)
            if len(note) > 190:
                st = {"open": False}
                tg = tk.Label(inner, text="Leer la nota ▾", font=ui.tkf(9, True, False), fg=self.hexm(ui.acc), bg=bg, cursor="hand2")
                tg.pack(anchor="w", pady=(2, 0))

                def flip(nl=nl, tg=tg, st=st, note=note, short=short):
                    st["open"] = not st["open"]
                    nl.configure(text=note if st["open"] else short)
                    tg.configure(text="Plegar ▴" if st["open"] else "Leer la nota ▾")
                tg.bind("<Button-1>", lambda ev, f=flip: f())
        for b in e["blocks"]:
            tk.Frame(inner, height=1, bg=self.hexm("border")).pack(fill="x", pady=(8, 4))
            if b["title"]:
                self.block_title(inner, b["title"], bg)
            for ln in b["lines"]:
                row = tk.Frame(inner, bg=bg)
                row.pack(fill="x", pady=2)
                self.line_in(row, ln, wrap, card_bg="card2")

    def reg_wrap(self, lab, host, frac=1.0):
        """Anota una etiqueta para ajustar sus saltos de línea al ancho real de su contenedor, UNA vez, cuando ya está colocado (`settle`).
        No se engancha a «Configure»: con columnas que se reparten el ancho, eso oscilaba sin fin."""
        self._wraps.append((lab, host, frac))

    def settle(self, last=True):
        pend = self._wraps
        if last:
            self._wraps = []
        try:
            self.ui.root.update_idletasks()   # que el ancho que se lea ya sea el definitivo
        except Exception:
            pass
        for lab, host, frac in pend:
            try:
                if lab.winfo_exists() and host.winfo_exists():
                    w = host.winfo_width()
                    if w > 60:
                        lab.configure(wraplength=max(80, int(w * frac - (30 if frac < 1 else 6))))
            except Exception:
                pass

    def block_title(self, parent, title, bg):
        ui = self.ui
        m = re.match(r"^(Pasiva|P|Q|W|E|R)\s*[-–—]\s*(.+)$", title)
        row = tk.Frame(parent, bg=bg)
        row.pack(fill="x", pady=(0, 4))
        if m:
            key = "P" if m.group(1).lower().startswith("p") else m.group(1)
            tk.Label(row, text=key, font=ui.tkf(10, True, False), fg=self.hexm(ON_FILL), bg=self.hexm(ui.acc), width=2).pack(side="left", padx=(0, 8))
            name = m.group(2)
        else:
            tk.Label(row, text="≡", font=ui.tkf(10, True, False), fg=self.hexm("dim"), bg=self.hexm("well"), width=2).pack(side="left", padx=(0, 8))
            name = title
        tk.Label(row, text=name, font=ui.tkf(11, True, False), fg=self.hexm("fg"), bg=bg, anchor="w").pack(side="left")

    def line_in(self, row, ln, wrap, card_bg="card2"):
        """Una línea de cambio: «Etiqueta   antes → después» con el número nuevo en el color del veredicto; si no es numérica, el texto tal cual."""
        ui = self.ui
        bg = self.hexm(card_bg)
        w = int(wrap * ui.scale_px())
        if ln["before"] and ln["after"] and ARROW_OK(ln):
            col = {1: "good", -1: "bad", 0: "fg"}[ln["trend"]]
            if ln["label"]:
                lb = tk.Label(row, text=ln["label"], font=ui.tkf(10, False, False), fg=self.hexm("dim"), bg=bg, anchor="w", justify="left", wraplength=w)
                lb.pack(anchor="w", fill="x")
                self.reg_wrap(lb, row)
            if len(ln["before"]) + len(ln["after"]) > 38:   # largas: antes (atenuado) y debajo el nuevo valor, sin flecha lateral
                b1 = tk.Label(row, text=ln["before"], font=ui.tkf(10, False, False), fg=self.hexm("dim"), bg=bg, anchor="w", justify="left", wraplength=w)
                b1.pack(anchor="w", fill="x")
                b2 = tk.Label(row, text="→  " + ln["after"], font=ui.tkf(11, True, False), fg=self.hexm(col), bg=bg, anchor="w", justify="left", wraplength=w)
                b2.pack(anchor="w", fill="x")
                self.reg_wrap(b1, row)
                self.reg_wrap(b2, row)
                return
            line = tk.Frame(row, bg=bg)
            line.pack(anchor="w", fill="x")
            b1 = tk.Label(line, text=ln["before"], font=ui.tkf(11, False, False), fg=self.hexm("dim"), bg=bg, anchor="w", justify="left", wraplength=int(w * 0.44))
            b1.pack(side="left", anchor="n")
            tk.Label(line, text="  →  ", font=ui.tkf(11, True, False), fg=self.hexm("dim"), bg=bg).pack(side="left", anchor="n")
            b2 = tk.Label(line, text=ln["after"], font=ui.tkf(11, True, False), fg=self.hexm(col), bg=bg, anchor="w", justify="left", wraplength=int(w * 0.44))
            b2.pack(side="left", anchor="n")

            self.reg_wrap(b1, line, 0.45)
            self.reg_wrap(b2, line, 0.45)
            return
        tx = tk.Label(row, text=ln["text"], font=ui.tkf(11, False, False), fg=self.hexm("fg"), bg=bg, anchor="w", justify="left", wraplength=w)
        tx.pack(anchor="w", fill="x")
        self.reg_wrap(tx, row)
