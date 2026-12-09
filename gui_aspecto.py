"""Botón «Aspecto» de la cabecera: un panel pequeño con los temas de color a la vista (cada uno con su muestra) y el claro/oscuro, para cambiar el aspecto
sin abrir Ajustes. La misma rejilla de muestras sirve en el panel de Ajustes. Elegir un tema pasa por `GUI.set`, que lo aplica al instante."""
import customtkinter as ctk

import nucleo
import temas
from ui_kit import PAL, THEMES

ANCHO_MIN = 520   # por debajo de este ancho (px lógicos) la cabecera no tiene sitio y el botón se esconde; queda el selector de Ajustes


class AspectoMixin:
    aspecto = None

    def make_aspecto_btn(self, bar):
        k = self.kit
        nuevo = not self.conf.get("aspecto_visto")
        b = ctk.CTkButton(bar, text="◐", width=32, height=32, corner_radius=16, font=k.font(15, True), border_width=1,
                          border_color=k.acc if nuevo else PAL["edge"], fg_color=PAL["card"], hover_color=PAL["card2"],
                          text_color=k.acc if nuevo else PAL["fg"], command=self.toggle_aspecto)   # sin visitar, en color de acento: llama la atención una vez
        k.tip(b, "Aspecto: elige el tema de color y claro u oscuro")
        return b

    def toggle_aspecto(self):
        self.cerrar_aspecto() if self.aspecto is not None else self.abrir_aspecto()

    def abrir_aspecto(self):
        if self.aspecto is not None or not self.running:
            return
        k = self.kit
        self.conf["aspecto_visto"] = True
        nucleo.save_conf(self.conf)
        p = self.aspecto = ctk.CTkFrame(self.root, corner_radius=12, fg_color=PAL["card"], border_width=1, border_color=PAL["border"])
        k.clbl(p, "Aspecto", 14, "fg", True, True).pack(anchor="w", padx=14, pady=(12, 0))
        modos = {v: n for n, v in THEMES.items()}
        k.seg(p, list(THEMES), modos.get(self.conf["theme"], "Oscuro"), lambda v: self.set("theme", THEMES[v]), height=26).pack(fill="x", padx=14, pady=(8, 4))
        self.rejilla_temas(p, self.elegir_tema).pack(fill="x", padx=10, pady=(0, 4))
        k.clbl(p, "Estilo de tarjetas, acento y tamaño están en Ajustes.", 10, "dim").pack(anchor="w", padx=14, pady=(0, 12))
        self.root.update_idletasks()
        b = self.aspecto_btn
        x = b.winfo_rootx() + b.winfo_width() - self.root.winfo_rootx()
        y = b.winfo_rooty() - self.root.winfo_rooty() + b.winfo_height() + 8
        ancho = p.winfo_reqwidth()
        p.place(x=max(8, x - ancho), y=y)   # anclado por su borde derecho al del botón, sin salirse por la izquierda
        p.lift()
        self._aspecto_cierra = self.root.bind("<Button-1>", self._clic_fuera, add="+")
        self._aspecto_esc = self.root.bind("<Escape>", lambda e: self.cerrar_aspecto(), add="+")

    def _clic_fuera(self, e):
        w = e.widget
        while w is not None:
            if w is self.aspecto or w is self.aspecto_btn:
                return
            w = getattr(w, "master", None)
        self.cerrar_aspecto()

    def cerrar_aspecto(self):
        p, self.aspecto = self.aspecto, None
        if p is None:
            return
        for ev, attr in (("<Button-1>", "_aspecto_cierra"), ("<Escape>", "_aspecto_esc")):
            try:
                self.root.unbind(ev, getattr(self, attr, None))
            except Exception:
                pass
        try:
            p.destroy()
        except Exception:
            pass

    def elegir_tema(self, nombre):
        """Aplica el tema; el panel cuelga de la ventana y no lo destruye el rehacer la interfaz, así que se cierra antes y se reabre para poder comparar."""
        reabrir = self.aspecto is not None
        self.cerrar_aspecto()
        self.conf["tema_oferta"] = "respondida"
        self.set("color_theme", nombre)
        if reabrir and self.aspecto_btn is not None:
            self.root.after(250, self.abrir_aspecto)

    def rejilla_temas(self, parent, command, columnas=2, apilado=False):
        """Los temas en una rejilla: 4 cuadraditos de muestra (fondo, tarjeta, acento, positivo) y el nombre; el vigente lleva el borde de acento.
        `apilado`: el nombre bajo los cuadraditos, para el panel estrecho de Ajustes (en una fila, «Predeterminado» o «Neón medianoche» salían cortados)."""
        k = self.kit
        oscuro = ctk.get_appearance_mode() == "Dark"
        actual = self.conf.get("color_theme", temas.DEFAULT_THEME)
        g = k.frame(parent)
        for i in range(columnas):
            g.grid_columnconfigure(i, weight=1, uniform="tema")
        grupos = [(None, [x for x in temas.NOMBRES if x not in temas.LOOKS]), ("Looks: cambian también la letra y la forma", temas.LOOKS_NOMBRES)]
        fila_g = 0
        for titulo, nombres in grupos:
            if titulo:
                k.clbl(g, titulo, 10, "dim").grid(row=fila_g, column=0, columnspan=columnas, sticky="w", padx=6, pady=(8, 0))
                fila_g += 1
            for n, nombre in enumerate(nombres):
                c = ctk.CTkFrame(g, corner_radius=8, fg_color=PAL["card2"], border_width=2 if nombre == actual else 1,
                                 border_color=k.acc if nombre == actual else PAL["border"])
                c.grid(row=fila_g + n // columnas, column=n % columnas, padx=3, pady=3, sticky="ew")
                self._muestra_tema(c, nombre, oscuro, command, apilado)
            fila_g += (len(nombres) + columnas - 1) // columnas
        return g

    def _muestra_tema(self, c, nombre, oscuro, command, apilado=False):
        k = self.kit
        fila = k.frame(c)
        fila.pack(fill="x", padx=8, pady=6)
        cuadros = k.frame(fila) if apilado else fila
        if apilado:
            cuadros.pack(anchor="w")
        for col in temas.muestra(nombre, oscuro):
            ctk.CTkFrame(cuadros, width=12, height=12, corner_radius=2, fg_color=col, border_width=1, border_color=PAL["border"]).pack(side="left", padx=(0, 2))
        etiqueta = k.clbl(fila, nombre, 11, "fg")
        if apilado:
            etiqueta.pack(anchor="w", pady=(4, 0))
        else:
            etiqueta.pack(side="left", padx=(6, 0))
        k.clickable(c, lambda nombre=nombre: command(nombre))
        k.tip(c, temas.FORMA_LOOKS[nombre]["nota"] if nombre in temas.LOOKS else "Paleta de color")
