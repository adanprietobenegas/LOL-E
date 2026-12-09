"""Selección: «Tu dúo» (o tu grupo de hasta cinco): rango, forma y cómo os va juntos.
"""
import time
import players
import nucleo
from ui_kit import ROLES_ES, col
from ui_section import Section


class DuoCard(Section):
    """Tu dúo antes de elegir (duo.py y su perfil): cómo os va juntos, con qué campeones y cuáles te han funcionado a su lado.
    Con tu campeón ya bloqueado se queda en el resumen: ya no hay nada que decidir."""

    def mates(self, ctx):
        r = ctx["r"]
        if r["mode"]["kind"] != "sr":
            return []
        theirs = {e.get("puuid") for e in r.get("enemy_cells") or []}   # en clasificatoria el cliente puede no dar el identificador de tus aliados
        mates = sorted(set(r.get("party") or ()) - theirs)
        return mates[:4]   # dúo (2 en SoloQ), y en Flexible de 2, 3 o 5: un dúo tiene su tarjeta completa; con más gente, una tarjeta compacta con una fila por persona

    @staticmethod
    def champ_of(ctx, puuid):
        """El campeón que lleva (o marca) ahora, si el cliente dice cuál es su sitio; 0 si no."""
        cells = (ctx.get("session") or {}).get("myTeam") or []
        return next((p.get("championId") or p.get("championPickIntent") or 0 for p in cells if p.get("puuid") == puuid), 0)

    def key(self, ctx):
        r, players_ = ctx["r"], ctx.get("players") or {}
        who = tuple((pu, self.champ_of(ctx, pu), (players_.get(pu) or {}).get("name") or players.NAMES.get(pu, ""),
                     len((players_.get(pu) or {}).get("recent") or ())) for pu in self.mates(ctx))
        return (who, r["role"], r.get("mine_locked"), self.picking(ctx), tuple(r.get("bans") or ()), int(ctx["width"]) // 40)

    @staticmethod
    def picking(ctx):
        """Fase de elegir (ni planificación ni tu baneo, sin bloquear): las recomendaciones tienen que verse sin desplazar."""
        r = ctx["r"]
        planning = (ctx.get("session") or {}).get("timer", {}).get("phase") == "PLANNING"
        return not (r.get("turn") == "ban" or planning or r.get("mine_locked"))

    def build(self, ctx):
        mates = self.mates(ctx)
        if len(mates) > 1:
            try:
                self.group(ctx, mates)
            except Exception:
                nucleo.log_exc("Historial con tu grupo")
            mates = []
        for pu in mates:
            try:
                self.one(ctx, pu)
            except Exception:
                nucleo.log_exc("Historial con tu dúo")
        if not self.box.winfo_children():
            self.box.configure(height=1)

    def group(self, ctx, mates):
        """Grupo de 3 a 5 (Flexible): una sola tarjeta compacta, una fila por compañero (campeón que lleva, partidas juntas y su victoria). Con el equipo entero en grupo, lo dice."""
        import duo
        ui, r = self.ui, ctx["r"]
        if r.get("mine_locked"):
            return   # con el campeón ya elegido no hay nada que decidir: ocupa sitio delante de tu build
        players_ = ctx.get("players") or {}
        cname = lambda c: nucleo.name(c, ui.champs)
        wrap = max(260, int(ctx["width"]) - 110)
        c = ui.card(self.box)
        kind = duo.party_kind(len(mates))
        ui.lbl(c, duo.party_title(len(mates)) + f" · {len(mates) + 1} PERSONAS", 10, "dim", True, anchor="w").pack(anchor="w")
        if kind == "full":
            ui.lbl(c, "Vais los cinco juntos: no hay nadie desconocido en tu equipo; las decisiones de línea y de campeón son vuestras.", 11, "fg",
                   anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=(4, 0))
        memo = getattr(self, "_rows_memo", None)
        if memo and memo[0] == tuple(mates) and time.time() - memo[1] < 30:   # leer el historial por cada compañero en cada repintado (también al redimensionar) se nota
            rows = memo[2]
        else:
            rows = duo.party_rows(nucleo.CACHE, mates)
            self._rows_memo = (tuple(mates), time.time(), rows)
        for row in rows:
            pu, st = row["puuid"], row["stats"]
            who = (players_.get(pu) or {}).get("name") or players.NAMES.get(pu) or "compañero"
            line = ui.frame(c)
            line.pack(fill="x", pady=(8, 0))
            cid = self.champ_of(ctx, pu)
            if cid and cid in ui.champs:
                ui.champ(line, cid, 28, False).pack(side="left", padx=(0, 8))
            if st:
                txt = f"{who}: {st['wins']} de {st['n']} juntos ({round(100 * st['wins'] / st['n'])} %)"
                if st["combo"]:
                    mine, theirs, w, g = st["combo"]
                    txt += f"  ·  mejor: tú {cname(mine)} y {cname(theirs)} ({w} de {g})"
            else:
                txt = f"{who}: menos de 3 partidas juntos"
            ui.lbl(line, txt, 10, "fg" if st else "dim", anchor="w", justify="left", wraplength=wrap - 40).pack(side="left")

    def one(self, ctx, pu):
        import duo
        ui, r = self.ui, ctx["r"]
        p = (ctx.get("players") or {}).get(pu) or {}
        who = p.get("name") or players.NAMES.get(pu) or "tu dúo"
        cname = lambda c: nucleo.name(c, ui.champs)
        their = self.champ_of(ctx, pu)
        head = duo.lines(nucleo.CACHE, pu, who, cname)
        data = duo.detail(nucleo.CACHE, pu, r["role"], their) if head else None
        nucleo.diag_once(f"Historial con el dúo (cuenta {pu[:8]}): " + ("se enseña" if head else "menos de 3 partidas juntos guardadas"))
        recent = p.get("recent") or []
        if not head and (not recent or r.get("mine_locked") or self.picking(ctx)):
            return   # sin historial juntos solo ayuda antes de elegir («Su momento»): al elegir sería una tarjeta vacía delante de las recomendaciones
        wrap = max(260, int(ctx["width"]) - 110)
        c = ui.card(self.box)
        ui.lbl(c, "Tu dúo · " + who, 14, "fg", True, True, anchor="w").pack(anchor="w")
        ui.lbl(c, head[0] if head else "Habéis jugado menos de 3 partidas juntos: aún no hay historial que comparar.", 12, "fg", True,
               anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=(4, 0))
        now = data and data["with_theirs"]
        if now and their in ui.champs:
            mine = "  ·  ".join(f"{cname(k)} {w} de {g}" for k, w, g in now["mine"])
            here = f" en {ROLES_ES[r['role']].lower()}" if data["mine_role"] and ROLES_ES.get(r["role"]) else ""
            ui.lbl(c, f"Ahora lleva {cname(their)}. Contigo{here}: {now['wins']} de {now['n']} ganadas  ({mine}).", 11, ui.acc, True,
                   anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=(4, 0))
        if r.get("mine_locked"):
            return
        picking = self.picking(ctx)
        if recent and not picking:
            wins = sum(1 for x in recent if x.get("w"))
            rank = p.get("solo") or {}
            bits = [f"{rank['tier']} {rank['div']}".strip() + " en Solo/Dúo"] if rank.get("tier") else []
            bits.append(f"{wins} de sus {len(recent)} últimas ganadas")
            tops = [cname(x) for x in p.get("top") or [] if x in ui.champs]
            if tops:
                bits.append("lo que más juega: " + ", ".join(tops))
            ui.lbl(c, "Su momento: " + "  ·  ".join(bits) + ".", 10, "dim", anchor="w", justify="left", wraplength=wrap).pack(anchor="w", pady=(4, 0))
        if not data:
            return
        banned = set(r.get("bans") or ())
        role = ROLES_ES.get(r["role"], "")
        cols = [(f"CON {who.upper()} DE", [((k,), w, g) for k, w, g in data["theirs"]]),
                ("TÚ A SU LADO" + (f" · {role.upper()}" if data["mine_role"] and role else ""), [((k,), w, g) for k, w, g in data["mine"]]),
                ("MEJORES PAREJAS (TÚ + SU CAMPEÓN)", [((a, b), w, g) for a, b, w, g in data["pairs"]])]
        cols[0] = (f"CAMPEONES DE {who.upper()} CONTIGO", cols[0][1])
        cols = [(title, rows) for title, rows in cols if rows]
        if not cols:
            return
        side = ctx["width"] >= 760
        if picking:   # plegadas mientras eliges (se recuerda aparte): abiertas empujaban las recomendaciones fuera de la pantalla, vista en una partida real
            ui.lbl(c, "", 2, "dim").pack()
            ui.fold(c, "Campeones y parejas", lambda p: self.lists(ui, p, cols, side, wrap, banned, cname), "", "duo_lists_pick", False, padx=0)
        elif side:
            self.lists(ui, c, cols, True, wrap, banned, cname)
        else:   # en estrecho las listas son altas y empujan las recomendaciones: se pueden plegar (se recuerda)
            ui.lbl(c, "", 2, "dim").pack()
            ui.fold(c, "Campeones y parejas", lambda p: self.lists(ui, p, cols, False, wrap, banned, cname), "", "duo_lists", True, padx=0)

    @staticmethod
    def lists(ui, parent, cols, side, wrap, banned, cname):
        grid = ui.frame(parent)
        grid.pack(fill="x", pady=(12, 0))
        for n, (title, rows) in enumerate(cols):
            col = ui.frame(grid)
            if side:
                col.grid(row=0, column=n, sticky="nw", padx=(0, 16))
                grid.columnconfigure(n, weight=1, uniform="duo")
            else:
                col.pack(fill="x", pady=(0, 8))
            ui.lbl(col, title, 10, "dim", True, anchor="w", justify="left", wraplength=max(180, wrap // (len(cols) if side else 1))).pack(anchor="w", pady=(0, 4))
            for champs_, w, g in rows:
                row = ui.frame(col)
                row.pack(anchor="w", pady=2)
                for cid in champs_:
                    ui.champ(row, cid, 28, False).pack(side="left", padx=(0, 4))
                label = " + ".join(cname(x) for x in champs_)
                out = len(champs_) == 1 and champs_[0] in banned
                ui.lbl(row, f" {label}" + ("  (baneado)" if out else ""), 10, "dim" if out else "fg").pack(side="left")
                ui.lbl(row, f"   {w} de {g}", 10, "good" if w * 2 > g else "bad" if w * 2 < g else "dim", True).pack(side="left")
