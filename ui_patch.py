"""Pantalla «Parche»: las notas oficiales de Riot (en español, tal cual) y cómo se está moviendo el juego con ese parche.

Es una pantalla de LECTURA: nada que configurar, solo elegir parche, una pestaña (Notas / Estadísticas) y unos filtros de búsqueda sobre los datos DE ESE PARCHE.
Los datos salen de parche.py (notas) y parche_stats.py (estadísticas); aquí solo se dibujan. Todo se descarga en segundo plano y avisa con el evento «parche».

Diseño: una cabecera con el banner oficial del parche, fichas con una franja de color según el veredicto (mejora / debilitación / mixto / novedad), cambios «antes → después»
con el número nuevo resaltado, y tarjetas de estadísticas con la muestra siempre a la vista. Sin degradados ni adornos: lo que importa es el contenido.
"""
import datetime
import os
import threading
import time
import tkinter as tk
from collections import Counter

import customtkinter as ctk
from PIL import Image, ImageTk

import history
import nucleo
import meta as metamod
import parche
import parche_stats
import recurso
from ui_kit import PAL, ON_FILL, flow
from ui_patch_estadisticas import EstadisticasDelParche, VERDICT
from ui_patch_entradas import EntradasDelParche, norm

MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
VERDICT_FILTERS = [("all", "Todos"), ("buff", "Mejoras"), ("nerf", "Debilitaciones"), ("mixed", "Mixtos"), ("new", "Novedades")]
SECTION_LABEL = {"champions": "Campeones", "items": "Objetos", "aram": "ARAM", "arena": "Arena", "classic": "Classic", "bugs": "Errores", "other": "Otros cambios"}
CHUNK = 10


def es_date(iso):
    try:
        d = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().date()
    except Exception:
        return ""
    ago = (datetime.date.today() - d).days
    when = "hoy" if ago == 0 else "ayer" if ago == 1 else f"hace {ago} días" if ago < 60 else ""
    return f"{d.day} de {MONTHS[d.month - 1]} de {d.year}" + (f" · {when}" if when else "")


class PatchView(EntradasDelParche, EstadisticasDelParche):
    def __init__(self, ui, parent, gui):
        self.ui, self.gui = ui, gui
        self.box = ui.frame(parent)
        self.sig = None
        self.versions, self.sel, self.tab = [], None, "Notas"
        self.notes, self.stats = {}, {}            # versión -> datos | "cargando" | ("error", texto, momento)
        self.sec, self.verdict, self.query, self.only_mine = "all", "all", "", False
        self.lane = "all"
        self.limits = {}
        self.content = None
        self.width = 900
        self.banner = {}
        self._tok = 0
        self._qjob = None
        self._mine = None
        self._hist = []
        self._mine_src = ""
        self.focus = ""
        self._list_try = 0
        self._retry_job = None
        self.entries_host = self.stats_host = None
        self._item_idx = None
        self._aug_idx = None
        self._wraps = []
        self.pills = {}

    # ------------------------------------------------------------ datos en segundo plano
    def start(self):
        """Pide la lista de versiones (una vez por visita) y, con ella, las notas de la última."""
        if getattr(self, "_listing", False):
            return
        self._listing = True
        self._list_try = time.time()

        def go():
            try:
                vs = parche.versions(nucleo.CACHE)
                if vs:
                    self.versions = vs
            except Exception:
                nucleo.log_exc("Lista de parches")
            finally:
                self._listing = False
                self.ui.notify("parche")
        threading.Thread(target=go, daemon=True).start()

    def want_notes(self, v):
        latest = self.versions[0] if self.versions else None
        return recurso.cargar(self.notes, v, lambda: parche.load(nucleo.CACHE, v, latest=latest), aviso=lambda: self.ui.notify("parche"), reintento=60)

    def tier(self):
        info = (self.gui.ctx.get("info") or {})
        return metamod.tier_for((((info.get("profile") or {}).get("solo") or {}).get("key")))

    def want_stats(self, v):
        key = (v, self.tier())
        latest = self.versions[0] if self.versions else None
        tier = key[1]
        vs = list(self.versions)

        def pedir():
            try:
                cur = parche_stats.snapshot(nucleo.CACHE, v, tier, current=(v == latest))
                pv = vs[vs.index(v) + 1] if v in vs and vs.index(v) + 1 < len(vs) else parche_stats.prev_version(v)   # el anterior real (27.1 -> 26.24)
                prev = parche_stats.snapshot(nucleo.CACHE, pv, tier) if pv else None
                ref = None
                if not cur and prev:   # el parche aún no tiene partidas: de referencia, las del anterior (comparadas con el de antes)
                    ref, cur = pv, prev
                    pv = vs[vs.index(ref) + 1] if ref in vs and vs.index(ref) + 1 < len(vs) else parche_stats.prev_version(ref)
                    prev = parche_stats.snapshot(nucleo.CACHE, pv, tier) if pv else None
            except Exception:
                nucleo.log_exc("Estadísticas del parche")
                raise
            return {"cur": cur, "prev": prev, "pv": pv, "ref": ref, "at": time.time()}
        # sin datos del parche, se mira de nuevo a los 10 min; con ellos, a las 4 h
        return recurso.cargar(self.stats, key, pedir, aviso=lambda: self.ui.notify("parche"), reintento=120,
                              caduca=lambda st: time.time() - st.get("at", 0) > (600 if not st["cur"] or st.get("ref") else 4 * 3600))

    def retry_later(self, ms):
        """Vuelve a pintar la pantalla pasado un rato (para reintentar lo que falló); un solo aviso pendiente a la vez."""
        if self._retry_job is None:
            def go():
                self._retry_job = None
                self.data_changed()
            self._retry_job = self.ui.root.after(ms, go)

    def data_changed(self):
        self.sig = None
        if self.gui.view == "patch":
            self.refresh(self.gui.make_ctx(), True)

    # ------------------------------------------------------------ utilidades de dibujo
    def hexm(self, k):
        return self.ui.hexm(PAL[k]) if isinstance(k, str) and k in PAL else self.ui.hexm(k)

    def pill(self, parent, text, active, cb, color=None, key=None):
        ui = self.ui
        fg_on, fg_off = self.hexm(ON_FILL) if isinstance(ON_FILL, (str, tuple, list)) else "#101010", self.hexm("fg")
        lab = tk.Label(parent, text=f"  {text}  ", font=ui.tkf(10, active, False), cursor="hand2", bd=0, padx=2, pady=4,
                       bg=self.hexm(color or ui.acc) if active else self.hexm("well"), fg=fg_on if active else fg_off)
        hover = self.hexm("border")
        base = lambda: self.hexm(color or ui.acc) if lab._on else self.hexm("well")
        lab._on = active
        lab.bind("<Enter>", lambda e: lab.configure(bg=hover) if not lab._on else None)
        lab.bind("<Leave>", lambda e: lab.configure(bg=base()))
        lab.bind("<Button-1>", lambda e: cb())
        return lab

    def pill_row(self, parent, items, current, cb, name, reserve=150):
        """Fila de pastillas; al elegir una se repintan en sitio (sin reconstruir la pantalla)."""
        row = self.ui.frame(parent)
        labs = {}

        def paint(cur):
            for k, lab in labs.items():
                on = k == cur
                lab._on = on
                lab.configure(bg=self.hexm(self.ui.acc) if on else self.hexm("well"), fg=self.hexm(ON_FILL) if on else self.hexm("fg"), font=self.ui.tkf(10, on, False))

        def pick(k):
            paint(k)
            cb(k)
        if self.width < 760:   # en estrecho van en las filas que hagan falta según lo que mide cada una (en rejilla, la más larga dejaba huecos)
            font, sx = self.ui.tkf(10, False, False), self.ui.scale_px()
            lines = flow([font.measure(f"  {text}  ") / sx + 6 for _k, text in items], max(240, self.width - 110), 5)
        else:
            lines = [list(range(len(items)))]
        for idx in lines:
            line = self.ui.frame(row)
            line.pack(anchor="w")
            for i in idx:
                k, text = items[i]
                lab = self.pill(line, text, k == current, lambda k=k: pick(k))
                lab.pack(side="left", padx=(0, 4), pady=2)
                labs[k] = lab
        self.pills[name] = paint
        return row

    def label(self, parent, text, size=11, color="fg", bold=False, wrap=0, **kw):
        return self.ui.lbl(parent, text, size, color, bold, anchor=kw.pop("anchor", "w"), justify=kw.pop("justify", "left"), wraplength=wrap, **kw)

    def mine(self):
        """Campeones del jugador: los que ha jugado al menos 2 veces en el historial guardado y, si no hay historial, los que tiene."""
        if self._mine:
            return self._mine
        s = set()
        try:
            hist = [e for e in history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE)) if not e.get("rm")]
            self._hist = hist
            n = Counter(e.get("c") for e in hist)
            s = {c for c, k in n.items() if c and k >= 2}
        except Exception:
            pass
        self._mine_src = "hist" if s else ""
        if not s:
            s = set((self.gui.ctx.get("info") or {}).get("owned") or [])
            self._mine_src = "owned" if s else ""
        if s:   # un conjunto vacío no se recuerda: la información del cliente puede llegar después
            self._mine = s
        return s

    def before_after(self, cid, iso):
        """Tus partidas con `cid` antes y desde la fecha del parche: (victorias, partidas) de cada tramo. Muestra pequeña: la pantalla lo dice."""
        try:
            cut = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000
        except Exception:
            return None
        a = [e for e in self._hist if e.get("c") == cid and e.get("t", 0) < cut]
        b = [e for e in self._hist if e.get("c") == cid and e.get("t", 0) >= cut]
        if not a and not b:
            return None
        return (sum(1 for e in a if e.get("w")), len(a)), (sum(1 for e in b if e.get("w")), len(b))

    def played(self):
        """Los campeones que de verdad has jugado (del historial). Vacío si solo se sabe cuáles tienes: entonces no se marca nada como «tuyo»."""
        s = self.mine()
        return s if self._mine_src == "hist" else set()

    def touched_mine(self, d):
        """Nombres de los campeones que de verdad has jugado y que tocan las notas `d` (solo la sección Campeones, sin novedades de Classic). Para el aviso de parche nuevo."""
        mine = self.played()
        out = []
        for s in (d or {}).get("sections", []):
            if s.get("kind") != "champions":
                continue
            for g in s.get("groups", []):
                for e in g.get("entries", []):
                    if e.get("kind") == "champion" and self.champ_id(e) in mine and e["name"] not in out:
                        out.append(e["name"])
        return out

    def champ_id(self, entry):
        idx = getattr(self, "_cidx", None)
        if idx is None or len(idx) < 5:
            idx = self._cidx = parche_stats.champion_index(self.ui.champs)
        return idx.get(norm(parche.champion_slug(entry))) or idx.get(norm(entry.get("name")))

    def item_id(self, name):
        if self._item_idx is None or len(self._item_idx) < 5:
            idx = {}
            for iid, it in sorted((self.ui.items or {}).items()):
                if iid < 10000:
                    idx.setdefault(norm(it.get("n")), iid)
            self._item_idx = idx
        return self._item_idx.get(norm(name))

    def augment_photo(self, name, size):
        """Icono de un aumento de ARAM: Caos si ya está en la caché (los baja el propio cliente de LoL al abrir su pantalla); si no, la insignia."""
        try:
            import augments
            if not self._aug_idx:
                self._aug_idx = {norm(v.get("n")): k for k, v in augments.catalog().items()}
            aid = self._aug_idx.get(norm(name))
            pth = augments.icon_path(aid) if aid else None
            if not pth:
                return None
            return self.ui._photo(("aug", aid), Image.open(pth).convert("RGBA"), size)
        except Exception:
            return None

    def icon_for(self, parent, entry, size=40):
        """Retrato del campeón, icono del objeto, o una insignia con la inicial; todo en un cuadrado del mismo tamaño."""
        ui = self.ui
        ph = None
        if entry["kind"] == "champion":
            cid = self.champ_id(entry)
            ph = ui.champ_photo(cid, size) if cid else None
        elif entry["kind"] == "item":
            iid = self.item_id(entry["name"])
            ph = ui.item_photo(iid, size) if iid else None
        elif entry["kind"] == "augment":
            ph = self.augment_photo(entry["name"], size)
        if ph is not None:
            lab = tk.Label(parent, image=ph, bd=0, bg=ui.bg(parent))
            lab.image = ph
            return lab
        glyph = {"augment": "✦", "item": "◈", "rune": "◉", "champion": (entry["name"] or "?")[:1].upper()}.get(entry["kind"], (entry["name"] or "?")[:1].upper())
        px = int(size * ui.scale_px())
        f = tk.Frame(parent, width=px, height=px, bg=self.hexm("well"))
        f.pack_propagate(False)
        tk.Label(f, text=glyph, font=ui.tkf(int(max(12, size // 2.4)), True, False), fg=self.hexm("dim"), bg=self.hexm("well")).pack(expand=True)
        return f

    # ------------------------------------------------------------ pantalla
    def refresh(self, ctx, force=False):
        ui = self.ui
        self.width = ctx["width"]
        if not self.versions and not getattr(self, "_listing", False) and time.time() - self._list_try > 60:   # sin red: se reintenta como mucho una vez por minuto
            self.start()
        sig = (ui.epoch, int(self.width // 90), self.sel, self.tab, tuple(self.versions[:3]), len(self.notes), len(self.stats))
        if sig == self.sig and not force:
            return
        self.sig = sig
        self._tok += 1
        self.cancel_query()
        self.pills = {}
        ui.clear(self.box)
        outer = ui.frame(self.box)
        outer.pack(fill="x", padx=0)
        self.header(outer)
        self.content = ui.frame(outer)
        self.content.pack(fill="x")
        self.fill_content()

    def current(self):
        if self.sel and (not self.versions or self.sel in self.versions):
            return self.sel
        return self.versions[0] if self.versions else None

    def header(self, host):
        ui = self.ui
        v = self.current()
        card = ui.card(host)
        data = self.notes.get(v) if v else None
        data = data if isinstance(data, dict) else None
        top = ui.frame(card)
        top.pack(fill="x")
        if data and data.get("banner") and self.tab == "Notas":
            lab = tk.Label(top, bd=0, bg=ui.bg(top))
            lab.pack(fill="x", pady=(0, 12))
            lab._bw = 0

            def fit(e, lab=lab, url=data["banner"], v=v):
                if abs(e.width - lab._bw) > 6 and e.width > 100:   # el banner ocupa justo el ancho de la tarjeta, sea cual sea la ventana
                    lab._bw = e.width
                    bn = self.banner_image(url, v, e.width / ui.scale_px())
                    if bn is not None:
                        lab.configure(image=bn)
                        lab.image = bn
            lab.bind("<Configure>", fit)
        row = ui.frame(top)
        row.pack(fill="x")
        left = ui.frame(row)
        left.pack(side="left", fill="x", expand=True)
        ctk.CTkFrame(left, width=3, height=1, fg_color="transparent").pack()
        self.label(left, "Notas oficiales de Riot · en español", 13, "fg", True, display=True).pack(anchor="w")
        self.label(left, f"Parche {v}" if v else "Parche", 26, "fg", True).pack(anchor="w", pady=(0, 2))
        sub = es_date(data["date"]) if data else ("Buscando el último parche…" if not self.versions else "")
        if data and data["authors"]:
            sub += ("  ·  " if sub else "") + "Diseño: " + ", ".join(data["authors"][:3])
        if sub:
            self.label(left, sub, 10, "dim").pack(anchor="w")
        tuyo = nucleo.publico(nucleo.parche_juego())
        if v and nucleo.juego_atrasado() and parche.anteriores(tuyo, v):
            self.label(left, f"Aún no está en tu juego: sigues en el {tuyo}.", 10, "warn").pack(anchor="w")
        right = ui.frame(row)
        if self.width < 800:
            left.pack_configure(side="top", anchor="w")
            right.pack(side="top", anchor="w", pady=(8, 0))
        else:
            right.pack(side="right", anchor="n")
        if v and self.versions:
            vals = [f"{x}" for x in self.versions[:12]]
            m = ui.menu(right, vals, v, self.pick_version, width=96)
            m.pack(side="left", padx=(0, 8))
            ui.tip(m, "Otro parche")
        if data and data.get("url"):
            host_link = right if self.width >= 800 else left   # en ventanas estrechas el enlace pasa bajo el título para no quedar cortado
            b = tk.Label(host_link, text="Abrir en la web de Riot ↗", font=ui.tkf(10, True, False), fg=self.hexm(ui.acc), bg=ui.bg(host_link), cursor="hand2")
            if host_link is right:
                b.pack(side="left")
            else:
                b.pack(anchor="w", pady=(4, 0))
            b.bind("<Button-1>", lambda e, u=data["url"]: __import__("webbrowser").open(u))
        if data and data["summary"] and self.tab == "Notas":
            self.label(card, data["summary"], 12, "fg", wrap=max(260, self.width - 130)).pack(anchor="w", pady=(12, 0))
        bar = ui.frame(card)
        bar.pack(fill="x", pady=(12, 0))
        seg = ui.seg(bar, ["Notas", "Estadísticas"], self.tab, self.set_tab, width=230, height=30)
        seg.pack(side="left")
        ui.reg("parche.pestanas", seg)

    def banner_image(self, url, v, w):
        """El banner oficial recortado a un panorama bajo (un tercio del alto); se descarga una vez y se guarda en la caché."""
        w = int(w // 8 * 8)
        key = (v, w)
        if key in self.banner:
            return self.banner[key]
        path = nucleo.ruta("parche", f"banner_{v}.jpg")
        if not os.path.exists(path):
            self.ui.fetch(url, path, "parche")
            return None
        try:
            im = Image.open(path).convert("RGB")
            px = int(w * self.ui.scale_px())
            h = int(px * 0.26)
            r = im.width / px
            ch = int(h * r)
            top = max(0, int((im.height - ch) * 0.38))
            im = im.crop((0, top, im.width, min(im.height, top + ch))).resize((px, h), Image.LANCZOS)
            ph = ImageTk.PhotoImage(im)
            for k in [k for k in self.banner if k[0] == v]:
                del self.banner[k]   # solo se guarda el último ancho de cada parche
            self.banner[key] = ph
            return ph
        except Exception:
            return None

    def cancel_query(self):
        if self._qjob is not None:
            try:
                self.ui.root.after_cancel(self._qjob)
            except Exception:
                pass
            self._qjob = None

    def pick_version(self, v):
        self.cancel_query()
        self.sel = v
        self.sec, self.verdict, self.lane, self.focus = "all", "all", "all", ""
        self.limits = {}
        self.sig = None
        self.refresh(self.gui.make_ctx(), True)

    def set_tab(self, t):
        self.cancel_query()
        self.tab = t
        self.limits = {}
        self.sig = None
        self.refresh(self.gui.make_ctx(), True)   # la cabecera cambia con la pestaña (el banner solo va en Notas)

    def fill_content_clear(self):
        self.cancel_query()
        self._tok += 1
        self.pills = {}
        self.ui.clear(self.content)
        self.fill_content()

    def fill_content(self):
        v = self.current()
        if not v:
            self.msg("Buscando las notas del último parche…" if not self.versions else "No se ha podido leer la lista de parches.")
            if self.versions == [] and not getattr(self, "_listing", False):
                self.label(self.content, "Comprueba tu conexión. Las notas oficiales están en leagueoflegends.com/es-es.", 10, "dim").pack(anchor="w", padx=12)
            return
        if self.tab == "Notas":
            self.notes_tab(v)
        else:
            self.stats_tab(v)

    def msg(self, text, color="dim"):
        c = self.ui.card(self.content)
        self.label(c, text, 12, color, wrap=max(260, self.width - 130)).pack(anchor="w")

    # ------------------------------------------------------------ pestaña Notas
    def notes_tab(self, v):
        ui = self.ui
        d = self.want_notes(v)
        if d == "cargando":
            self.msg("Descargando las notas oficiales…")
            return
        if isinstance(d, tuple):
            self.msg(f"No se han podido leer las notas del parche {v}: {d[1]}", "warn")
            return
        secs = [s for s in d["sections"] if s["kind"] not in ("tft", "skins", "highlights", "pass") and (s["groups"] or s["intro"])]
        if not secs:
            self.msg("Las notas de este parche no se han podido interpretar (la web de Riot puede haber cambiado). Ábrelas en la página oficial con el enlace de arriba.", "warn")
            return
        self.cur_notes, self.cur_secs = d, secs
        # resumen del diseñador (plegado) y fichas de recuento
        if d["intro"]:
            c = ui.card(self.content)
            self.label(c, "Nota de los diseñadores", 13, "fg", True, display=True).pack(anchor="w")
            full = "\n\n".join(d["intro"])
            short = d["intro"][0]
            state = {"open": False}
            lab = self.label(c, short if len(short) < 420 else short[:400].rsplit(" ", 1)[0] + "…", 11, "fg", wrap=max(260, self.width - 130))
            lab.pack(anchor="w", pady=(4, 0))
            if len(full) > len(short) or len(short) >= 420:
                tog = tk.Label(c, text="Leerla entera ▾", font=ui.tkf(10, True, False), fg=self.hexm(ui.acc), bg=ui.bg(c), cursor="hand2")
                tog.pack(anchor="w", pady=(8, 0))

                def flip():
                    state["open"] = not state["open"]
                    lab.configure(text=full if state["open"] else (short if len(short) < 420 else short[:400].rsplit(" ", 1)[0] + "…"))
                    tog.configure(text="Plegar ▴" if state["open"] else "Leerla entera ▾")
                tog.bind("<Button-1>", lambda e: flip())
            if d["designers"]:
                self.label(c, "  ·  ".join(d["designers"]), 10, "dim").pack(anchor="w", pady=(8, 0))
        self.tiles(secs)
        self.yours(secs)
        self.glance(secs)
        # barra de filtros
        card = ui.card(self.content)
        counts = self.counts(secs)
        items = [("all", f"Todo · {sum(counts.values())}")] + [(k, f"{SECTION_LABEL.get(k, k)} · {n}") for k, n in counts.items() if n]
        if self.sec not in dict(items):
            self.sec = "all"
        r1 = self.pill_row(card, items, self.sec, self.set_section, "sec")
        r1.pack(anchor="w")
        r2 = ui.frame(card)
        r2.pack(fill="x", pady=(8, 0))
        vrow = self.pill_row(r2, VERDICT_FILTERS, self.verdict, self.set_verdict, "verdict")
        vrow.pack(side="left")
        ui.reg("parche.filtros", r1)
        tail = ui.frame(r2) if self.width >= 900 else ui.frame(card)
        if self.width >= 900:
            tail.pack(side="right")
        else:
            tail.pack(anchor="w", pady=(8, 0))
        if self.mine():
            tg = self.pill(tail, "Solo mis campeones", self.only_mine, lambda: None)
            tg.pack(side="left", padx=(0, 8))
            tg.bind("<Button-1>", lambda e, t=tg: self.flip_mine(t))
            ui.tip(tg, "Muestra solo a los campeones que has jugado (o, si aún no hay historial, los que tienes).")
        if self.focus:
            fc = tk.Label(tail, text=f"  Ficha: {self.focus}  ✕  ", font=ui.tkf(10, True, False), fg=self.hexm(ON_FILL), bg=self.hexm(ui.acc), cursor="hand2", pady=4)
            fc.pack(side="left", padx=(0, 8))
            fc.bind("<Button-1>", lambda e: (setattr(self, "focus", ""), self.fill_content_clear()))
        ent = ctk.CTkEntry(tail, width=190, height=28, placeholder_text="Buscar en el parche…", font=ui.font(11), fg_color=PAL["well"], border_width=0, text_color=PAL["fg"])
        ent.pack(side="left")
        if self.query:
            ent.insert(0, self.query)
        ent.bind("<KeyRelease>", lambda e, w=ent: self.type_query(w.get()))
        self.entries_host = ui.frame(self.content)
        self.entries_host.pack(fill="x")
        self.render_entries()

    def yours(self, secs):
        """«Tus campeones en este parche»: los que has jugado y han tocado las notas, con su veredicto y el primer cambio; es la respuesta a «¿qué cambió en lo que juego?»."""
        ui = self.ui
        pl = self.played()
        if not pl:
            return
        rows = []
        for s in secs:
            if s["kind"] != "champions":
                continue
            for g in s["groups"]:
                for e in g["entries"]:
                    if e["kind"] == "champion" and self.champ_id(e) in pl:
                        rows.append(e)
        if not rows:
            return
        bg = self.hexm("card2")
        outer = tk.Frame(self.content, bg=ui.bg(self.content))
        outer.pack(fill="x", padx=0, pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        tk.Frame(card, width=4, bg=self.hexm(ui.acc)).pack(side="left", fill="y")
        inner = tk.Frame(card, bg=bg)
        inner.pack(side="left", fill="x", expand=True, padx=16, pady=12)
        tk.Label(inner, text="TUS CAMPEONES EN ESTE PARCHE", font=ui.tkf(9, True, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(0, 4))
        ui.reg("parche.tuyos", card)
        for e in rows[:6]:
            vk, vcol = VERDICT.get(e["verdict"], VERDICT["adjust"])
            first = next((ln for b in e["blocks"] for ln in b["lines"]), None)
            blk = next((b["title"] for b in e["blocks"] if b["lines"]), "")
            txt = ""
            if first:
                txt = (blk + ": " if blk else "") + ((first["label"] + " " + first["before"] + " → " + first["after"]) if first["before"] else first["text"])
                txt = txt if len(txt) <= 70 else txt[:67].rsplit(" ", 1)[0] + "…"
            ba = self.before_after(self.champ_id(e), self.cur_notes.get("date", ""))
            if ba:
                (w0, n0), (w1, n1) = ba
                txt += ("   ·   " if txt else "") + f"tus partidas: antes {w0}V {n0 - w0}D" + (f", desde el parche {w1}V {n1 - w1}D" if n1 else ", aún ninguna desde el parche")
            row = tk.Frame(inner, bg=bg, cursor="hand2")
            row.pack(fill="x", pady=4)
            ph = ui.champ_photo(self.champ_id(e), 30)
            if ph is not None:
                ic = tk.Label(row, image=ph, bd=0, bg=bg)
                ic.image = ph
                ic.pack(side="left", padx=(0, 12))
            # sin sitio para una sola línea, el texto va debajo del nombre y del veredicto, a todo el ancho de la tarjeta
            stacked = self.width < 1100
            body = tk.Frame(row, bg=bg) if stacked else row
            if stacked:
                body.pack(side="left", fill="x", expand=True)
            head = tk.Frame(body, bg=bg) if stacked else row
            if stacked:
                head.pack(anchor="w")
            tk.Label(head, text=e["name"], font=ui.tkf(11, True, False), fg=self.hexm("fg"), bg=bg, width=13, anchor="w").pack(side="left")
            tk.Label(head, text=vk, font=ui.tkf(10, True, False), fg=self.hexm(vcol), bg=bg, width=15, anchor="w").pack(side="left")
            if txt:
                tk.Label(body, text=txt, font=ui.tkf(10, False, False), fg=self.hexm("dim"), bg=bg, anchor="w", justify="left",
                         wraplength=int(max(240, self.width - 160) * ui.scale_px()) if stacked else 0).pack(side="top" if stacked else "left", anchor="w")
            ui.clickable(row, lambda n=e["name"]: self.jump_to(n))
        if len(rows) > 6:
            tk.Label(inner, text=f"… y {len(rows) - 6} más (filtra con «Solo mis campeones»)", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(2, 0))
        tk.Label(inner, text="Pocas partidas por campeón: es una referencia, no una conclusión.", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(4, 0))

    def glance(self, secs):
        """«De un vistazo»: los retratos de los campeones que mejoran y los que bajan; pulsar uno busca su ficha. Es lo que primero se quiere saber de un parche."""
        ui = self.ui
        champs = [e for s in secs if s["kind"] == "champions" for g in s["groups"] for e in g["entries"] if e["kind"] == "champion"]
        groups = [("▲  MEJORAN", "good", [e for e in champs if e["verdict"] == "buff"]), ("▼  BAJAN", "bad", [e for e in champs if e["verdict"] == "nerf"]),
                  ("◆  MIXTOS", "warn", [e for e in champs if e["verdict"] == "mixed"])]
        groups = [g for g in groups if g[2]]
        if not groups:
            return
        bg = self.hexm("card2")
        outer = tk.Frame(self.content, bg=ui.bg(self.content))
        outer.pack(fill="x", padx=0, pady=(0, 8))
        card = tk.Frame(outer, bg=bg, highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()))
        card.pack(fill="x")
        inner = tk.Frame(card, bg=bg)
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text="DE UN VISTAZO · CAMPEONES DE LA GRIETA", font=ui.tkf(9, True, False), fg=self.hexm("dim"), bg=bg).pack(anchor="w", pady=(0, 8))
        mine = self.played()
        for title, color, es in groups:
            row = tk.Frame(inner, bg=bg)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=title, font=ui.tkf(10, True, False), fg=self.hexm(color), bg=bg, width=11, anchor="w").pack(side="left", anchor="n", pady=8)
            icons = tk.Frame(row, bg=bg)
            icons.pack(side="left", fill="x", expand=True)
            per_row = max(6, int((self.width - 260) // 46))
            for j, e in enumerate(es):
                cid = self.champ_id(e)
                ph = ui.champ_photo(cid, 38) if cid else None
                cell = tk.Frame(icons, bg=bg)
                cell.grid(row=j // per_row, column=j % per_row, padx=2, pady=2)
                if ph is not None:
                    lab = tk.Label(cell, image=ph, bd=0, bg=bg, cursor="hand2")
                    lab.image = ph
                else:
                    lab = tk.Label(cell, text=e["name"][:2], font=ui.tkf(10, True, False), fg=self.hexm("fg"), bg=self.hexm("well"), width=4, height=2, cursor="hand2")
                lab.pack()
                if cid in mine:
                    tk.Frame(cell, height=3, bg=self.hexm(ui.acc)).pack(fill="x")   # una raya del acento: es uno de los tuyos
                ui.tip(lab, e["name"] + ("  ·  lo juegas" if cid in mine else ""))
                lab.bind("<Button-1>", lambda ev, n=e["name"]: self.jump_to(n))

    def jump_to(self, name):
        """Filtra la lista por el nombre pulsado (y vuelve arriba de la lista)."""
        self.focus, self.query = name, ""
        self.sec = "champions"
        self.limits = {}
        self.fill_content_clear()
        try:   # que se vea la ficha: la pantalla baja hasta la lista
            self.ui.root.after(150, lambda: self.gui.body._parent_canvas.yview_moveto(0.28))
        except Exception:
            pass

    def counts(self, secs):
        out = {}
        for s in secs:
            n = sum(len(g["entries"]) + (1 if g["bullets"] else 0) for g in s["groups"])
            out[s["kind"]] = out.get(s["kind"], 0) + (n or (1 if s["intro"] else 0))
        return out

    def tiles(self, secs):
        """Fichas de recuento: cuántos campeones y objetos se tocan y cuántas son mejoras o debilitaciones. Pulsar una filtra la lista."""
        ui = self.ui
        champs = [e for s in secs if s["kind"] in ("champions",) for g in s["groups"] for e in g["entries"] if e["kind"] == "champion"]
        ch = Counter(e["verdict"] for e in champs)
        items = [e for s in secs if s["kind"] == "items" for g in s["groups"] for e in g["entries"]]
        augs = [e for s in secs if s["kind"] == "aram" for g in s["groups"] for e in g["entries"] if e["kind"] == "augment"]
        bugs = sum(len(g["bullets"]) for s in secs if s["kind"] == "bugs" for g in s["groups"])
        tiles = []
        if champs:
            sub = f"{ch['buff']} " + ("mejora" if ch["buff"] == 1 else "mejoran") + f" · {ch['nerf']} " + ("baja" if ch["nerf"] == 1 else "bajan")
            if ch["mixed"]:
                sub += f" · {ch['mixed']} " + ("mixto" if ch["mixed"] == 1 else "mixtos")
            tiles.append((str(len(champs)), "campeón tocado" if len(champs) == 1 else "campeones tocados", sub, "champions"))
        if items:
            tiles.append((str(len(items)), "objeto" if len(items) == 1 else "objetos", "", "items"))
        if augs:
            tiles.append((str(len(augs)), "aumento" if len(augs) == 1 else "aumentos", "ARAM: Caos", "aram"))
        if bugs:
            tiles.append((str(bugs), "error corregido" if bugs == 1 else "errores corregidos", "", "bugs"))
        if not tiles:
            return
        row = tk.Frame(self.content, bg=ui.bg(self.content))
        row.pack(fill="x", padx=0, pady=(0, 8))
        per = len(tiles) if self.width >= 720 else 2
        for i, (n, label, sub, key) in enumerate(tiles):
            row.columnconfigure(i % per, weight=1, uniform="tiles")
            t = tk.Frame(row, bg=self.hexm("card2"), highlightthickness=1, highlightbackground=self.hexm(ui.edge_color()), cursor="hand2")
            t.grid(row=i // per, column=i % per, sticky="nsew", padx=(0, 8) if i % per < per - 1 else 0, pady=(0, 8) if per < len(tiles) else 0)
            inner = tk.Frame(t, bg=self.hexm("card2"))
            inner.pack(fill="both", expand=True, padx=16, pady=12)
            tk.Label(inner, text=n, font=ui.tkf(22, True, True), fg=self.hexm(ui.acc), bg=self.hexm("card2")).pack(anchor="w")
            tk.Label(inner, text=label, font=ui.tkf(10, True, False), fg=self.hexm("fg"), bg=self.hexm("card2")).pack(anchor="w")
            tk.Label(inner, text=sub or " ", font=ui.tkf(9, False, False), fg=self.hexm("dim"), bg=self.hexm("card2")).pack(anchor="w")
            ui.clickable(t, lambda k=key: self.set_section(k, True))

    def set_section(self, k, repaint=False):
        self.sec = k
        self.limits = {}
        if repaint and "sec" in self.pills:
            self.pills["sec"](k)
        self.render_entries()

    def set_verdict(self, k):
        self.verdict = k
        self.limits = {}
        self.render_entries()

    def flip_mine(self, lab):
        self.only_mine = not self.only_mine
        lab._on = self.only_mine
        lab.configure(bg=self.hexm(self.ui.acc) if self.only_mine else self.hexm("well"), fg=self.hexm(ON_FILL) if self.only_mine else self.hexm("fg"))
        self.limits = {}
        self.render_entries()

    def type_query(self, text):
        if self._qjob is not None:
            try:
                self.ui.root.after_cancel(self._qjob)
            except Exception:
                pass

        def go():
            self._qjob = None
            try:
                if self.entries_host is None or not self.entries_host.winfo_exists():
                    return
            except Exception:
                return
            self.query = text.strip()
            self.focus = ""
            self.limits = {}
            self.render_entries()
        self._qjob = self.ui.root.after(260, go)

    def match(self, e):
        if self.verdict != "all" and e.get("verdict") != self.verdict:
            return False
        if self.focus and norm(e["name"]) != norm(self.focus):
            return False
        if self.only_mine:
            cid = self.champ_id(e) if e["kind"] == "champion" else None
            if cid not in self.mine():
                return False
        q = norm(self.query)
        if q:
            hay = norm(e["name"] + " " + " ".join(e["note"]) + " " + " ".join(b["title"] + " " + " ".join(l["text"] for l in b["lines"]) for b in e["blocks"]))
            if q not in hay:
                return False
        return True


def patch_chip(ui, parent, cid, bg=None):
    """Una línea pequeña «Parche 26.22: ▲ Mejora» para el campeón `cid`, o None si las notas guardadas no lo tocan. Habla del parche que juegas; si Riot ya ha
    publicado otro que lo toca y aún no te ha llegado, lo añade como «Llega en el 26.23». No usa red."""
    if not parche.ACTIVO:
        return None
    ultimo = parche.latest_version(nucleo.CACHE)
    tuyo = nucleo.publico(nucleo.parche_juego()) or ultimo
    if parche.anteriores(tuyo, ultimo):
        trozos = [(f"Parche {tuyo}: ", tuyo), (f"Llega en el {ultimo}: ", ultimo)]
    else:
        trozos = [(f"Parche {ultimo}: ", ultimo)]
    trozos = [(t, i) for t, i in ((t, parche.latest_effect(nucleo.CACHE, ui.champs, v).get(cid)) for t, v in trozos if v) if i]
    if not trozos:
        return None
    row = tk.Frame(parent, bg=bg or ui.bg(parent))
    for n, (titulo, info) in enumerate(trozos):
        vk, vcol = VERDICT.get(info["verdict"], VERDICT["adjust"])
        a = tk.Label(row, text=("  ·  " if n else "") + titulo, font=ui.tkf(10, False, False), fg=ui.hexm(PAL["dim"]), bg=row.cget("bg"))
        b = tk.Label(row, text=vk, font=ui.tkf(10, True, False), fg=ui.hexm(PAL[vcol]), bg=row.cget("bg"))
        for w in (a, b):
            w.pack(side="left")
            if info["text"]:
                ui.tip(w, info["text"])
    return row
