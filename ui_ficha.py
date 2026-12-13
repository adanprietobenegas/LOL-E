"""Ficha de un campeón (se abre pulsando su nombre en «Parche»): en qué líneas se juega y cuánto, qué tipo de daño lleva la build de cada una, la build
completa de la línea elegida y las habilidades. Todo son datos: el reparto y las victorias de Lolalytics, la build más usada de cada línea y las
habilidades oficiales de Riot. No hay texto inventado sobre «cómo se juega»."""
import tkinter as tk
import unicodedata

import customtkinter as ctk

import builds
import guide
import nucleo
import parche_stats
import ui_guias
from ui_vs import collapsible
from ui_build import build_panel, _item
from ui_kit import PAL
from ui_controles import small_btn

MIN_SHARE = 5.0   # % de las partidas del campeón: menos es una rareza y no tiene ficha de línea


def clase_de_build(ids, items):
    """«AP», «AD», «Mixto», «Tanque» o "" según las estadísticas de los objetos completos de la build (sin botas). No adivina: sin datos, ""."""
    ap = ad = tanque = 0
    for i in ids or []:
        t = (items.get(i) or {}).get("t") or []
        if "Boots" in t:
            continue
        mag, fis = "SpellDamage" in t, ("Damage" in t or "CriticalStrike" in t)
        ap += mag
        ad += fis
        tanque += (not mag and not fis) and any(x in t for x in ("Health", "Armor", "SpellBlock"))
    if ap and ad:
        return "Mixto" if min(ap, ad) * 2 >= max(ap, ad) else ("AP" if ap > ad else "AD")
    if ap:
        return "AP"
    if ad:
        return "AD"
    return "Tanque" if tanque else ""


CLASE_TXT = {"AP": "daño mágico (AP)", "AD": "daño físico (AD)", "Mixto": "daño mixto", "Tanque": "aguante", "": "—"}


def lineas_del_campeon(rows, cid):
    """Las líneas donde de verdad se juega, de más a menos usada."""
    mias = [r for r in rows if r["cid"] == cid and r["share"] >= MIN_SHARE]
    return sorted(mias, key=lambda r: -r["share"])


def pct(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",") + " %"


def buscar_campeones(champs, texto, limite=8):
    """Ids cuyo nombre contiene lo escrito, sin mirar tildes, espacios ni apóstrofos («kaisa» encuentra Kai'Sa); primero los que empiezan así."""
    def llano(s):
        return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if c.isalnum())
    q = llano(texto)
    if not q:
        return []
    hallados = [(not llano(v["name"]).startswith(q), v["name"], cid) for cid, v in champs.items() if q in llano(v["name"])]
    return [cid for _, _, cid in sorted(hallados)[:limite]]


def buscador(ui, parent, abrir):
    """Caja «Buscar cualquier campeón…»: los que coinciden salen debajo como botones; Enter abre el primero."""
    entry = ctk.CTkEntry(parent, placeholder_text="Buscar cualquier campeón para ver su ficha…", height=32, font=ui.font(12),
                         fg_color=PAL["card"], border_color=PAL["edge"], border_width=1, text_color=PAL["fg"], placeholder_text_color=PAL["dim"])
    entry.pack(fill="x", pady=(0, 6))
    fila = ui.frame(parent)
    fila.pack(fill="x")

    def pintar(_e=None):
        if not fila.winfo_exists():
            return
        ui.clear(fila)
        for i, cid in enumerate(buscar_campeones(ui.champs, entry.get())):
            small_btn(ui, fila, nucleo.name(cid, ui.champs), lambda c=cid: abrir(c), 90).grid(row=i // 4, column=i % 4, sticky="w", padx=(0, 6), pady=(0, 6))
        if not fila.winfo_children():
            fila.configure(height=1)   # un contenedor vacío de Tk conserva su último tamaño

    def primero(_e=None):
        hallados = buscar_campeones(ui.champs, entry.get(), 1)
        if hallados:
            abrir(hallados[0])
    entry.bind("<KeyRelease>", pintar)
    entry.bind("<Return>", primero)
    return entry


class NavegacionDeFicha:
    """Abrir y cerrar la ficha. Es un trozo de `GUI` (usa `self`)."""

    def abrir_ficha(self, cid, lane=None):
        """La ficha de un campeón (builds por línea y habilidades), con vuelta a la pantalla y al punto desde los que se abrió."""
        fv = self.ficha_view
        if self.page != "ficha":
            try:
                scroll = self.body._parent_canvas.yview()[0]
            except Exception:
                scroll = 0.0
            volver = self.tab_names.get(self.page, "Parche")
        else:
            volver, scroll = fv.volver, fv.scroll
        fv.abrir(cid, lane, volver, scroll)
        self.set_page("Ficha")
        self.scroll_to(0.0)

    def cerrar_ficha(self):
        if self.page != "ficha":
            return
        donde = self.ficha_view.scroll
        self.set_page(self.ficha_view.volver)
        for ms in (60, 700):   # al repintar, y otra vez cuando ya está todo colocado
            self.root.after(ms, lambda: self.scroll_to(donde))

    def scroll_to(self, donde):
        try:
            self.body._parent_canvas.yview_moveto(donde)
        except Exception:
            pass

    def on_escape(self, _e=None):
        if self.page == "ficha" and not self.dock_open:
            self.cerrar_ficha()
        else:
            self.close_dock()


class FichaView:
    """Orden: quién es y en qué líneas (botones), la build de la línea, el envío y los rivales, la guía escrita (si la hay) y, plegados, los
    consejos de Riot y las habilidades. Los datos de las líneas se piden aquí mismo, se abra desde donde se abra."""

    def __init__(self, ui, parent, gui):
        self.ui, self.gui = ui, gui
        self.box = ui.frame(parent)
        self.cid, self.lane, self.volver, self.scroll = 0, "", "Parche", 0.0
        self.lineas, self.estado = [], "cargando"
        self.sig = None
        self.width = 700
        self.espera, self.intentos = False, 0   # un solo reintento pendiente mientras llegan las líneas
        self.host_lineas = self.host_build = None
        self.barra = ui.frame(gui.jump_host)   # la enseña `show_view`, fija encima del cuerpo desplazable
        small_btn(ui, self.barra, "‹ Volver", gui.cerrar_ficha, 90).pack(anchor="w")

    def abrir(self, cid, lane=None, volver="Parche", scroll=0.0):
        self.cid, self.lane, self.volver, self.scroll = cid, lane or "", volver, scroll
        self.lineas, self.estado, self.sig, self.intentos = [], "cargando", None, 0

    def leer_lineas(self):
        """Reparto por línea del parche actual («cargando», «ok» o «sin datos»). No bloquea: la descarga va en segundo plano."""
        pv = self.gui.patch_view
        if not pv.versions:
            pv.start()
        v = pv.current()
        st = pv.want_stats(v) if v else "cargando"
        if st == "cargando":
            self.estado = "cargando"
        elif isinstance(st, tuple) or not st.get("cur"):
            self.estado = "sin datos"
        else:
            self.lineas = lineas_del_campeon(parche_stats.compare(st["cur"], st["prev"]), self.cid)
            self.estado = "ok" if self.lineas else "sin datos"
            nombres = [r["lane"] for r in self.lineas]
            if self.lineas and self.lane not in nombres:
                self.lane = nombres[0]

    def reintentar(self):
        """Mientras las líneas están cargando se vuelve a mirar cada 0,7 s (aunque no cambie nada que repintar); tras 90 s se dice que no hay datos."""
        if self.espera:
            return
        self.espera = True

        def ya():
            self.espera = False
            self.intentos += 1
            if self.intentos > 130:
                self.estado = "sin datos"
            if self.gui.view == "ficha":
                self.refresh(self.gui.make_ctx())
        self.box.after(700, ya)

    def refresh(self, ctx, force=False):
        self.width = ctx["width"]
        if self.estado != "ok" and self.intentos <= 130 and self.cid in self.ui.champs:
            self.leer_lineas()
            if self.estado == "cargando":
                self.reintentar()
        # (no se mira `ui.epoch`: cada tanda de imágenes reconstruía la ficha entera, con la build y las habilidades)
        sig = (self.cid, self.estado, int(self.width) // 60, self.ui.champ_photo(self.cid, 56) is not None if self.cid else False, self.puede_enviar())   # al cambiar tu campeón, los botones de envío también
        if sig == self.sig and not force:
            return
        self.sig = sig
        self.ui.clear(self.box)
        self.host_lineas = self.host_build = None
        if not self.cid or self.cid not in self.ui.champs:
            self.ui.lbl(self.ui.card(self.box), "Busca un campeón en «Campeones» o púlsalo en «Parche».", 11, "dim").pack(anchor="w")
            return
        self.cabecera()
        self.host_build = self.ui.frame(self.box)
        self.host_build.pack(fill="x")
        self.pinta_build()
        ui_guias.block(self.ui, self.box, self.cid, self.width - 110)   # la guía escrita a mano, solo si el campeón tiene ficha
        self.habilidades()

    def set_lane(self, lane):
        if lane == self.lane:
            return
        self.lane = lane
        self.pinta_lineas()   # solo lo que cambia: los botones y la build
        self.pinta_build()

    def cabecera(self):
        ui = self.ui
        c = ui.card(self.box, hero=True)
        row = ui.frame(c)
        row.pack(fill="x")
        ui.champ(row, self.cid, 56, False).pack(side="left", padx=(0, 12))
        txt = ui.frame(row)
        txt.pack(side="left")
        ui.lbl(txt, nucleo.name(self.cid, ui.champs), 22, "fg", True, True).pack(anchor="w")
        if self.estado != "ok":
            ui.lbl(txt, "Cargando en qué líneas se juega…" if self.estado == "cargando" else "Sin datos de en qué líneas se juega (no se inventa ninguna).", 11, "dim").pack(anchor="w")
        else:
            ui.lbl(txt, "Elige línea para ver su build", 10, "dim").pack(anchor="w")
        self.host_lineas = ui.frame(c)
        self.host_lineas.pack(fill="x", pady=(10, 0))
        self.pinta_lineas()

    def pinta_lineas(self):
        """Un botón por línea: cuánto se juega, cuánto gana y qué daño lleva su build."""
        ui, host = self.ui, self.host_lineas
        if host is None or not host.winfo_exists():
            return
        ui.clear(host)
        estrecha = self.width < 700
        for i, r in enumerate(self.lineas):
            sel = r["lane"] == self.lane
            bg = ui.hexm(PAL["well"] if sel else PAL["card2"])
            b = tk.Frame(host, bg=bg, cursor="hand2", highlightthickness=2 if sel else 1, highlightbackground=ui.hexm(ui.acc if sel else ui.edge_color()))
            if estrecha:
                b.pack(fill="x", pady=2)
            else:
                b.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
                host.columnconfigure(i, weight=1, uniform="ln")
            partidas = f"{r['games']:,}".replace(",", ".")
            titulo = tk.Label(b, text=f"{parche_stats.LANE_ES[r['lane']]}  ·  {pct(r['share'], 0)}", font=ui.tkf(12, True, False), fg=ui.hexm(PAL["fg"]), bg=bg, anchor="w")
            titulo.pack(anchor="w", padx=10, pady=(6, 0))
            cifras = tk.Label(b, text=f"gana {pct(r['wr'])} · {partidas} partidas", font=ui.tkf(9, False, False), fg=ui.hexm(PAL["dim"]), bg=bg, anchor="w")
            cifras.pack(anchor="w", padx=10)
            pie = tk.Frame(b, bg=bg)
            pie.pack(anchor="w", padx=10, pady=(2, 6))
            tipo = tk.Label(pie, text="cargando…", font=ui.tkf(10, True, False), fg=ui.hexm(PAL["info"]), bg=bg)
            tipo.pack(side="left")
            objetos = tk.Frame(pie, bg=bg)
            objetos.pack(side="left", padx=(8, 0))
            for w in (b, titulo, cifras, pie, tipo, objetos):
                w.bind("<Button-1>", lambda e, k=r["lane"]: self.set_lane(k))
            self.pinta_tipo(r["lane"], tipo, objetos)

    def pinta_tipo(self, lane, lab, objetos, n=0):
        """Rellena el botón cuando llega su build (sin bloquear la ventana)."""
        ui = self.ui
        if not lab.winfo_exists():
            return
        st = builds.peek(builds.request(nucleo.CACHE, ui.champs[self.cid], lane))
        if st[0] == "loading":
            if n < 90:
                lab.after(500, lambda: self.pinta_tipo(lane, lab, objetos, n + 1))
            return
        if st[0] != "ok":
            lab.configure(text="sin build")
            return
        items = st[1].get("items") or {}
        core = list(items.get("core") or [])
        lab.configure(text=CLASE_TXT[clase_de_build(core + list(items.get("i4") or [])[:1], ui.items)])
        for i in core[:3]:
            _item(ui, objetos, i, 22).pack(side="left", padx=1)

    def pinta_build(self):
        ui, host = self.ui, self.host_build
        if host is None or not host.winfo_exists():
            return
        ui.clear(host)
        if not self.lane or self.estado != "ok":
            return
        c = ui.card(host, f"Build en {parche_stats.LANE_ES.get(self.lane, self.lane).lower()}")
        build_panel(ui, c, self.cid, self.lane, width=self.width - 60, export=self.puede_enviar(), al_final=True).pack(fill="x")

    def puede_enviar(self):
        """En plena selección solo se ofrece enviar la build de TU campeón: así no se mandan por error las runas de otro."""
        r = self.gui.ctx.get("r") or {}
        return self.gui.advisor != "select" or r.get("mine") == self.cid

    def habilidades(self):
        """Consejos de Riot y habilidades, plegados (no se construyen hasta abrirlos)."""
        ui = self.ui
        key = guide.request(nucleo.CACHE, nucleo.DD_VERSION, ui.champs[self.cid])
        ancho = max(260, int(self.width) - 130)

        def texto(host, t, tam=10, color="dim", negrita=False, pady=0):
            ui.lbl(host, t, tam, color, negrita, anchor="w", justify="left", wraplength=ancho).pack(anchor="w", pady=pady)

        def cuando_llegue(host, pinta, n=0):
            if not host.winfo_exists():
                return
            st = guide.peek(key)
            if st[0] == "loading" and n < 90:
                if not host.winfo_children():
                    texto(host, "Cargando…")
                host.after(500, lambda: cuando_llegue(host, pinta, n + 1))
                return
            ui.clear(host)
            if st[0] != "ok":
                texto(host, st[1] if len(st) > 1 else "No se pudieron bajar los datos.")
            else:
                pinta(host, st[1])

        def consejos(host, d):
            for titulo, lista in (("Jugando con él", d["ally"]), ("Jugando contra él", d["enemy"])):
                texto(host, titulo, 11, "fg", True, (6, 2))
                for t in lista or ["Riot no ha publicado consejos para este apartado."]:
                    texto(host, "• " + t)

        def habs(host, d):
            filas = [("Pasiva", d["passive"]["n"], d["passive"]["d"], "")]
            filas += [(s["k"], s["n"], s["d"], guide.cd_text(s)) for s in d["spells"]]
            for k, nombre, desc, cd in filas:
                texto(host, f"{k} · {nombre}" + (f"  ({cd})" if cd else ""), 11, "fg", True, (6, 0))
                texto(host, desc)

        for titulo, resumen, clave, pinta in (("Consejos de Riot", "cómo jugarlo y cómo jugar contra él", "ficha_consejos", consejos),
                                              ("Habilidades", "pasiva, Q, W, E y R", "ficha_habilidades", habs)):
            def montar(body, pinta=pinta):
                host = ui.frame(body)
                host.pack(fill="x", padx=8)
                cuando_llegue(host, pinta)
            collapsible(ui, self.box, titulo, resumen, clave, montar, open_=False)
