"""Aleatorizador en Inicio: sortea campeón, runas, hechizos, objetos y habilidades (ver `randomizer.py`).

Solo propone: tú eliges el campeón en el cliente, y las runas y los objetos solo se envían si pulsas el botón. El campeón puede sortearse de entre
los que tienes y los de una línea (según la meta del parche); si ya tienes uno, se sortea solo lo demás.
"""
import time

import customtkinter as ctk

import itemset
import asesor
import nucleo
import meta as metamod
import randomizer
import runesend
from ui_build import _chain, rune_icons
from ui_kit import PAL
from ui_sections import Section
from ui_controles import small_btn
from ui_matchup import CLASSES

CLASES_ES = {v: k for k, v in CLASSES.items() if v}   # Marksman → Tirador
PARTS = [("champion", "Campeón"), ("runes", "Runas"), ("spells", "Hechizos"), ("items", "Objetos"), ("skills", "Habilidades")]
LANE_SEG = ["Cualquiera", "Superior", "Jungla", "Central", "Tirador", "Apoyo"]
LANE_OF = {"Superior": "TOP", "Jungla": "JUNGLE", "Central": "MIDDLE", "Tirador": "BOTTOM", "Apoyo": "SUPPORT"}
KIND_SEG = ["Del campeón", "AP", "AD", "Tanque"]


class RandomCard(Section):
    """«Sorteo»: opciones arriba, el resultado debajo. El estado (qué sortear y lo último que salió) vive en la sección, no en los widgets."""

    def __init__(self, ui, parent, gui=None):
        super().__init__(ui, parent)
        self.gui = gui
        saved = (ui.conf.get("rand_opts") or {}) if hasattr(ui, "conf") else {}
        self.opts = {k: bool(saved.get(k, True)) for k, _ in PARTS}
        self.opts["owned_only"] = bool(saved.get("owned_only", True))
        self.lane, self.kind = saved.get("lane", "Cualquiera"), saved.get("kind", "Del campeón")
        self.open = bool(saved.get("open", False))
        self.result, self.cid, self.rev, self.msg = None, None, 0, ""
        self.ctx = None

    # ---- estado ----
    def key(self, ctx):
        self.ctx = ctx
        cid = self.cid
        return (self.rev, self.open, bool(cid and self.ui.icon(cid, 48, self.ui.hexm(self.ui.acc))))   # al llegar el icono que faltaba, la tarjeta se repinta

    def save(self):
        try:
            self.ui.conf["rand_opts"] = {**{k: v for k, v in self.opts.items()}, "lane": self.lane, "kind": self.kind, "open": self.open}
            nucleo.save_conf(self.ui.conf)
        except Exception:
            nucleo.log_exc("Guardar las opciones del aleatorizador")

    def changed(self):
        self.rev += 1
        self.save()
        if self.ctx is not None:
            self.refresh(self.ctx, True)

    def pool(self):
        """Ids de los campeones que se juegan en la línea elegida (según la meta), o None si es «Cualquiera» o no hay datos."""
        role = LANE_OF.get(self.lane)
        rows = ((asesor.META.get("data") or {}).get("lanes") or {}).get(metamod.LANES.get(role, ""), {}) if role else {}
        return {cid for cid, v in rows.items() if (v.get("pr") or 0) >= 1.0} or None

    def roll(self):
        ui, ctx = self.ui, self.ctx or {}
        owned = set((ctx.get("info") or {}).get("owned") or [])
        kind = None if self.kind == "Del campeón" else self.kind
        opts = {**self.opts, "lane": LANE_OF.get(self.lane), "kind": kind, "keep_flash": True}
        slots = (ui.runedata or {}).get("slots")
        picked = {"champs": ui.champs, "items": ui.items or {}, "slots": slots, "owned": owned or None, "pool": self.pool(), "cid": self.cid}
        self.result = randomizer.roll(opts, picked, time.time_ns())
        self.cid = self.result.get("champion") or self.cid
        self.msg = ""
        self.changed()

    # ---- pantalla ----
    def build(self, ctx):
        ui = self.ui
        card = ui.card(self.box, "Aleatorizador")
        head = ui.frame(card)
        head.pack(fill="x")
        ui.lbl(head, "Sortea campeón, runas, hechizos, objetos y habilidades para una partida distinta.", 10, "dim", anchor="w").pack(side="left")
        tog = ui.lbl(head, "Ocultar ▴" if self.open else "Opciones ▾", 10, "info", True)
        tog.pack(side="right")
        ui.clickable(tog, self.toggle_open)
        if self.open:
            self.options(card)
        bar = ui.frame(card)
        bar.pack(fill="x", pady=(8, 0))
        b = ctk.CTkButton(bar, text="Sortear" if not self.result else "Sortear otra vez", height=30, width=140, corner_radius=8, font=ui.font(11, True),
                          fg_color=ui.acc, text_color=PAL["bg"], hover_color=ui.acc, command=self.roll)
        b.pack(side="left")
        if self.result:
            self.show(card)

    def toggle_open(self):
        self.open = not self.open
        self.changed()

    def options(self, card):
        ui = self.ui
        grid = ui.frame(card)
        grid.pack(fill="x", pady=(8, 0))
        for n, (k, label) in enumerate(PARTS + [("owned_only", "Solo los que tengo")]):
            var = ctk.BooleanVar(value=self.opts[k])

            def cb(k=k, var=var):
                self.opts[k] = bool(var.get())
                self.save()
            ctk.CTkSwitch(grid, text=label, variable=var, font=ui.font(10), progress_color=ui.acc, command=cb).grid(row=n // 3, column=n % 3, sticky="w", padx=(0, 16), pady=2)
        for title, values, cur, attr in (("Línea", LANE_SEG, self.lane, "lane"), ("Objetos de tipo", KIND_SEG, self.kind, "kind")):
            row = ui.frame(card)
            row.pack(fill="x", pady=(8, 0))
            ui.lbl(row, title.upper(), 10, "dim", True, anchor="w").pack(anchor="w")

            def pick(v, attr=attr):
                setattr(self, attr, v)
                self.save()
            seg = ui.seg(row, values, cur, pick, height=26)
            seg.configure(font=ui.font(10))
            seg.pack(anchor="w", fill="x")
            seg.set(cur)

    def show(self, card):
        ui, r = self.ui, self.result
        champs = ui.champs
        body = ui.frame(card)
        body.pack(fill="x", pady=(12, 0))
        cid = self.cid
        if r.get("champion"):
            row = ui.frame(body)
            row.pack(anchor="w")
            ui.champ(row, cid, 48, False, ui.hexm(ui.acc)).pack(side="left", padx=(0, 12))
            txt = ui.frame(row)
            txt.pack(side="left")
            ui.lbl(txt, champs[cid]["name"], 16, "fg", True, True).pack(anchor="w")
            ui.lbl(txt, ", ".join(CLASES_ES.get(t, t) for t in champs[cid].get("tags") or []), 10, "dim").pack(anchor="w")
        elif self.opts["champion"] and not cid:
            ui.lbl(body, "No hay ningún campeón con esos filtros: prueba con otra línea o sin «Solo los que tengo».", 10, "warn").pack(anchor="w")
        if r.get("spells"):
            line = ui.frame(body)
            line.pack(anchor="w", pady=(8, 0))
            ui.lbl(line, "HECHIZOS", 10, "dim", True, width=96, anchor="w").pack(side="left")
            for sid in r["spells"]:
                img = ui.spell_icon(sid, 30)
                (ctk.CTkLabel(line, image=img, text="") if img is not None else ui.lbl(line, randomizer.SPELLS.get(sid, str(sid)), 10, "fg")).pack(side="left", padx=2)
            ui.lbl(line, "  " + " + ".join(randomizer.SPELLS.get(s, str(s)) for s in r["spells"]), 10, "fg").pack(side="left")
        if r.get("skills"):
            line = ui.frame(body)
            line.pack(anchor="w", pady=(8, 0))
            ui.lbl(line, "HABILIDADES", 10, "dim", True, width=96, anchor="w").pack(side="left")
            ui.lbl(line, " › ".join(r["skills"]) + "   (la R siempre que puedas)", 11, "fg", True).pack(side="left")
        if r.get("runes"):
            ui.lbl(body, "RUNAS", 10, "dim", True, anchor="w").pack(anchor="w", pady=(8, 2))
            rn = r["runes"]
            rune_icons(ui, body, rn, ui.runedata or {}, 480)
        if r.get("build"):
            b = r["build"]
            ui.lbl(body, "OBJETOS" + (f" · tipo {b['kind']}" if b.get("kind") else ""), 10, "dim", True, anchor="w").pack(anchor="w", pady=(8, 2))
            line = ui.frame(body)
            line.pack(anchor="w")
            _chain(ui, line, ([b["boots"]] if b.get("boots") else []) + list(b["items"]))
        if cid and (r.get("runes") or r.get("build")):
            self.send_row(body, cid, r)
        ui.lbl(body, "Es solo una propuesta al azar: no mira la partida ni el meta. Elige tú el campeón en el cliente.", 10, "dim", anchor="w").pack(anchor="w", pady=(8, 0))

    def send_row(self, body, cid, r):
        ui = self.ui
        row = ui.frame(body)
        row.pack(anchor="w", pady=(8, 0))
        status = ui.lbl(row, self.msg, 10, "dim")
        res = {}

        def poll():
            if res.get("state") == "sending":
                status.after(500, poll)
            else:
                self.msg = "Enviado a tu cliente." if res.get("ok") else (res.get("msg") or "No se pudo enviar.")
                if status.winfo_exists():
                    status.configure(text=self.msg)

        def send_runes():
            runesend.send_async(ui.conf, ui.champs[cid]["name"] + " · aleatorio", r["runes"], ui.runedata or {}, res)
            poll()

        def send_items():
            b = r["build"]
            blocks = [("Aleatorio", tuple(([b["boots"]] if b.get("boots") else []) + list(b["items"])))]
            itemset.send_async(ui.conf, f"{itemset.PREFIX}{cid}-azar", f"LOL-E · {ui.champs[cid]['name']} · Aleatorio", cid, blocks, res,
                               ui.champs[cid].get("icon"))
            poll()
        if r.get("runes"):
            small_btn(ui, row, "Enviar runas", send_runes, 110).pack(side="left", padx=(0, 8))
        if r.get("build"):
            small_btn(ui, row, "Enviar objetos", send_items, 120).pack(side="left", padx=(0, 8))
        status.pack(side="left")
