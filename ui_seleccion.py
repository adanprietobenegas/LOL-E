"""Tarjetas de la selección de campeón: turno, tu dúo, tu pick, barra «Ir a», ideas de ban, sala, rivales, plan, contrarrestos y bans."""
import json, tkinter as tk
import customtkinter as ctk
import form
import players
import asesor
import nucleo
from ui_build import build_panel
from ui_kit import flow, PAL, TIER_COLORS, ROLES_ES, ctl
from ui_section import Section, history_cached
from ui_duo import DuoCard  # noqa: F401  (siguen siendo de este módulo para quien las importe de aquí)
from ui_contrarrestos import CounterPicks, BansRow  # noqa: F401  (siguen siendo de este módulo para quien las importe de aquí)


def elegidos(st):
    """Cuántos campeones cuenta una composición (los de daño mezclado también)."""
    return st.get("ad", 0) + st.get("ap", 0) + st.get("mix", 0)


def mezclado(st):
    """« · mezclado 1», o nada: los que no se decantan por físico ni por mágico."""
    return f" · mezclado {st['mix']}" if st.get("mix") else ""


def comp_line(st):
    """«daño físico 3 · mágico 1 · tanques 1 · control alto» de un equipo (comp_stats), o "" si aún no hay campeones. Solo datos de composición."""
    if not st or not elegidos(st):
        return ""
    line = f"daño físico {st['ad']} · mágico {st['ap']}{mezclado(st)} · tanques {st.get('tanks', 0)}"
    return line + (f" · control {ctl(st.get('cc', 0))}" if elegidos(st) >= 3 else "")   # con uno o dos campeones, «control 3 de 3» confunde


def team_bars(ui, parent, teams, width, pady=(12, 0)):
    """La composición de cada equipo en cinco casillas (una por jugador): daño físico, daño mágico, mitad y mitad el mezclado y, en gris, los que
    faltan por elegir. Con tanques y control al lado. Los mismos datos que comp_line."""
    box = ui.frame(parent)
    box.pack(fill="x", pady=pady)
    row = 0
    px = ui.scale_px()
    cell, gap, h = int(min(34, max(20, (width - 420) / 8)) * px), int(3 * px), int(8 * px)
    for who, st in teams:
        if not comp_line(st):
            continue
        ui.lbl(box, who, 11, "fg" if who == "Rivales" else "dim", True, anchor="w").grid(row=row, column=0, sticky="w", padx=(0, 12), pady=2)
        mid = ui.frame(box)
        mid.grid(row=row, column=1, sticky="w", pady=2)
        cv = tk.Canvas(mid, width=5 * cell + 4 * gap, height=h, bd=0, highlightthickness=0, bg=ui.bg(mid))
        cv.pack(side="left", padx=(0, 12))
        colors = (["warn"] * st["ad"] + ["info"] * st["ap"] + ["mix"] * st.get("mix", 0) + ["border"] * 5)[:5]
        for i, color in enumerate(colors):
            x = i * (cell + gap)
            cv.create_rectangle(x, 0, x + cell, h, fill=ui.hexm(PAL["warn" if color == "mix" else color]), width=0)
            if color == "mix":
                cv.create_rectangle(x + cell // 2, 0, x + cell, h, fill=ui.hexm(PAL["info"]), width=0)
        ui.lbl(mid, f"{st['ad']} físico", 10, "warn", True).pack(side="left")
        ui.lbl(mid, f"  {st['ap']} mágico", 10, "info", True).pack(side="left")
        if st.get("mix"):
            ui.lbl(mid, f"  {st['mix']} mezclado", 10, "dim", True).pack(side="left")
        tanks = st.get("tanks", 0)
        tail = f"{tanks} {'tanque' if tanks == 1 else 'tanques'}" + (f" · control {ctl(st.get('cc', 0))}" if elegidos(st) >= 3 else "")
        if width >= 660:
            ui.lbl(mid, f"   ·   {tail}", 10, "dim").pack(side="left")
        else:
            row += 1
            ui.lbl(box, tail, 10, "dim", anchor="w").grid(row=row, column=1, sticky="w")
        row += 1


class TurnCard(Section):
    """Tu turno: icono de línea, estado, fases de la selección y cuenta atrás en anillo."""
    STEPS = ["Planificación", "Baneos", "Elección", "Final"]

    def __init__(self, ui, parent):
        super().__init__(ui, parent)
        self.timer_lbl = None

    def step(self, session):
        ph = session["timer"]["phase"]
        ban = any(a.get("type") == "ban" and not a.get("completed") for g in session.get("actions", []) for a in g)
        return 0 if ph == "PLANNING" else (1 if ban else 2) if ph == "BAN_PICK" else 3

    def key(self, ctx):
        r, s = ctx["r"], ctx["session"]
        return (r["turn"], s["timer"]["phase"], r["role"], self.step(s), r["mode"]["kind"], comp_line(r.get("enemy_stats")), comp_line(r.get("team_stats")),
                ctx["width"] < 600, ctx["width"] < 660)

    def build(self, ctx):
        ui, r, session = self.ui, ctx["r"], ctx["session"]
        sr = r["mode"]["kind"] == "sr"
        narrow = ctx["width"] < 600   # estrecha: emblema y título más pequeños, para que el título («Selección en curso») no salga cortado
        c = ui.card(self.box)
        row = ui.frame(c)
        row.pack(fill="x")
        st_col = {"ban": "bad", "pick": "good"}.get(r["turn"])
        tk.Frame(row, width=4, bg=ui.hexm(PAL[st_col]) if st_col else ui.hexm(ui.acc)).pack(side="left", fill="y", padx=(0, 12))
        if sr and r["role"] in ROLES_ES:
            emblem = ctk.CTkLabel(row, image=ui.role_icon(r["role"], 40 if narrow else 56), text="")
            emblem.pack(side="left", padx=(0, 12 if narrow else 16))
            if ui.anim and ui.anim_on():
                self.enter(emblem, r["role"])
        self.timer_lbl = ctk.CTkLabel(row, text="")
        self.timer_lbl.pack(side="right")   # primero: con un título largo y la ventana estrecha se quedaba sin sitio y no salía
        left = ui.frame(row)
        left.pack(side="left")
        turn = r["turn"]
        dot = {"ban": "bad", "pick": "good"}.get(turn, "dim")
        planning = "Planificación" if ctx["width"] < 660 else "Planificación: marca tu campeón"
        waiting = planning if session["timer"]["phase"] == "PLANNING" else "Selección en curso"
        title = {"ban": "Te toca banear", "pick": "Te toca elegir"}.get(turn, waiting)
        head = ui.frame(left)
        head.pack(anchor="w")
        dot_lbl = ui.lbl(head, "●", 16, dot)
        dot_lbl.pack(side="left", padx=(0, 8))
        ui.lbl(head, title, 15 if narrow else 20, "fg", True, True).pack(side="left")
        if turn and ui.anim_on():
            ui.pulse(dot_lbl, ui.hexm(dot), ui.hexm("dim"))
        if sr:
            role = ROLES_ES.get(r["role"], "sin asignar")
            mine = ui.frame(left)
            mine.pack(anchor="w", pady=(2, 4))
            ui.lbl(mine, "Tu línea: ", 11, "dim").pack(side="left")
            ui.lbl(mine, role.upper(), 12, ui.acc, True).pack(side="left")   # junto al emblema, la línea dicha en grande: se entiende sin conocer el dibujo
            steps = ui.frame(left)
            steps.pack(anchor="w")
            idx = self.step(session)
            for i, name in enumerate(self.STEPS):
                ui.lbl(steps, "●" if i <= idx else "○", 9, ui.acc if i <= idx else "dim").pack(side="left")
                ui.lbl(steps, f" {name}", 9, "fg" if i == idx else "dim", i == idx).pack(side="left")
                if i < len(self.STEPS) - 1:
                    ui.lbl(steps, " · " if narrow else "  ─  ", 10, "dim").pack(side="left")
        else:
            ui.lbl(left, f"{r['mode']['group'] or 'Otro modo'}  ·  sin roles ni bans", 11, "dim").pack(anchor="w", pady=(2, 0))
        lines = sr and (comp_line(r.get("enemy_stats")) or comp_line(r.get("team_stats")))
        if lines:
            team_bars(ui, c, (("Rivales", r.get("enemy_stats")), ("Tu equipo", r.get("team_stats"))), ctx["width"])
        self.tick(ctx)

    def enter(self, label, role, i=0, frames=14):
        """Animación de entrada del emblema de línea (una vez, al empezar la selección o cambiar tu turno)."""
        if not label.winfo_exists() or i > frames:
            return
        label.configure(image=self.ui.role_icon(role, 56, round(i / frames, 3)))
        label.after(22, self.enter, label, role, i + 1)

    def tick(self, ctx):
        """Solo cambia la imagen del anillo: no se repinta nada más."""
        if self.timer_lbl is None or not self.timer_lbl.winfo_exists() or not ctx.get("session"):
            return
        secs, inf = asesor.timer_left(ctx["session"], ctx["got"])
        total = max(1.0, ctx["session"]["timer"].get("totalTimeInPhase", 30000) / 1000)
        img = self.ui.ring(0 if inf else secs / total, 58, "∞" if inf else str(secs), "bad" if secs <= 8 and not inf else self.ui.acc)
        self.timer_lbl.configure(image=img)
        self.timer_lbl.image = img


def rival_lines(ui, parent, opp, role, cid, width):
    """«Tu historial contra X» (rivals.py): solo si has jugado contra él en esta línea."""
    if not opp or opp not in ui.champs:
        return
    try:
        import rivals
        texts = rivals.lines(nucleo.CACHE, opp, role, cid, nucleo.name(opp, ui.champs))
        pocas = bool(texts) and rivals.cuantas(nucleo.CACHE, opp, role) < rivals.POCAS   # 1 o 2 partidas: tenue, no en negrita (pesaba más que el dato de miles)
        nucleo.diag_once(f"Historial contra el rival (campeón {opp}, línea {role or '?'}): " + ("se enseña" if texts else "sin partidas contra él en esa línea"))
    except Exception:
        nucleo.log_exc("Tu historial contra el rival")
        return
    for n, text in enumerate(texts):
        ui.lbl(parent, text, 11 if not n and not pocas else 10, "fg" if not n and not pocas else "dim", not n and not pocas, anchor="w", justify="left",
               wraplength=max(240, width)).pack(anchor="w", pady=(0, 8 if n == len(texts) - 1 else 0))


class MyPick(Section):
    """El campeón que has marcado o bloqueado: su build y runas aparecen solos, estuviera o no entre las recomendaciones."""
    LANES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}
    opened = set()   # campeones sin bloquear cuya build el usuario ha abierto a mano

    def key(self, ctx):
        r = ctx["r"]
        return (r.get("mine"), r.get("mine_locked"), r.get("mine") in self.opened, r["role"], r["lane_opp"], r["mode"]["kind"], tuple(r.get("enemies") or ()), r.get("lane_opp_auto"),
                tuple((x["enemy"], x["nivel"]) for x in r.get("mine_riesgos") or ()))

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        cid, lane = r.get("mine"), self.LANES.get(r["role"])
        if r["mode"]["kind"] != "sr" or not cid or cid not in ui.champs or not lane:
            self.box.configure(height=1)
            return
        c = ui.card(self.box)
        head = ui.frame(c)
        head.pack(fill="x", pady=(0, 8))
        ui.champ(head, cid, 44, False).pack(side="left", padx=(0, 12))
        txt = ui.frame(head)
        txt.pack(side="left")
        ui.lbl(txt, "TU CAMPEÓN ELEGIDO" if r.get("mine_locked") else "SIN CONFIRMAR · LO ESTÁS MARCANDO", 10, "dim" if r.get("mine_locked") else "warn", True).pack(anchor="w")
        ui.lbl(txt, nucleo.name(cid, ui.champs), 18, "fg", True, True).pack(anchor="w")
        try:   # si las últimas notas del parche tocaron a este campeón, una línea lo dice (sin red: solo lo ya guardado)
            import ui_patch
            chip = ui_patch.patch_chip(ui, txt, cid)
            if chip is not None:
                chip.pack(anchor="w", pady=(2, 0))
        except Exception:
            nucleo.log_exc("Aviso de parche en la selección")
        for rk in (r.get("mine_riesgos") or [])[:2]:   # un campeón que pierde de verdad contra un rival visible (según miles de partidas): se avisa también al marcarlo
            ui.lbl(c, "Ojo: " + asesor.texto_riesgo(ui.champs, cid, rk), 11, "warn", True, anchor="w", justify="left",
                   wraplength=max(240, ctx["width"] - 110)).pack(anchor="w", pady=(0, 8))
        if not r.get("mine_locked") and cid not in self.opened:
            # marcado pero sin bloquear: puede cambiar, así que no se despliega su build entera (empujaba las recomendaciones fuera de la pantalla); un clic la abre
            more = ui.lbl(c, "▸ Ver su build y su enfrentamiento (aún sin confirmar)", 10, "info", True, anchor="w")
            more.pack(anchor="w")
            more.configure(cursor="hand2")

            def open_it(_e=None, cid=cid):
                self.opened.add(cid)
                self.refresh(ctx, True)
            more.bind("<Button-1>", open_it)
            return
        import ui_opp
        pk = ui_opp.picker(ui, c, cid, lane, r.get("enemies") or [], r.get("lane_opp_auto") or 0,
                           ui.opp_now(), ui.set_opp, ctx["width"] - 110, guess=bool(r.get("lane_opp_guess")))
        if pk is not None:
            pk.pack(fill="x", pady=(0, 12))
        build_panel(ui, c, cid, lane, r["lane_opp"] or None, ctx["width"] - 110, r.get("enemy_stats"), auto_runes=bool(r.get("mine_locked")),
                    intro=lambda host: rival_lines(ui, host, r["lane_opp"], r["role"], cid, ctx["width"] - 110)).pack(fill="x")
        import ui_claves
        ui_claves.block(ui, c, cid, ctx["width"] - 110)
        import ui_guias
        ui_guias.block(ui, c, cid, ctx["width"] - 110, r["lane_opp"] or 0)
        import ui_guide
        ui_guide.guide_block(ui, c, cid, r["lane_opp"] or None, lane, ctx["width"])


def jump_buttons(ui, box, items, width):
    """Los botones de «Ir a» en tantas filas como hagan falta según lo que mide cada nombre. `items`: [(nombre, acción)]."""
    font, sx = ui.tkf(10, False, False), ui.scale_px()
    widths = [font.measure(n) / sx + 20 for n, _cmd in items]
    for idx in flow(widths, max(160, width - 40), 6):
        row = ui.frame(box)
        row.pack(fill="x", padx=8, pady=(0, 4))
        for i in idx:   # cada sección, en su propio recuadro con borde: se distinguen de un vistazo y caben en una fila
            name_, cmd = items[i]
            ctk.CTkButton(row, text=name_, width=0, height=26, corner_radius=7, font=ui.font(10), fg_color=PAL["card2"], border_width=1,
                          border_color=PAL["edge"], text_color=PAL["fg"], hover_color=PAL["border"], command=cmd).pack(side="left", padx=(0, 8))


class JumpBar(Section):
    """Fila de atajos «Ir a: Tu campeón · Recomendaciones · …» arriba de la selección: la pantalla es larga y cada bloque está a varias pantallas del siguiente.
    Solo salen los bloques que ahora tienen contenido. Se repinta la última (después de las demás secciones) para saber cuáles hay."""

    def __init__(self, ui, parent, gui):
        super().__init__(ui, parent)
        self.gui, self.targets, self.ctx = gui, [], None

    def label(self, name, sec):
        """«Tu dúo» pasa a «Tu trío» o «Tu grupo» cuando vais más de dos."""
        if name != "Tu dúo" or self.ctx is None or not hasattr(sec, "mates"):
            return name
        import duo
        return {"trio": "Tu trío", "group": "Tu grupo", "full": "Tu grupo"}.get(duo.party_kind(len(sec.mates(self.ctx))), name)

    def present(self):
        return [(self.label(n, s), s) for n, s in self.targets if s.box.winfo_children()]   # (la altura aún no se ha calculado justo tras repintar: se mira si hay contenido)

    def key(self, ctx):
        self.ctx = ctx
        return tuple(n for n, _s in self.present()) + (ctx["r"]["mode"]["kind"], int(ctx["width"]) // 40)

    def build(self, ctx):
        items = self.present()
        if len(items) < 2:
            self.box.configure(height=1)
            return
        jump_buttons(self.ui, self.box, [(n, lambda s=s: self.go(s)) for n, s in items], ctx["width"])

    def go(self, sec):
        """Baja (o sube) hasta el bloque, dejando su cabecera en lo alto de la ventana."""
        self.gui.go_to(sec.box)


def mate_champs(ctx):
    """{campeón: nombre} de lo que juega quien va contigo (lo que más usa según su perfil y lo que ha llevado a tu lado 3 veces o más): no se propone banearlo."""
    import duo
    r, out = ctx["r"], {}
    theirs = {e.get("puuid") for e in r.get("enemy_cells") or []}
    for pu in sorted(set(r.get("party") or ()) - theirs):
        p = (ctx.get("players") or {}).get(pu) or {}
        who = p.get("name") or players.NAMES.get(pu) or "tu dúo"
        mine = list(p.get("top") or [])
        try:
            data = duo.detail(nucleo.CACHE, pu)
            mine += [c for c, _w, g in (data or {}).get("theirs") or [] if g >= duo.MIN_TOGETHER]
        except Exception:
            nucleo.log_exc("Campeones de tu dúo")
        for cid in mine:
            out.setdefault(cid, who)
    return out


def ban_lists(r, mates):
    """(tus ideas, las del parche, lo quitado por ser de tu dúo [(campeón, quién)]) para la tarjeta de baneos."""
    ideas = [x for x in r["ban_ideas"] if x[3] not in mates]
    pool = r.get("meta_spare") or r.get("meta_bans") or []
    threats = [x for x in pool if x[2] not in mates][: max(0, 3 - len(ideas))]
    would = [(x[0], x[3]) for x in r["ban_ideas"]] + [(x[0], x[2]) for x in r.get("meta_bans") or []]
    return ideas, threats, [(n, mates[cid]) for n, cid in would if cid in mates]


def ban_fill(r, mates):
    """(ideas, «peor te va», parche, quitados): las ideas y, hasta juntar tres, lo de tus partidas bajo el umbral (con 2 o más partidas), después lo del
    parche y, solo si aún faltan, los de poca muestra (una sola partida, o «1 derrota de 2»: una anécdota que no desplaza al parche)."""
    ideas, threats, skipped = ban_lists(r, mates)
    mine = [x for x in r.get("ban_near") or [] if x[3] not in mates and x[3] not in {i[3] for i in ideas}]
    firme = lambda x: x[2] >= 2 and x[2] - x[1] >= 2   # con 2 derrotas al menos: «1 derrota de 2» ya no cuenta como tuyo
    near = [x for x in mine if firme(x)][: max(0, 3 - len(ideas))]
    used = {x[3] for x in near}
    pool = r.get("meta_spare") or r.get("meta_bans") or []
    threats = [x for x in pool if x[2] not in mates and x[2] not in used][: max(0, 3 - len(ideas) - len(near))]
    used |= {x[2] for x in threats}
    near += [x for x in mine if not firme(x) and x[3] not in used][: max(0, 3 - len(ideas) - len(near) - len(threats))]
    return ideas, near, threats, skipped


def skipped_text(skipped):
    """«No te propongo Singed ni Yone: los juega Andr3s.»"""
    if not skipped:
        return ""
    names = [n for n, _who in skipped]
    who = sorted({w for _n, w in skipped})
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ni " + names[-1]
    people = who[0] if len(who) == 1 else "tu grupo"
    return f"No te propongo {joined}: {'lo' if len(names) == 1 else 'los'} juega {people}."


class BanIdeas(Section):
    def key(self, ctx):
        r = ctx["r"]
        active = r["turn"] == "ban" or ctx["session"]["timer"]["phase"] == "PLANNING"
        return (active, tuple(x[3] for x in r["ban_ideas"]), tuple(x[3] for x in r.get("ban_near") or []), r.get("meta_old"),
                tuple((x[2], round(x[1], 1)) for x in r.get("meta_bans") or []), r["mode"]["kind"],
                tuple(sorted(mate_champs(ctx).items())) if active else ())

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        if r["mode"]["kind"] != "sr" or not (r["turn"] == "ban" or ctx["session"]["timer"]["phase"] == "PLANNING"):
            return
        ideas, near, threats, skipped = ban_fill(r, mate_champs(ctx))
        note = skipped_text(skipped)
        wrap = max(240, ctx["width"] - 110)
        old = f"datos guardados del {r['meta_old']}" if r.get("meta_old") else ""
        title = "Banea a quien te gana en tu línea" if ideas or near or not threats else "Lo que más gana en tu línea este parche"
        c = ui.card(self.box, title)

        def line(text, pady=(0, 0), size=9):
            ui.lbl(c, text, size, "dim", anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=pady)

        def cells(items, size, border, color, text):
            row = ui.frame(c)
            row.pack(anchor="w")
            for it in items:
                cell = ui.frame(row)
                cell.pack(side="left", padx=(0, 16))
                ui.champ(cell, it[-1], size, False, border).pack(side="left")
                ui.lbl(cell, f"{it[0]}\n{text(it)}", 10 if size >= 40 else 9, color, justify="left", anchor="w").pack(side="left", padx=8)

        lost = lambda it: f"{it[2] - it[1]} {'derrota' if it[2] - it[1] == 1 else 'derrotas'} de {it[2]}"
        if ideas:
            cells(ideas, 40, "#ff5a5f", "bad", lost)
        if near:
            # no llegan al umbral por tener pocas partidas O por ir más igualados (2 derrotas de 4): el rótulo no puede decir solo «pocas partidas»
            line("Contra quien peor te va, aunque todavía no está claro:" if not ideas else "Y también, aunque menos claro:", (10 if ideas else 0, 4))
            cells(near, 40 if not ideas else 32, None, "dim", lost)
        if threats:   # menos de tres tuyas: se completa con lo que más gana en tu línea, separado y dicho
            if ideas or near:
                line("Y lo que más gana en tu línea este parche (todos los jugadores" + (f"; {old}" if old else "") + "):", (10, 4))
            cells(threats, 32 if ideas or near else 40, None, "dim", lambda it: f"{it[1]:.1f} %".replace(".", ","))
            if not (ideas or near):
                line("Ningún rival de tu línea destaca todavía en tus partidas: son datos de todos los jugadores (Lolalytics" + (f", {old}" if old else "") + ").", (6, 0))
        if not (ideas or near or threats):
            line("No hay propuestas: en tus partidas no hay ningún rival de esta línea contra el que pierdas la mitad o más"
                 + ("" if r.get("meta_spare") else ", y los datos del parche (Lolalytics) no están disponibles ahora") + ". Puedes mirar «Enfrentamiento».", size=11)
        if note:
            line(note, (8, 0))


class Lobby(Section):
    """Tu equipo: quién es cada aliado, su rango, su forma reciente y cómo le va con el campeón que ha elegido."""

    def key(self, ctx):
        r, pl = ctx["r"], ctx["players"]
        return (tuple((a["cell"], a["champ"], a["role"], a["puuid"], bool(a.get("hover"))) for a in r["ally_cells"]),
                tuple(sorted((k, v.get("name", ""), len(v.get("recent", [])), bool(v.get("error"))) for k, v in pl.items())),
                tuple(r["party"]), self.ui.conf["show_teams"], r["mode"]["kind"], json.dumps(r["mates"], sort_keys=True))

    def build(self, ctx):
        ui, r, pl = self.ui, ctx["r"], ctx["players"]
        if not ui.conf["show_teams"] or not r["ally_cells"]:
            return
        st0 = r["ally_stats"]
        summ = f"{len(r['ally_cells'])} {'aliado' if len(r['ally_cells']) == 1 else 'aliados'}" + (f" · físico {st0['ad']} / mágico {st0['ap']}{mezclado(st0)} · control {ctl(st0['cc'])}" if st0 and elegidos(st0) else "")
        ui.fold(self.box, "Tu equipo", lambda c: self.fill(c, ctx), summ, "sel_team", False)

    def fill(self, c, ctx):
        ui, r, pl = self.ui, ctx["r"], ctx["players"]
        party = set(r["party"])
        if r["mode"]["kind"] != "sr":  # sin roles ni perfiles: solo los campeones que lleva el equipo
            row = ui.frame(c)
            row.pack(anchor="w")
            for a in r["ally_cells"]:
                ui.champ(row, a["champ"], 44, True, (ui.hexm(PAL["warn"]) if a.get("hover") else "#3ddc84") if a["champ"] else None).pack(side="left", padx=4)
            if any(a.get("hover") for a in r["ally_cells"]):
                ui.lbl(c, "Los marcados en naranja aún no han bloqueado su campeón.", 10, "dim", anchor="w").pack(anchor="w", pady=(4, 0))
        else:
            for a in r["ally_cells"]:
                p = pl.get(a["puuid"]) if a["puuid"] else None
                self.row(c, a, p, a["puuid"] in party, len(party), bool(pl) or not a["puuid"], r["mates"].get(a["puuid"]), qid=r["mode"]["id"])
            if r["ally_cells"] and not any(a["puuid"] for a in r["ally_cells"]):
                ui.lbl(c, "En esta cola Riot oculta los nombres hasta que empieza la partida, así que no hay rango ni historial de tus aliados. "
                          "Se muestran su línea y su campeón.", 10, "dim", anchor="w", justify="left", wraplength=max(260, ctx["width"] - 110)).pack(anchor="w", pady=(2, 8))
        st = r["ally_stats"]
        if st and st["ad"] + st["ap"]:
            tot = st["ad"] + st["ap"]
            ui.bar(c, [(st["ad"] / tot, "warn"), (st["ap"] / tot, "info")], 7).pack(fill="x", pady=(8, 4))
            ui.lbl(c, f"Daño físico {st['ad']} · mágico {st['ap']}{mezclado(st)}   ·   Tanques {st['tanks']}   ·   Control {ctl(st['cc'])}", 10,
                   "dim", anchor="w").pack(anchor="w")

    def row(self, parent, a, p, in_party, party_n, loaded, mates=None, ring="#3ddc84", qid=0, tag=None):
        ui = self.ui
        box = ctk.CTkFrame(parent, fg_color=PAL["card2"], corner_radius=12)
        box.pack(fill="x", pady=4)
        inner = ui.frame(box)
        inner.pack(fill="x", padx=12, pady=12)
        ring = ui.hexm(PAL["warn"]) if a.get("hover") else ring   # marcado y sin bloquear: aro naranja y la etiqueta «Sin confirmar»
        ui.champ(inner, a["champ"], 44, False, ring if a["champ"] else None).pack(side="left", anchor="n")
        mid = ui.frame(inner)
        mid.pack(side="left", fill="x", expand=True, padx=12)
        head = ui.frame(mid)
        head.pack(fill="x")
        nm = (p or {}).get("name") or ("Nombre oculto" if not a["puuid"] else "Nombre no disponible" if (p or {}).get("error") else "Cargando…")
        ui.lbl(head, nm, 13, "fg", True).pack(side="left")
        rk = None
        if p and not p.get("error"):   # el rango se coloca antes que las etiquetas: con varias («Dúo», «Juntos…») se quedaba sin sitio y no salía
            rk = (p.get("prem") if qid == 710 else None) or p.get("solo") or p.get("flex")   # en las clasificatorias de 5 cuenta su rango de esa cola
            if rk:
                ui.lbl(head, f"{rk['tier']} {rk['div']}".strip(), 12, TIER_COLORS.get(rk["key"], "fg"), True, True).pack(side="right", padx=(8, 0))
        if ROLES_ES.get(a["role"]):
            ui.chip(head, ROLES_ES[a["role"]], "dim").pack(side="left", padx=(8, 0))
        if a.get("hover"):
            ui.chip(head, "Sin confirmar", "warn").pack(side="left", padx=(8, 0))
        if tag:
            ui.chip(head, tag, "warn").pack(side="left", padx=(8, 0))
        if in_party:
            ui.chip(head, "Dúo contigo" if party_n == 1 else "Tu grupo", "info").pack(side="left", padx=(8, 0))
        if mates and mates[0]:
            g, w = mates
            host_ = head
            if getattr(self, "width", 900) < 640 and in_party:   # estrecha: con «Dúo contigo» delante, «Juntos» se aplastaba; va en su propia fila
                host_ = ui.frame(mid)
                host_.pack(anchor="w", pady=(2, 0))
            ui.chip(host_, f"Juntos {w}V {g - w}D", "good" if w * 2 >= g else "bad").pack(side="left", padx=(0 if host_ is not head else 8, 0))
        if p and not p.get("error"):
            if not rk and len(p.get("recent", [])) < 4:
                ui.chip(head, "Sin rango ni historial", "warn").pack(side="right")
            line = ui.frame(mid)
            line.pack(fill="x", pady=(4, 0))
            rec = p["recent"]
            if rec:
                ui.dots(line, [x["w"] for x in rec]).pack(side="left")
                w = sum(x["w"] for x in rec)
                ui.lbl(line, f"  {w}V {len(rec) - w}D", 10, "dim").pack(side="left")
            champ_name = nucleo.name(a["champ"], ui.champs) if a["champ"] else ""
            if a["champ"]:
                pts = p["mastery"].get(a["champ"], 0)
                txt = f"Maestría {pts // 1000}k con {champ_name}" if pts >= 1000 else f"Primera vez con {champ_name}"
                ui.chip(line, txt, "good" if pts >= 50000 else "warn" if pts < 1000 else "info").pack(side="right")
            line2 = ui.frame(mid)
            line2.pack(fill="x", pady=(4, 0))
            for cid in p["top"][:3]:
                ui.champ(line2, cid, 22, False).pack(side="left", padx=(0, 4))
            extra = []
            if p["roles"]:
                extra.append("Suele jugar: " + ", ".join(ROLES_ES.get(x, x).lower() for x in p["roles"]))
            if p["wr10"] is not None and len(p["recent"]) >= 6:
                extra.append("racha negativa" if p["wr10"] < .4 else "en buena racha" if p["wr10"] >= .65 else "")
            ui.lbl(line2, "  ·  ".join(x for x in extra if x), 10, "dim").pack(side="left", padx=4)
            profile_toggle(self, box, inner, mid, a, p, qid)
        elif p and p.get("error"):
            ui.lbl(mid, "El cliente no ha entregado sus datos (perfil oculto o sin respuesta).", 10, "dim").pack(anchor="w")
        elif not loaded:
            ui.lbl(mid, "Cargando datos del jugador…", 10, "dim").pack(anchor="w", pady=(4, 0))


def profile_toggle(self, box, inner, mid, a, p, qid):
    """«Perfil completo»: despliega bajo la tarjeta todo lo que el cliente sabe del jugador (ui_player.py). Recuerda qué perfiles estaban abiertos."""
    import ui_player
    ui = self.ui
    opened = ui.__dict__.setdefault("open_prof", set())
    key = a.get("puuid") or ""
    det = ui.frame(box)
    lab = ui.lbl(mid, "", 10, "info", True)
    lab.pack(anchor="w", pady=(8, 0))

    def paint():
        if key in opened:
            lab.configure(text="▾ Ocultar perfil")
            det.pack(fill="x", padx=12, pady=(0, 12))
            if not det.winfo_children():
                ui_player.build(ui, det, p, qid, getattr(self, "width", 520))
        else:
            lab.configure(text="▸ Perfil completo")
            det.pack_forget()

    def toggle(_e=None):
        opened.symmetric_difference_update({key})
        paint()
    lab.configure(cursor="hand2")
    lab.bind("<Button-1>", toggle)
    paint()


class Enemies(Section):
    def key(self, ctx):
        r = ctx["r"]
        pl = ctx["players"]
        return (tuple(r["enemies"]), ctx["session"]["theirTeam"] and len(ctx["session"]["theirTeam"]), self.ui.conf["show_teams"],
                self.ui.conf["compact"], r["mode"]["kind"], tuple((e["cell"], e["champ"], e["puuid"]) for e in r["enemy_cells"]),
                tuple(sorted((k, v.get("name", ""), len(v.get("recent", [])), bool(v.get("error"))) for k, v in pl.items() if k in {e["puuid"] for e in r["enemy_cells"]})))

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        if ui.conf["compact"] or not ui.conf["show_teams"]:
            return
        if r["mode"]["kind"] != "sr" and not r["enemies"]:  # Arena, personalizadas, ARAM: sin rivales conocidos no hay nada que enseñar
            return
        st0 = r["enemy_stats"]
        named = any(e["puuid"] for e in r["enemy_cells"])
        summ = f"{len(r['enemies'])} de 5 elegidos" + (" · con sus nombres" if named else "") + (f" · físico {st0['ad']} / mágico {st0['ap']}{mezclado(st0)}" if st0 and elegidos(st0) else "")
        ui.fold(self.box, "Equipo rival", lambda c: self.fill(c, ctx), summ, "sel_enemy", True)

    def fill(self, c, ctx):
        ui, r = self.ui, ctx["r"]
        row = ui.frame(c)
        row.pack(fill="x")
        icons = ui.frame(row)
        icons.pack(side="left")
        for i in range(5):
            ui.champ(icons, r["enemies"][i] if i < len(r["enemies"]) else 0, 48, True, "#ff5a5f").pack(side="left", padx=4)
        st = r["enemy_stats"]
        if st:
            narrow = ctx["width"] < 640
            info = ui.frame(c if narrow else row)
            if narrow:
                info.pack(fill="x", pady=(8, 0))
            else:
                info.pack(side="left", padx=16, fill="x", expand=True, anchor="n")
            tot = st["ad"] + st["ap"]
            if tot:
                ui.bar(info, [(st["ad"] / tot, "warn"), (st["ap"] / tot, "info")], 7).pack(fill="x", pady=(4, 4))
            ui.lbl(info, f"Daño físico {st['ad']}  ·  mágico {st['ap']}{mezclado(st)}", 10, "dim", anchor="w").pack(anchor="w")
            ui.lbl(info, f"Tanques {st['tanks']}  ·  control {ctl(st['cc'])}", 10, "dim", anchor="w").pack(anchor="w")
            if st["tip"]:
                ui.lbl(info, st["tip"], 10, "warn", True, anchor="w", wraplength=230, justify="left").pack(anchor="w", pady=(2, 0))
        # con los nombres visibles se ve quién es cada rival: rango, forma reciente, campeones que más juega y maestría con el que elige
        pl = ctx["players"]
        cells = [e for e in r["enemy_cells"] if e["puuid"]]
        if cells and r["mode"]["kind"] == "sr":
            ui.lbl(c, "JUGADORES RIVALES", 10, "dim", True).pack(anchor="w", pady=(12, 2))
            import draft5
            roles = draft5.infer_roles(r["enemy_cells"], pl, ui.champs) if draft5.is_draft(r) else {}
            for e in cells:
                Lobby.row(self, c, {"champ": e["champ"], "role": roles.get(e["puuid"], ""), "puuid": e["puuid"]}, pl.get(e["puuid"]), False, 0,
                          bool(pl), None, "#ff5a5f", r["mode"]["id"])


class PlanCard(Section):
    """«Tu plan para esta partida»: con el campeón bloqueado, tres líneas para leer antes de cargar: el objetivo de la línea, tu objetivo personal de «Tu forma
    reciente» y cómo te va contra tu rival. Todo sale de tus datos; lo que no se sabe no se dice."""
    LANES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}

    def __init__(self, ui, parent):
        super().__init__(ui, parent)
        self.polls = 0

    def lines(self, r):
        """[(rótulo, texto, color)] de lo que se sabe ahora, y si el % contra el rival aún se está cargando."""
        ui, out, loading = self.ui, [], False
        cid, role = r.get("mine"), r.get("role") or ""
        lane = self.LANES.get(role)
        try:
            import patrones
            goal = patrones.goal(patrones.current_for(nucleo.CACHE, role, cid), role, nucleo.name(cid, ui.champs))
            if goal:
                out.append(("OBJETIVO DE LÍNEA", goal.split(": ", 1)[-1][:1].upper() + goal.split(": ", 1)[-1][1:], "warn"))
        except Exception:
            nucleo.log_exc("Plan de la partida: objetivo")
        try:
            t = form.trends(history_cached(), role=role)   # solo partidas de esta línea: tu media de apoyo no es la de tirador
            personal = form.next_goal(t)
            if personal:
                out.append(("PARA TI", personal.split(": ", 1)[-1][:1].upper() + personal.split(": ", 1)[-1][1:], ui.acc))
        except Exception:
            nucleo.log_exc("Plan de la partida: forma")
        try:
            rec = form.champion_record(history_cached(), cid, role)
            if rec:
                w, n, kda = rec
                kda_txt = f"{kda:.1f}".replace(".", ",")
                out.append(("CON " + nucleo.name(cid, ui.champs).upper(), f"{w} victorias en tus últimas {n} partidas con él (KDA medio {kda_txt}).",
                            "good" if w / n >= 0.6 else "bad" if w / n <= 0.4 else "fg"))
            curve = form.length_note(history_cached(), cid, role)
            if curve:
                out.append(("DURACIÓN", curve, "fg"))
        except Exception:
            nucleo.log_exc("Plan de la partida: tu campeón")
        opp = r.get("lane_opp")
        if opp and opp in ui.champs and lane:
            try:
                import ui_opp
                rows = ui_opp._rows(ui, cid, lane)
                loading = rows == "cargando"
                w = ui_opp.wr_vs(ui, rows, opp)
                if w:
                    rival = nucleo.name(opp, ui.champs)
                    enough = w[1] >= 300   # con pocas partidas el margen de error es de varios puntos: no se da veredicto
                    hint = ("pocas partidas: tómalo solo como orientación" if not enough else "cruce favorable: aprovéchalo" if w[0] >= 53 else "cruce difícil: juega seguro hasta tener tus objetos" if w[0] <= 47 else "cruce igualado")
                    pct, n = f"{w[0]:.1f}".replace(".", ","), f"{w[1]:,}".replace(",", ".")
                    out.append(("CONTRA " + rival.upper(), f"{pct} % de victorias con tu campeón ({n} partidas): {hint}.",
                                "good" if enough and w[0] >= 53 else "bad" if enough and w[0] <= 47 else "fg"))
            except Exception:
                nucleo.log_exc("Plan de la partida: rival")
        return out, loading

    def key(self, ctx):
        r = ctx["r"]
        if r["mode"]["kind"] != "sr" or not r.get("mine_locked"):
            return ("no",)
        lines, loading = self.lines(r)
        return (r.get("mine"), r.get("lane_opp"), tuple(l[1] for l in lines), loading, ctx["width"] < 560)

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        if r["mode"]["kind"] != "sr" or not r.get("mine_locked") or r.get("mine") not in ui.champs:
            return
        lines, loading = self.lines(r)
        if loading and self.polls < 25:   # el % contra el rival llega de la red: se vuelve a mirar en un momento
            self.polls += 1
            self.box.after(800, lambda: self.box.winfo_exists() and self.refresh(ctx))
        if not lines:
            return
        c = ui.card(self.box, "Tu plan para esta partida")
        narrow = ctx["width"] < 560   # estrecha: el rótulo va encima del texto (al lado, el texto se salía por la derecha)
        for label, text, color in lines:
            row = ui.frame(c)
            row.pack(fill="x", pady=(8 if narrow else 4, 0))
            if narrow:
                ui.lbl(row, label, 10, "dim", True, anchor="w").pack(anchor="w")
                ui.lbl(row, text, 11, color, True, anchor="w", justify="left", wraplength=max(200, ctx["width"] - 90)).pack(anchor="w")
                continue
            ui.lbl(row, label, 10, "dim", True, width=130, anchor="w").pack(side="left", anchor="n", pady=(2, 0))
            ui.lbl(row, text, 11, color, True, anchor="w", justify="left", wraplength=max(240, ctx["width"] - 230)).pack(side="left", fill="x", expand=True)
