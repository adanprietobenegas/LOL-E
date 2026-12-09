"""Selección: «Mejores contra tus rivales» (los que más le ganan a cada rival según Lolalytics) y los campeones baneados.
"""
import tkinter as tk
import customtkinter as ctk
import lol_advisor as core
import asesor
import nucleo
import recurso
import matchups
from ui_kit import PAL
from ui_recs import Recs
from ui_section import Section


class CounterPicks(Section):
    """«Mejores contra tus rivales»: para tu rival de línea (y, abajo, para el resto de rivales ya elegidos) los campeones que más le ganan según Lolalytics,
    con las partidas de cada cruce. Va aparte de la afinidad (que mezcla tu historial, tu equipo y el parche): aquí solo cuenta el enfrentamiento.
    Solo se fía de cruces con muestra suficiente (MIN partidas); si no hay tres, baja el listón y lo dice."""
    MIN, FALLBACK = 200, 50
    LANE_OF = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "UTILITY": "support", "SUPPORT": "support"}

    def targets(self, ctx):
        r, champs = ctx["r"], self.ui.champs
        out = []
        lane = matchups.LANES.get(r.get("role") or "")
        if r.get("lane_opp") and lane:
            out.append((r["lane_opp"], lane, True))
        md = asesor.META.get("data")
        for cid in r["enemies"]:
            if cid == r.get("lane_opp") or cid not in champs:
                continue
            pos = (champs[cid].get("pos") or [])
            shares = core.metamod.lane_shares(md, cid) if md else {}
            if shares:   # la línea donde más se juega este parche
                ln = self.LANE_OF.get(max(shares, key=shares.get))
            else:   # sin meta: solo si el campeón tiene una única posición (el orden de `pos` es alfabético, no de uso)
                ln = self.LANE_OF.get(pos[0]) if len(pos) == 1 else None
            if ln and not any(t[0] == cid for t in out):
                out.append((cid, ln, "cand" if (lane and ln == lane and not r.get("lane_opp")) else False))
        return out

    def key(self, ctx):
        if ctx["r"]["mode"]["kind"] != "sr":
            return ("no",)
        t = self.targets(ctx)
        return (tuple(t), tuple(str(Recs.COUNTERS.get((c, ln)))[:14] for c, ln, _ in t), self.ui.conf["compact"], len((ctx.get("info") or {}).get("owned") or ()), ctx["width"] // 150, self.shown(ctx))

    def shown(self, ctx):
        """Qué campeones se van a enseñar en cada fila (ya sin baneados ni elegidos): la tarjeta solo se repinta si esto cambia, no con cada marca de un aliado o un ban que no la toca."""
        r = ctx["r"]
        gone = set(r["bans"]) | set(r["allies"]) | set(r["enemies"])
        owned = set((ctx.get("info") or {}).get("owned") or [])
        out = []
        for cid, lane, mine in self.targets(ctx):
            st = Recs.COUNTERS.get((cid, lane))
            if not isinstance(st, list):
                out.append(None)
                continue
            st = [x for x in st if x["cid"] not in gone]
            good = [x for x in st if x["games"] >= self.MIN]
            low = len(good) < 3
            rows = (good if not low else [x for x in st if x["games"] >= self.FALLBACK])[:5 if mine else 3]
            best = next((x for x in (good if not low else st) if x["cid"] in owned), None) if owned and mine else None
            out.append((tuple(x["cid"] for x in rows), best["cid"] if best else 0, low))
        return tuple(out)

    def fetch(self, cid, lane):
        ui = self.ui
        return recurso.cargar(Recs.COUNTERS, (cid, lane), lambda: matchups.best_against(ui.champs, cid, lane, nucleo.CACHE, min_games=50),
                              aviso=lambda: ui.notify("recs_data"), reintento=90, repintar=True)   # el error se borra y se avisa solo (la selección no se repinta por sí sola)

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        if r["mode"]["kind"] != "sr":
            return
        tg = self.targets(ctx)
        if not tg:
            return
        owned = set((ctx.get("info") or {}).get("owned") or [])
        if ui.conf["compact"]:
            return self.build_compact(ctx, tg, owned)
        c = ui.card(self.box)
        head = ui.frame(c)
        head.pack(fill="x", pady=(0, 8))
        ctk.CTkFrame(head, width=3, height=14, corner_radius=2, fg_color=ui.acc).pack(side="left", padx=(0, 8))
        ui.lbl(head, "MEJORES CAMPEONES CONTRA TUS RIVALES", 10, "fg", True).pack(side="left")
        ui.reg("sel.contra_rivales", head)
        ui.lbl(c, "Solo cuenta el enfrentamiento (Lolalytics, todos los jugadores): no usa tu historial ni tu equipo, a diferencia de la afinidad.", 10, "dim",
               anchor="w", justify="left", wraplength=max(260, ctx["width"] - 110)).pack(anchor="w", pady=(0, 8))
        cols = 2 if ctx["width"] < 620 else 3 if ctx["width"] < 980 else 5
        for cid, lane, mine in tg:
            ln = matchups.LANE_NAMES.get(lane, lane)
            row = ui.frame(c)
            row.pack(fill="x", pady=(8, 2))
            ui.champ(row, cid, 28, False, "#ff5a5f").pack(side="left", padx=(0, 8))
            ui.lbl(row, ("Posible rival de línea: " if mine == "cand" else "Tu rival de línea: " if mine else "") + nucleo.name(cid, ui.champs), 12, "fg", True).pack(side="left")
            how = ("" if not r.get("lane_opp_guess") or ui.opp_now() else " · probable") if mine is True else "" if mine == "cand" else " · según su línea habitual"
            ui.lbl(row, f"   {ln.lower()}" + how, 10, "dim").pack(side="left")
            st = self.fetch(cid, lane)
            if st == "cargando":
                ui.lbl(c, "Cargando…", 10, "dim", anchor="w").pack(anchor="w")
                continue
            if isinstance(st, tuple):
                ui.lbl(c, "Ahora mismo no hay datos de este enfrentamiento (Lolalytics no responde o aún no los tiene). Se reintenta solo.", 10, "dim", anchor="w", justify="left",
                       wraplength=max(260, ctx["width"] - 110)).pack(anchor="w")
                continue
            n = 5 if mine else 3
            gone = set(r["bans"]) | set(r["allies"]) | set(r["enemies"])   # baneados o ya elegidos: no se pueden coger
            st = [x for x in st if x["cid"] not in gone]
            good = [x for x in st if x["games"] >= self.MIN]
            low = len(good) < 3
            rows = (good if not low else [x for x in st if x["games"] >= self.FALLBACK])[:n]
            if not rows:
                ui.lbl(c, "Ningún campeón tiene partidas suficientes contra él en este parche.", 10, "dim", anchor="w").pack(anchor="w")
                continue
            grid = tk.Frame(c, bg=ui.bg(c))
            grid.pack(fill="x")
            for k in range(cols):
                grid.columnconfigure(k, weight=1, uniform="cp")
            card, fg, dim = ui.hexm(PAL["card2"]), ui.hexm(PAL["fg"]), ui.hexm(PAL["dim"])
            for i, x in enumerate(rows):
                cell = tk.Frame(grid, bg=card)
                cell.grid(row=i // cols, column=i % cols, sticky="ew", padx=4, pady=4)
                ph = ui.champ_photo(x["cid"], 34)
                ic = tk.Label(cell, image=ph, bd=0, bg=card) if ph is not None else tk.Frame(cell, width=34, height=34, bg=ui.hexm(PAL["card"]))
                ic.image = ph
                ic.pack(side="left", padx=(8, 8), pady=8)
                mid = tk.Frame(cell, bg=card)
                mid.pack(side="left", fill="x", expand=True)
                tk.Label(mid, text=f"{i + 1}. {nucleo.name(x['cid'], ui.champs)}", font=ui.tkf(11, True, False), fg=fg, bg=card, anchor="w").pack(anchor="w")
                tk.Label(mid, text=f"{x['games']:,} partidas".replace(",", ".") + ("  ·  lo tienes" if x["cid"] in owned else ""), font=ui.tkf(9, False, False),
                         fg=dim, bg=card, anchor="w").pack(anchor="w")
                tk.Label(cell, text=f"{x['wr']:.1f} %".replace(".", ","), font=ui.tkf(13, True, True), fg=ui.hexm(PAL[matchups.tono(x["wr"], x["games"])]),
                         bg=card).pack(side="right", padx=12)
            mine_best = next((x for x in (good if not low else st) if x["cid"] in owned), None) if owned and mine else None
            if mine_best and mine_best["cid"] not in [x["cid"] for x in rows]:
                wr_txt, g_txt = f"{mine_best['wr']:.1f}".replace(".", ","), f"{mine_best['games']:,}".replace(",", ".")
                ui.lbl(c, f"El mejor que tienes: {nucleo.name(mine_best['cid'], ui.champs)} ({wr_txt} % en {g_txt} partidas)", 10, "info", anchor="w").pack(anchor="w", pady=(2, 0))
            if low:
                ui.lbl(c, f"Pocas partidas con cada cruce (mínimo {self.FALLBACK}): tómalo como orientativo.", 9, "warn", anchor="w").pack(anchor="w")


    def build_compact(self, ctx, tg, owned):
        """Lo mismo en el modo compacto: por cada rival que puede ser el tuyo de línea, una fila con los cinco campeones que mejor le van contra él
        (icono, % de victorias y una marca si lo tienes). Lo más a la vista posible para elegir de un vistazo."""
        ui, r = self.ui, ctx["r"]
        if not any(t[2] for t in tg):   # ningún rival que pueda ser el tuyo de línea: una tarjeta vacía no sirve
            return
        gone = set(r["bans"]) | set(r["allies"]) | set(r["enemies"])
        c = ui.card(self.box)
        head = ui.frame(c)
        head.pack(fill="x", pady=(0, 4))
        ctk.CTkFrame(head, width=3, height=14, corner_radius=2, fg_color=ui.acc).pack(side="left", padx=(0, 8))
        ui.lbl(head, "MEJORES CONTRA TU RIVAL DE LÍNEA", 10, "fg", True).pack(side="left")
        ui.reg("sel.contra_rivales", head)
        for cid, lane, mine in tg:
            if not mine:   # en compacto solo quien puede ser tu rival de línea: la lista larga de los demás está en el modo normal
                continue
            row = ui.frame(c)
            row.pack(fill="x", pady=(8, 2))
            ui.champ(row, cid, 26, False, "#ff5a5f").pack(side="left", padx=(0, 8))
            tag = "posible rival" if mine == "cand" else ("probable" if r.get("lane_opp_guess") and not ui.opp_now() else "rival de línea")
            ui.lbl(row, nucleo.name(cid, ui.champs), 12, "fg", True).pack(side="left")
            ui.lbl(row, f"   {tag}", 10, "dim").pack(side="left")
            st = self.fetch(cid, lane)
            if st == "cargando" or isinstance(st, tuple):
                ui.lbl(row, "   " + ("cargando…" if st == "cargando" else "sin datos ahora"), 10, "dim").pack(side="left")
                continue
            st = [x for x in st if x["cid"] not in gone]
            good = [x for x in st if x["games"] >= self.MIN]
            low = len(good) < 3
            rows = (good if not low else [x for x in st if x["games"] >= self.FALLBACK])[:5]
            if not rows:
                ui.lbl(row, "   sin partidas suficientes", 10, "dim").pack(side="left")
                continue
            line = ui.frame(c)
            line.pack(anchor="w")
            for x in rows:
                cell = ui.frame(line)
                cell.pack(side="left", padx=(0, 12))
                ui.champ(cell, x["cid"], 34, False, ui.hexm(PAL["good"] if x["cid"] in owned else PAL["edge"])).pack()
                ui.lbl(cell, nucleo.name(x["cid"], ui.champs)[:9], 10, "dim").pack()
                ui.lbl(cell, f"{x['wr']:.1f} %".replace(".", ","), 11, matchups.tono(x["wr"], x["games"]), True).pack()
                ui.tip(cell, f"{nucleo.name(x['cid'], ui.champs)} gana el {x['wr']:.1f} % contra {nucleo.name(cid, ui.champs)} ({x['games']:,} partidas)".replace(",", ".")
                       + ("\nLo tienes" if x["cid"] in owned else ""))
            note = "borde verde: lo tienes" if owned else ""
            if low:
                note = (note + " · " if note else "") + f"pocas partidas por cruce (mín. {self.FALLBACK}): orientativo"
            if note:
                ui.lbl(c, note, 9, "warn" if low else "dim", anchor="w").pack(anchor="w", pady=(2, 0))


class BansRow(Section):
    def key(self, ctx):
        return (tuple(ctx["r"]["bans"]), self.ui.conf["show_bans"], self.ui.conf["compact"])

    def build(self, ctx):
        ui, r = self.ui, ctx["r"]
        if ui.conf["compact"] or not ui.conf["show_bans"] or not r["bans"]:
            return
        ui.fold(self.box, "Campeones baneados", lambda c: self.fill(c, ctx), f"{len(r['bans'])} {'baneado' if len(r['bans']) == 1 else 'baneados'}", "sel_bans", False)

    def fill(self, c, ctx):
        ui, r = self.ui, ctx["r"]
        row = ui.frame(c)
        row.pack(anchor="w")
        for cid in r["bans"]:
            ui.champ(row, cid, 34, False, "#ff5a5f").pack(side="left", padx=4)
