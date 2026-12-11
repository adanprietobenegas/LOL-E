"""Imágenes del juego para la interfaz: descargarlas una vez a la caché y dejarlas listas (campeones, objetos, runas, hechizos,
arte, icono de perfil y emblema de rango). Es un trozo de `Kit` (usa `self`)."""
import os, threading, time, urllib.request

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

import nucleo

_FETCH_LOCK = threading.Lock()


def trim(im):
    """Recorta el marco oscuro del icono de campeón de forma simétrica y proporcional (los iconos miden 128 px, no 120)."""
    w, h = im.size
    m = round(w * 0.04)
    return im.crop((m, m, w - m, h - m))


class ImagenesDelKit:
    # ---- imágenes ----
    def fetch(self, url, path, event="assets"):
        """Descarga en segundo plano (una vez) y avisa a la ventana al terminar."""
        if path in self.fetching:
            return
        if time.time() - self.fetch_failed.get(path, 0) < 60:
            return
        self.fetching.add(path)
        with _FETCH_LOCK:
            self.inflight = getattr(self, "inflight", 0) + 1   # descargas en marcha: la ventana espera a que acaben para repintar una sola vez

        def go():
            tmp = f"{path}.{threading.get_ident()}.tmp"   # nombre propio por hilo (ver gui._prefetch)
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; LOL-E)"})
                with urllib.request.urlopen(req, timeout=25) as r, open(tmp, "wb") as f:
                    f.write(r.read())
                os.replace(tmp, path)
                self.notify(event)
            except Exception:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                self.fetch_failed[path] = time.time()   # se podrá reintentar pasado un rato (sin red al arrancar no deja los iconos en blanco para siempre)
            finally:
                self.fetching.discard(path)
                with _FETCH_LOCK:
                    self.inflight -= 1
        threading.Thread(target=go, daemon=True).start()

    def icon(self, cid, size, border=None):
        if isinstance(border, (tuple, list)):   # un color de la paleta (claro, oscuro): PIL pide uno solo, y con el par fallaba y el icono no salía
            border = self.hexm(border)
        key = (cid, size, border)
        if key in self.icons:
            return self.icons[key]
        c = self.champs.get(cid)
        path = nucleo.ruta("icons", f"{c['icon']}.png") if c and c.get("icon") else ""
        if not (path and os.path.exists(path)):
            if path and nucleo.DD_VERSION:   # un campeón que aún no se ha visto: se baja el icono y la ventana repinta al llegar
                self.fetch(f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/champion/{c['icon']}.png", path)
            return None
        try:
            S = size * 2
            im = trim(Image.open(path).convert("RGBA")).resize((S, S), Image.LANCZOS)
            mask = Image.new("L", (S, S), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * .22), fill=255)
            out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            out.paste(im, (0, 0), mask)
            if border:
                ImageDraw.Draw(out).rounded_rectangle((1, 1, S - 2, S - 2), radius=int(S * .22), outline=border, width=max(3, S // 20))
            img = ctk.CTkImage(light_image=out, dark_image=out, size=(size, size))
            self.icons[key] = img
            self.pils[("c",) + key] = out
            return img
        except Exception:
            return None

    def _photo(self, key, pil, size):
        """PhotoImage al tamaño real en píxeles (con la escala de la ventana), guardado en memoria."""
        k = key + (size,)
        ph = self.photos.get(k)
        if ph is None:
            px = max(1, int(round(size * self.scale_px())))
            ph = ImageTk.PhotoImage(pil.resize((px, px), Image.LANCZOS))
            self.photos[k] = ph
        return ph

    def champ_photo(self, cid, size, border=None):
        if self.icon(cid, size, border) is None:
            return None
        pil = self.pils.get(("c", cid, size, border))
        return self._photo(("c", cid, border), pil, size) if pil is not None else None

    def item_photo(self, iid, size):
        """Icono ligero de un objeto; si aún no está en disco lo descarga y devuelve None."""
        pil = self.pils.get(("i", iid))
        if pil is None:
            path = nucleo.ruta("items", f"{iid}.png")
            if not os.path.exists(path):
                if nucleo.DD_VERSION and iid:
                    self.fetch(f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/item/{iid}.png", path)
                return None
            try:
                pil = Image.open(path).convert("RGBA")
            except Exception:
                return None
            self.pils[("i", iid)] = pil
        return self._photo(("i", iid), pil, size)

    def item_icon(self, iid, size):
        """Icono de un objeto (Data Dragon). Si aún no está en disco se descarga y devuelve None."""
        key = ("item", iid, size)
        if key in self.icons:
            return self.icons[key]
        path = nucleo.ruta("items", f"{iid}.png")
        if not os.path.exists(path):
            if nucleo.DD_VERSION and iid:
                self.fetch(f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/item/{iid}.png", path)
            return None
        try:
            im = Image.open(path).convert("RGBA")
            img = ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))
            self.icons[key] = img
            return img
        except Exception:
            return None

    def _icon_file(self, kind, key, url, size, ext="png"):
        k = (kind, key, size)
        if k in self.icons:
            return self.icons[k]
        path = nucleo.ruta(kind, f"{key}.{ext}")
        if not os.path.exists(path):
            self.fetch(url, path)
            return None
        try:
            im = Image.open(path).convert("RGBA")
            img = ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))
            self.icons[k] = img
            return img
        except Exception:
            return None

    def rune_icon(self, rid, size):
        info = (self.runedata.get("runes") or {}).get(rid)
        return self._icon_file("runeicons", rid, f"https://ddragon.leagueoflegends.com/cdn/img/{info['i']}", size) if info else None

    def spell_icon(self, sid, size):
        info = (self.runedata.get("spells") or {}).get(sid)
        return self._icon_file("spellicons", sid, f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/spell/{info['i']}", size) if info else None

    def shard_icon(self, sid, size):
        return self._icon_file("shardicons", sid, f"https://cdn5.lolalytics.com/statmod32/{sid}.webp", size, "webp")

    def splash(self, cid):
        """Arte del campeón (se descarga bajo demanda). None mientras no esté."""
        c = self.champs.get(cid)
        if not c or not c.get("icon"):
            return None
        p = nucleo.ruta("splash", f"{c['icon']}_0.jpg")
        if os.path.exists(p):
            return p
        self.fetch(f"https://ddragon.leagueoflegends.com/cdn/img/champion/splash/{c['icon']}_0.jpg", p, "splash")
        return None

    def profile_icon(self, pid, size):
        key = ("pf", pid, size)
        if key in self.icons:
            return self.icons[key]
        p = nucleo.ruta("profileicons", f"{pid}.png")
        if not os.path.exists(p):
            if nucleo.DD_VERSION:
                self.fetch(f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/profileicon/{pid}.png", p)
            return None
        try:
            S = size * 2
            im = Image.open(p).convert("RGBA").resize((S, S), Image.LANCZOS)
            mask = Image.new("L", (S, S), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, S - 1, S - 1), fill=255)
            out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            out.paste(im, (0, 0), mask)
            self.icons[key] = ctk.CTkImage(light_image=out, dark_image=out, size=(size, size))
            return self.icons[key]
        except Exception:
            return None

    def emblem(self, tier_key, size):
        key = ("em", tier_key, size)
        if key in self.icons:
            return self.icons[key]
        p = nucleo.ruta("emblems", f"{tier_key.lower()}.png")
        if not os.path.exists(p):
            self.fetch("https://raw.communitydragon.org/latest/plugins/rcp-fe-lol-static-assets/global/default/images/"
                       f"ranked-emblem/emblem-{tier_key.lower()}.png", p)
            return None
        try:
            im = Image.open(p).convert("RGBA")
            im = im.crop(im.getbbox() or (0, 0, *im.size))
            im.thumbnail((size * 2, size * 2), Image.LANCZOS)
            self.icons[key] = ctk.CTkImage(light_image=im, dark_image=im, size=(im.width // 2, im.height // 2))
            return self.icons[key]
        except Exception:
            return None
