"""El volumen y los sonidos por fase de la ventana. Es un trozo de `GUI` (usa `self`)."""
import os, tkinter.messagebox as messagebox
import customtkinter as ctk
import lol_advisor as core
import nucleo
from lol_advisor import APP_NAME
from ui_kit import PAL



class SonidoMixin:
    def vol_icon(self):
        v = self.conf["volume"]
        return "🔇" if v <= 0 else "🔈" if v < .35 else "🔉" if v < .7 else "🔊"

    def _phase_sound_row(self, sc, k, ph, ph_name, ph_desc):
        """Una fila de Ajustes: el sonido de una fase, con su selector, su archivo propio y el botón de probar."""
        conf = self.conf
        choices = list(core.SOUNDS) + [core.NONE, core.FILE]

        def current():
            return core.phase_cfg(conf, ph)

        def store(snd, file=None):
            cfg = dict((conf.get("phase_sounds") or {}).get(ph) or {})
            cfg["sound"] = snd
            if file is not None:
                cfg["file"] = file
            conf["phase_sounds"] = {**(conf.get("phase_sounds") or {}), ph: cfg}
            nucleo.save_conf(conf)

        info = k.clbl(sc, "", 10, "dim", anchor="w")

        def show_file():
            snd, f = current()
            info.configure(text=("Archivo: " + os.path.basename(f)) if snd == core.FILE and f else "")

        def chosen(v):
            if v == core.FILE:
                from tkinter import filedialog
                path = filedialog.askopenfilename(title="Elige un sonido (.wav)", filetypes=[("Sonido WAV", "*.wav")])
                if not path:
                    menu.set(current()[0])  # cancelado: se queda como estaba
                    return
                store(v, path)
            else:
                store(v)
            show_file()
            test()

        def test():
            snd, f = current()
            if snd == core.FILE:
                if not core.play_file(f, conf["volume"]):
                    messagebox.showinfo(APP_NAME, "No se pudo reproducir ese archivo. Usa un .wav de 16 bits (se usará el sonido general mientras tanto).")
            else:
                core.play_alert(snd, conf["volume"])

        k.clbl(sc, ph_name, 11, "fg", True).pack(anchor="w", padx=12, pady=(12, 0))
        k.clbl(sc, ph_desc, 10, "dim", anchor="w").pack(anchor="w", padx=12)
        row = k.frame(sc)
        row.pack(anchor="w", padx=12, pady=2)
        menu = k.menu(row, choices, current()[0], chosen, 220)
        menu.pack(side="left")
        b = ctk.CTkButton(row, text="Probar", width=70, font=k.font(11), fg_color=PAL["card2"], text_color=PAL["fg"], hover_color=PAL["card2"],
                          border_width=1, border_color=PAL["edge"], command=test)
        b.pack(side="left", padx=(8, 0))
        k.smooth_btn(b, PAL["card2"], PAL["border"])
        info.pack(anchor="w", padx=12)
        show_file()

    def add_volume_slider(self, parent, width):
        a = self.kit.acc
        s = ctk.CTkSlider(parent, from_=0, to=1, number_of_steps=20, width=width, height=14, progress_color=a, button_color=a,
                          button_hover_color=a, command=self.on_volume)
        s.set(self.conf["volume"])
        self.vol_sliders.append(s)
        return s

    def on_volume(self, v):
        v = round(float(v), 2)
        self.conf["volume"] = v
        for s in self.vol_sliders:
            try:
                if abs(s.get() - v) > 0.001:
                    s.set(v)
            except Exception:
                pass
        self.mute_btn.configure(text=self.vol_icon())
        if self._vt:
            self.root.after_cancel(self._vt)
        self._vt = self.root.after(300, self.volume_settled)  # al soltar: guarda y suena una muestra

    def volume_settled(self):
        nucleo.save_conf(self.conf)
        core.play_alert(self.conf["sound"], self.conf["volume"])

    def toggle_mute(self):
        if self.conf["volume"] > 0:
            self.prev_vol = self.conf["volume"]
            self.on_volume(0)
        else:
            self.on_volume(getattr(self, "prev_vol", 0.7))

    def vol_slider_colors(self):
        a = self.kit.acc
        for s in self.vol_sliders:
            try:
                s.configure(progress_color=a, button_color=a, button_hover_color=a)
            except Exception:
                pass
