"""«En vivo» de la pestaña Partida: una tira compacta arriba (reloj, balance de bajas y oro, objetivos, lo que te conviene comprar) y, plegable
debajo de tu build, los diez jugadores emparejados por línea (datos de live.summarize).

La vista se construye UNA vez y después solo se actualizan textos, barras e iconos que han cambiado (`LiveView.update`): repintarla entera cada
pocos segundos parpadeaba y hacía perder el sitio. Los datos salen de la API local del juego (los de la tabla de puntuación).
"""
import re
import tkinter as tk

import customtkinter as ctk

import builds
import live
import asesor
import nucleo
import observador
import shopping
import ui_vs
from ui_build import _item
from ui_kit import PAL

NEUTRAL = "#8fa0b4"
LANES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}
OBJECTIVES = (("towers", "Torres"), ("inhibs", "Inhib."), ("dragons", "Dragones"), ("heralds", "Heraldo"), ("grubs", "Larvas"), ("barons", "Barón"))


def _rows(snap):
    """(tuyos, rivales, ¿se sabe cuál es tu equipo?, clave de tu equipo, clave del rival)."""
    me = snap.get("me_team") or ""
    mine_t = me or "ORDER"
    other_t = "CHAOS" if mine_t == "ORDER" else "ORDER"
    return ([p for p in snap["players"] if p["team"] == mine_t], [p for p in snap["players"] if p["team"] == other_t], bool(me), mine_t, other_t)


# ---------- lo que te conviene comprar ----------
def _my_build(ui, snap, plan):
    """(tú en el resumen, build de la web de tu campeón en tu línea) o None si no se puede saber: sin plan de la Grieta, sin catálogo de objetos,
    sin saber quién eres o build aún sin cargar. Lo comparten la siguiente compra y el objeto contra los rivales."""
    if not plan or not plan.get("cid") or plan.get("kind") not in (None, "sr") or plan["cid"] not in ui.champs or not ui.items:
        return None
    lane = LANES.get(plan.get("role") or "")
    yo = next((p for p in snap["players"] if p["me"]), None)
    if not lane or not yo or (yo.get("cid") and yo["cid"] != plan["cid"]):   # el plan es de otra partida (se abrió LOL-E con la partida ya en marcha): no se aplica su build
        return None
    opp = plan.get("opp") or 0
    st = builds.peek(builds.request(nucleo.CACHE, ui.champs[plan["cid"]], lane, ui.champs[opp] if opp in ui.champs else None))
    return (yo, st[1]) if st[0] == "ok" else None


_memo = {"snap": None, "key": None, "val": None}   # la misma lectura se consulta dos veces (aviso sonoro y pantalla): se calcula una

# Lo que has decidido sobre tus compras en ESTA partida (se olvida al cambiar de campeón o empezar otra): el objeto elegido a mano y los saltados.
CHOICE = {"cid": 0, "t": 0.0, "pin": 0, "skip": [], "pin_n": None}


def reset_choice(cid=0):
    CHOICE.update(cid=cid, t=0.0, pin=0, skip=[], pin_n=None)


def pin_vigente(inventory, items):
    """El objeto que fijaste a mano, o 0 si dejó de valer: si después de fijarlo terminas otro objeto (2.200 o más de oro), te has ido por otro camino
    y la ventana no se queda pidiendo el fijado hasta que lo compres. Ver `CHOICE['pin_n']` (cuántos terminados llevabas al fijarlo)."""
    if not CHOICE["pin"]:
        CHOICE["pin_n"] = None
        return 0
    hechos = sum(1 for i in set(shopping.norm(x, items) for x in inventory or [] if x)
                 if int((items.get(i) or {}).get("g") or 0) >= shopping.COMPLETO and "Boots" not in (items.get(i) or {}).get("t", []) and not shopping.is_quest(i, items))
    if CHOICE.get("pin_n") is None:
        CHOICE["pin_n"] = hechos
    elif hechos > CHOICE["pin_n"]:
        CHOICE["pin"], CHOICE["pin_n"] = 0, None
    return CHOICE["pin"]


def _choice(snap, plan):
    cid, t = (plan or {}).get("cid") or 0, snap.get("t") or 0
    if cid != CHOICE["cid"] or t < CHOICE["t"] - 60:   # otro campeón, o el reloj ha vuelto atrás: es otra partida
        reset_choice(cid)
    CHOICE["t"] = t
    return CHOICE


def buy_hint(ui, snap, plan):
    ch = _choice(snap, plan)
    key = ((plan or {}).get("opp"), ch["pin"], tuple(ch["skip"]))
    if _memo["snap"] is snap and _memo["key"] == key and _memo["val"]:
        return _memo["val"]
    val = _buy_hint(ui, snap, plan)
    if val:
        observador.compra(val)   # no hace nada salvo con LOLE_OBSERVAR=1
    if val:   # un None (build aún sin cargar) no se recuerda: se reintenta en la siguiente consulta
        _memo.update(snap=snap, key=key, val=val)
    return val


def _buy_hint(ui, snap, plan):
    """(frase, id del objeto, ¿puedes pagarlo ya?, siguientes, aparcados) con tu siguiente compra según tu build de la web, lo que llevas y lo que hayas elegido,
    o None si no se puede saber (sin plan de la Grieta, build aún sin cargar, catálogo sin recetas, nada que proponer)."""
    try:
        mine = _my_build(ui, snap, plan)
        if not mine:
            return None
        yo, st = mine
        order, slots = shopping.build_plan(st.get("items") or {}, lambda i: "Boots" in (ui.items.get(i) or {}).get("t", []), lambda i: shopping.is_quest(i, ui.items),
                                           lambda i: shopping.base_boots(i, ui.items), st.get("stats"))
        res = shopping.next_purchase(order, yo["items"], int(snap.get("gold") or 0), ui.items, CHOICE["skip"], pin_vigente(yo["items"], ui.items),
                                     shopping.candidate_pool(ui.items, st), slots, st.get("palette") or ())
        if not res:
            return None
        ini = inicio_hint(st, yo["items"], snap, ui.items, res)
        if ini:
            return ini
        return (shopping.describe(res, ui.items, yo["items"]), res["id"], res["affordable"], res["upcoming"], res["parked"], res.get("alts") or [],
                (res.get("piece") or (0,))[0])   # el 7.º: la pieza que ya puedes pagar si no te llega para el objeto entero (0 si no)
    except Exception:
        nucleo.log_exc("Siguiente compra")
        return None


INICIO_HASTA = 150   # segundos de partida durante los que, sin ningún objeto de salida, se propone antes el de salida que el primer objeto grande


def inicio_hint(st, inventario, snap, items, res):
    """Al empezar (los primeros 2:30) y sin ninguno de los objetos de salida de tu build: «Empieza con…», y no el primer objeto grande con 2.800 de oro por
    delante. Mismo formato que la compra normal, nunca «ya puedes pagarlo» (no debe sonar el aviso de compra al salir de la fuente). None si no toca."""
    inicio = [i for i in ((st or {}).get("items") or {}).get("start") or [] if i in (items or {})]
    if not inicio or (snap.get("t") or 0) >= INICIO_HASTA:
        return None
    mios = {shopping.norm(i, items) for i in inventario or [] if i}
    if any(shopping.norm(i, items) in mios for i in inicio):
        return None
    nombres = " + ".join(dict.fromkeys(items[i].get("n", "?") for i in inicio))
    return (f"Empieza con tu objeto de salida: {nombres}. Con el oro que te queda, centinelas y pociones.", inicio[0], False,
            [res["id"]] + list(res["upcoming"] or [])[:3], res["parked"], [])


def counter_hint(ui, snap, plan, other):
    """(frase, id) con UN objeto contra lo que llevan los rivales (de los que más se compran con tu campeón), o None. Ver shopping.counter_item."""
    try:
        mine = _my_build(ui, snap, plan)
        if not mine:
            return None
        yo, st = mine
        minimo = 2500 if (snap.get("t") or 0) >= 720 else 4500   # hasta el minuto 12 lo que llevan son componentes sueltos (Doran, espada larga): no dicen qué daño harán
        res = shopping.counter_item(live.itemization(other, ui.items), shopping.candidate_pool(ui.items, st), ui.items, yo["items"], minimo)
        return (f"{res['why']} Opción de tu build: {ui.items[res['id']]['n']}.", res["id"]) if res else None
    except Exception:
        nucleo.log_exc("Objeto contra los rivales")
        return None


# ---------- piezas que se actualizan en sitio ----------
class BarRow:
    """Un reparto visual entre tu equipo y el rival: tus cifras a la izquierda, las suyas a la derecha y una barra partida en proporción."""
    H = 30

    def __init__(self, ui, parent, title, width):
        self.ui, self.W, self.sx = ui, width, ui.scale_px()
        self.title = title
        self.cv = tk.Canvas(parent, width=int(width * self.sx), height=int(self.H * self.sx), bg=ui.bg(parent), highlightthickness=0, bd=0)
        S = lambda v: int(v * self.sx)
        dim = ui.hexm(PAL["dim"])
        self.left_bar = self.cv.create_rectangle(0, S(20), 0, S(27), fill=NEUTRAL, outline="")
        self.right_bar = self.cv.create_rectangle(0, S(20), S(width), S(27), fill=NEUTRAL, outline="")
        self.cv.create_line(S(width / 2), S(18), S(width / 2), S(29), fill=ui.hexm(PAL["dim"]), width=1)   # la marca del 50 %: se ve de un vistazo quién va por delante
        self.t_left = self.cv.create_text(0, S(8), text="", anchor="w", fill=ui.hexm(PAL["fg"]), font=ui.tkf(12, True, False))
        self.t_right = self.cv.create_text(S(width), S(8), text="", anchor="e", fill=ui.hexm(PAL["fg"]), font=ui.tkf(12, True, False))
        self.t_title = self.cv.create_text(S(width / 2), S(8), text=title, anchor="center", fill=dim, font=ui.tkf(10, False, False))
        self.last = None

    def update(self, a, b, fmt, ca, cb, missing=False, note="rivales sin ver", fmt_b=None):
        """`missing`: faltan datos del rival; se enseña tu cifra, la suya como «?» y la barra sin repartir."""
        fmt_b = fmt_b or fmt
        key = (a, b, fmt(a), fmt_b(b), ca, cb, missing, note)
        if key == self.last:
            return
        self.last = key
        S = lambda v: int(v * self.sx)
        total = a + b
        frac = a / total if total else 0.5
        if total:
            frac = min(0.96, max(0.04, frac))
        x = S(self.W * frac)
        mine_on, other_on = a >= b, b >= a
        self.cv.coords(self.left_bar, 0, S(20), x, S(27))
        self.cv.coords(self.right_bar, x, S(20), S(self.W), S(27))
        self.cv.itemconfigure(self.left_bar, fill=ca)
        self.cv.itemconfigure(self.right_bar, fill=cb)
        fg, dim = self.ui.hexm(PAL["fg"]), self.ui.hexm(PAL["dim"])
        lead_a = ca if a > b and ca != NEUTRAL else fg   # el que va por delante, con el color de su lado (verde el tuyo, rojo el rival)
        lead_b = cb if b > a and cb != NEUTRAL else fg
        self.cv.itemconfigure(self.t_left, text=fmt(a), fill=lead_a if mine_on else dim)
        self.cv.itemconfigure(self.t_right, text=fmt_b(b), fill=lead_b if other_on else dim)
        self.cv.itemconfigure(self.t_title, text=self.title + (f" · {note}" if missing else ""))
        if missing:
            self.cv.coords(self.left_bar, 0, S(20), S(self.W), S(27))
            self.cv.coords(self.right_bar, S(self.W), S(20), S(self.W), S(27))
            self.cv.itemconfigure(self.left_bar, fill=NEUTRAL)
            self.cv.itemconfigure(self.t_left, fill=fg)
            self.cv.itemconfigure(self.t_right, text="?", fill=dim)


class Hint:
    """Una fila «icono + frase» que se muestra solo cuando hay algo que decir y cambia de icono solo si cambia el objeto."""

    def __init__(self, ui, parent, wrap):
        self.ui, self.wrap = ui, wrap
        self.row = ui.frame(parent)
        self.icon_host = ui.frame(self.row)
        self.icon_host.pack(side="left")
        self.text = ui.lbl(self.row, "", 11, "fg", True, anchor="w", justify="left", wraplength=wrap)
        self.text.pack(side="left", padx=8)
        self.iid, self.shown, self.last = None, False, None

    def set(self, value, bold=True):
        """value: (frase, id de objeto[, ¿ya te llega el oro?]) o None. Con el tercer dato en True el texto sale en verde: se lee por color que ya puedes comprarlo."""
        if value == self.last:
            return
        self.last = value
        if not value:
            if self.shown:
                self.row.pack_forget()
                self.row.master.configure(height=1)
                self.shown = False
            return
        if value[1] != self.iid:
            for w in self.icon_host.winfo_children():
                w.destroy()
            _item(self.ui, self.icon_host, value[1], 26)
            self.iid = value[1]
        self.text.configure(text=value[0], fg=self.ui.hexm(PAL["good" if len(value) > 2 and value[2] else "fg"]))
        if not self.shown:
            self.row.pack(fill="x", pady=(8, 0))
            self.shown = True


class NextSteps:
    """Bajo la siguiente compra: los objetos que vienen después (pulsar uno lo pone como objetivo) y «Saltar este». Así puedes irte por otro camino
    sin que la pantalla se quede en un objeto que no vas a comprar."""

    def __init__(self, ui, parent, changed):
        self.ui, self.changed = ui, changed
        self.row = ui.frame(parent)
        self.last, self.shown = None, False

    def set(self, buy):
        """buy: lo que devuelve `buy_hint` o None."""
        current, upcoming, parked = (buy[1], tuple(buy[3]), tuple(buy[4])) if buy else (0, (), ())
        alts = tuple(tuple(a) for a in buy[5]) if buy and len(buy) > 5 else ()
        undo = bool(CHOICE["pin"] or CHOICE["skip"])
        sig = (current, upcoming, parked, undo, alts)
        if sig == self.last:
            return
        self.last = sig
        ui = self.ui
        for w in self.row.winfo_children():
            w.destroy()
        if not current and not undo:
            if self.shown:
                self.row.pack_forget()
                self.row.master.configure(height=1)
                self.shown = False
            return
        line = ui.frame(self.row)
        line.pack(anchor="w")
        if upcoming:
            ui.lbl(line, "Después:", 10, "dim").pack(side="left", padx=(0, 8))
            for iid in upcoming:
                box = ui.frame(line)
                box.pack(side="left", padx=(0, 4))
                _item(ui, box, iid, 24)
                ui.clickable(box, lambda i=iid: self.choose(i))
        elif not current:
            ui.lbl(line, "No quedan más objetos en tu build.", 10, "dim").pack(side="left")
        for text, cmd, on in (("Saltar este", lambda: self.skip(current), bool(current)), ("Volver al orden", self.reset, undo)):
            if on:
                ctk.CTkButton(line, text=text, width=0, height=24, corner_radius=7, font=ui.font(10), fg_color=PAL["card"], border_width=1,
                              border_color=PAL["edge"], text_color=PAL["fg"], hover_color=PAL["border"], command=cmd).pack(side="left", padx=(8, 0))
        if alts:   # el mismo hueco de la build admite otros objetos casi igual de buenos: pulsar uno lo pone como objetivo
            otra = ui.frame(self.row)
            otra.pack(anchor="w", pady=(4, 0))
            ui.lbl(otra, "O también:", 10, "dim").pack(side="left", padx=(0, 8))
            for iid, wr, games in alts:
                box = ui.frame(otra)
                box.pack(side="left", padx=(0, 12))
                _item(ui, box, iid, 24)
                dato = f" · {wr:.1f} % · {games:,} partidas".replace(",", ".") if games else ""
                ui.lbl(box, f"{(ui.items.get(iid) or {}).get('n', '')}{dato}", 10, "dim").pack(side="left", padx=(4, 0))
                ui.clickable(box, lambda i=iid: self.choose(i))
        if parked:   # piezas compradas para tenerlas ya: no mandan en la sugerencia, pero se recuerda lo que cuesta terminarlas
            half = ui.frame(self.row)
            half.pack(anchor="w", pady=(4, 0))
            ui.lbl(half, "A medias:", 10, "dim").pack(side="left", padx=(0, 8))
            for iid, left in parked:
                box = ui.frame(half)
                box.pack(side="left", padx=(0, 12))
                _item(ui, box, iid, 24)
                ui.lbl(box, f"{(ui.items.get(iid) or {}).get('n', '')}: faltan {left}", 10, "dim").pack(side="left", padx=(4, 0))
                ui.clickable(box, lambda i=iid: self.choose(i))
        if not self.shown:
            self.row.pack(anchor="w", pady=(8, 0))
            self.shown = True

    def choose(self, iid):
        CHOICE["pin"], CHOICE["pin_n"] = iid, None
        CHOICE["skip"] = [i for i in CHOICE["skip"] if i != iid]
        self.changed()

    def skip(self, iid):
        CHOICE["pin"] = 0
        if iid not in CHOICE["skip"]:
            CHOICE["skip"].append(iid)
        self.changed()

    def reset(self):
        CHOICE.update(pin=0, skip=[])
        self.changed()


class Duel:
    """Tú frente a tu rival de línea: su icono, nombre y marcador, y dos barras (nivel y oro en objetos) como las de los equipos."""

    def __init__(self, ui, parent, width, side_by_side):
        self.ui = ui
        self.box = ui.frame(parent)
        head = ui.frame(self.box)
        head.pack(fill="x", pady=(0, 2))
        self.icon_host = ui.frame(head)
        self.icon_host.pack(side="left", padx=(0, 8))
        self.name = ui.lbl(head, "", 11, "fg", True, anchor="w")
        self.name.pack(side="left")
        self.note = ui.lbl(head, "", 11, "dim", True, anchor="w")
        self.note.pack(side="left", padx=(12, 0))
        strip = ui.frame(self.box)   # la franja: tres diferencias con su color, en una sola fila (las barras tres veces repetidas ocupaban medio panel)
        strip.pack(fill="x", pady=(2, 0))
        self.cells = []
        self.titles = []
        for title in ("Nivel", "Súbditos", "Oro en objetos"):
            cell = ui.frame(strip)
            cell.pack(side="left", padx=(0, 24))
            self.titles.append(ui.lbl(cell, title, 10, "dim"))
            self.titles[-1].pack(side="left", padx=(0, 8))
            val = ui.lbl(cell, "", 13, "fg", True)
            val.pack(side="left")
            self.cells.append(val)
        bars = ui.frame(self.box)   # las barras ya no se enseñan: se siguen creando para no tocar el resto del cálculo, pero sin colocar
        per = 3 if side_by_side and width >= 600 else 2 if side_by_side else 1   # cuántas barras caben en una fila
        w = max(180, (width - 16 * (per - 1)) // per)
        made, row = [], None
        for i, title in enumerate(("Nivel", "Súbditos", "Oro en objetos")):
            if i % per == 0:
                row = ui.frame(bars)
                row.pack(fill="x", pady=(2 if i else 0, 0))
            made.append(BarRow(ui, row, title, w))
            made[-1].cv.pack(side="left", padx=(0, 16))
        self.level, self.cs, self.gold = made
        self.cid, self.shown = None, False

    def set(self, pair, cid=0, apoyo=False):
        """pair: (tú, rival) de `live.duel`, o None. Un apoyo no juega por los súbditos ni por el nivel: se le enseña la visión y las asistencias frente a su rival."""
        if not pair:
            if self.shown:
                self.box.pack_forget()
                self.box.master.configure(height=1)
                self.shown = False
            return
        ui = self.ui
        yo, rival = pair
        if cid != self.cid:
            for w in self.icon_host.winfo_children():
                w.destroy()
            ui.champ(self.icon_host, cid, 26, False, ui.hexm(PAL["bad"])).pack()
            self.cid = cid
        name = ui.champs.get(cid, {}).get("name", "")
        self.name.configure(text=f"Tú contra {name or 'tu rival directo'}  ·  {rival['k']}/{rival['d']}/{rival['a']}")
        note = live.duel_note(yo, rival)
        self.note.configure(text=note, fg=ui.hexm(PAL["good" if live.duel_note_good(note) else "bad"]))
        good, bad = ui.hexm(PAL["good"]), ui.hexm(PAL["bad"])
        dim = ui.hexm(PAL["dim"])
        vis = apoyo and yo.get("ward") is not None and rival.get("ward") is not None
        for t, txt in zip(self.titles, ("Visión", "Asistencias", "Oro en objetos") if vis else ("Nivel", "Súbditos", "Oro en objetos")):
            t.configure(text=txt)
        mid = ((self.cells[0], round(yo["ward"]), round(rival["ward"]), str), (self.cells[1], yo["a"], rival["a"], str)) if vis else \
              ((self.cells[0], yo["level"], rival["level"], str), (self.cells[1], yo["cs"], rival["cs"], str))
        for cell, mine, theirs, fmt in mid + ((self.cells[2], yo["value"], rival["value"], live.money),):
            d = mine - theirs
            if cell is self.cells[2] and not rival["value"]:
                cell.configure(text="sin ver", fg=dim)
            else:
                cell.configure(text=("=" if d == 0 else ("+" if d > 0 else "−") + fmt(abs(d))), fg=dim if d == 0 else good if d > 0 else bad)
        if not self.shown:
            self.box.pack(fill="x", pady=(8, 0))
            self.shown = True


class PlayerCell:
    """Un jugador: icono, KDA, farmeo, oro en objetos (con una barra) y sus objetos. `side`: «L» el icono a la izquierda, «R» a la derecha."""

    def __init__(self, ui, parent, side, width, max_ref):
        self.ui, self.side, self.max_ref = ui, side, max_ref
        self.frame = ui.frame(parent)
        left = side == "L"
        self.icon_host = ui.frame(self.frame)
        self.icon_host.pack(side="left" if left else "right", padx=(0, 8) if left else (8, 0))
        self.body = ui.frame(self.frame)
        self.body.pack(side="left" if left else "right", fill="x", expand=True)
        al = "w" if left else "e"
        self.name = ui.lbl(self.body, "", 11, "fg", True, anchor=al)
        self.name.pack(anchor=al, fill="x")
        self.stats = ui.lbl(self.body, "", 10, "dim", anchor=al)
        self.stats.pack(anchor=al, fill="x")
        self.items_host = ui.frame(self.body)
        self.items_host.pack(anchor=al, pady=(2, 0))
        sx = ui.scale_px()
        self.bar_w = int(max(60, width) * sx)
        self.bar = tk.Canvas(self.body, width=self.bar_w, height=int(4 * sx), bg=ui.bg(self.body), highlightthickness=0, bd=0)
        self.bar.pack(anchor=al, pady=(4, 0))
        self.bar_rect = self.bar.create_rectangle(0, 0, 0, int(4 * sx), fill=NEUTRAL, outline="")
        self.cid, self.items, self.sig = None, None, None

    def update(self, p, color, me, rival):
        ui = self.ui
        sig = (p["cid"], p["level"], p["k"], p["d"], p["a"], p["cs"], int(p.get("ward") or 0), p["dead"], int(p["respawn"]), tuple(p["items"]), p["value"], color, me, rival)
        if sig == self.sig:
            return
        self.sig = sig
        if p["cid"] != self.cid:
            for w in self.icon_host.winfo_children():
                w.destroy()
            if p["cid"] in ui.champs:
                ui.champ(self.icon_host, p["cid"], 34, False, NEUTRAL if p["dead"] else color).pack()
            else:
                ui.lbl(self.icon_host, "?", 12, "dim").pack()
            self.cid = p["cid"]
        name = ui.champs.get(p["cid"], {}).get("name") or p["name"]
        tag = "  (tú)" if me else "  · tu rival" if rival else ""
        self.name.configure(text=name + tag, fg=ui.hexm(PAL["dim"] if p["dead"] else PAL["fg"]))
        resp = f"   ↻ {int(p['respawn'])} s" if p["dead"] else ""
        self.stats.configure(text=f"Nv {p['level']} · {p['k']}/{p['d']}/{p['a']} · {p['cs']} cs · {int(p.get('ward') or 0)} visión{resp}",
                             fg=ui.hexm(PAL["warn"] if p["dead"] else PAL["dim"]))
        if tuple(p["items"]) != self.items:
            for w in self.items_host.winfo_children():
                w.destroy()
            for iid in p["items"][:7]:
                _item(ui, self.items_host, iid, 20)
            self.items = tuple(p["items"])
        ref = max(1, self.max_ref())
        self.bar.coords(self.bar_rect, 0, 0, int(self.bar_w * min(1.0, p["value"] / ref)), int(4 * ui.scale_px()))
        self.bar.itemconfigure(self.bar_rect, fill=color)


class LiveView:
    """Lo que ve el jugador durante la partida. `strip` es la tira compacta (va arriba); los diez jugadores van en un pliegue (`detail`).
    Se llama a `update(snap, opp_cid, plan)` con cada lectura nueva; solo cambia lo que ha cambiado."""

    def __init__(self, ui, strip, detail, width, compact=False, kind="sr"):
        self.ui, self.width, self.compact = ui, width, compact
        self.snap, self.opp, self.plan = None, 0, None
        self.cells = {}
        self.board_built = False
        W = max(200, min(width - 130, 980))   # con holgura para el relleno de las tarjetas: a 560 px las cifras de la derecha de las barras salían cortadas
        card = tk.Frame(strip, bg=ui.hexm(PAL["card2"]))
        card.pack(fill="x")
        ui.reg("vivo.tira", card)
        box = tk.Frame(card, bg=ui.hexm(PAL["card2"]))
        box.pack(fill="x", padx=12, pady=8 if compact else 12)
        head = ui.frame(box)
        head.pack(fill="x")
        self.clock = ui.lbl(head, "EN VIVO", 10, "fg", True)
        self.clock.pack(side="left")
        self.state = ui.lbl(head, "", 10, "dim", True)   # cómo va la partida de un vistazo: «Vais por delante», «Igualada» o «Vais por detrás»
        self.state.pack(side="left", padx=(12, 0))
        ui.tip(self.state, "Se calcula con las bajas, el oro en objetos y las torres de los dos equipos (la diferencia tiene que ser clara).")
        self.gold = ui.lbl(head, "", 10, "dim")
        self.gold.pack(side="right")
        if compact and W >= 480:   # las dos barras lado a lado (si caben) y los objetivos en una sola línea
            bars = ui.frame(box)
            bars.pack(fill="x", pady=(4, 0))
            self.bar_kills = BarRow(ui, bars, "Bajas", max(200, W // 2 - 12))
            self.bar_kills.cv.pack(side="left", padx=(0, 16))
            self.bar_gold = BarRow(ui, bars, "Oro en objetos", max(200, W // 2 - 12))
            self.bar_gold.cv.pack(side="left")
        else:
            self.bar_kills = BarRow(ui, box, "Bajas", W)
            self.bar_kills.cv.pack(anchor="w", pady=(8, 0))
            self.bar_gold = BarRow(ui, box, "Oro en objetos", W)
            self.bar_gold.cv.pack(anchor="w", pady=(2, 0))
        objs = ui.frame(box)
        ui.reg("vivo.objetivos", objs)
        if kind != "other":   # Arena y demás modos «otros»: sin torres, dragones ni barón que contar
            objs.pack(fill="x", pady=(4 if compact else 8, 0))
        self.obj, self.obj_title = {}, {}
        compact_obj = self.compact_obj = compact and width >= 540   # en una línea solo si cabe; si no, título arriba (no se recorta «Barón»)
        self.objectives = OBJECTIVES[:2] if kind == "aram" else OBJECTIVES   # en ARAM solo hay torres e inhibidores: sin dragón, larvas, Heraldo ni Barón
        for key, title in self.objectives:
            cell = ui.frame(objs)
            cell.pack(side="left", expand=True, fill="x")
            if not compact_obj:
                ui.lbl(cell, title, 10, "dim").pack()
            self.obj_title[key] = title
            self.obj[key] = ui.lbl(cell, f"{title} 0·0" if compact_obj else "0 · 0", 11 if compact_obj else 12, "dim", True)
            self.obj[key].pack()
        wrap = max(220, width - 150)
        slots = [ui.frame(box) for _ in range(5)]   # huecos fijos y en orden: lo que aparece o desaparece no cambia el lugar de lo demás
        for s in slots:
            s.pack(fill="x")
        self.buy = Hint(ui, slots[0], wrap)
        ui.reg("vivo.objeto", self.buy.row)
        self.steps = NextSteps(ui, slots[0], self._rebuy)
        self.counter = Hint(ui, slots[1], wrap)
        self.duel = Duel(ui, slots[2], W, compact and W >= 480)
        both = 2 * max(200, W // 2 - 12) + 16 if compact and W >= 480 else W   # lo mismo que ocupan las dos barras de arriba
        self.damage = BarRow(ui, slots[3], "Daño rival según sus objetos", both)
        self.damage_on = False
        self.threat_row = ui.frame(slots[3])   # los rivales que van fed: detrás de la barra de daño y antes de lo demás
        self.threat_row.pack(anchor="w", fill="x")
        self.threat_key = None
        self.reading = ui.lbl(slots[3], "", 10, "dim", anchor="w", justify="left", wraplength=max(240, width - 110))
        self.timer = ui.lbl(slots[4], "", 11, "fg", True, anchor="w", justify="left", wraplength=max(240, width - 110))
        first = bars if (compact and W >= 480) else self.bar_kills.cv   # lo que hay que hacer (compra y avisos) va antes que los marcadores
        for i in (0, 4):
            slots[i].pack_forget()
            slots[i].pack(fill="x", before=first)
        self.glance = None
        self.reading_on = self.timer_on = False
        self.summary = ""
        # en la Grieta y en partida no hay tablero de los diez (en el juego se ven mejor): solo la franja; en los demás modos, sí
        self.fold = None if detail is None else ui_vs.collapsible(ui, detail, "Los 10 jugadores en directo" if kind != "other" else "Todos los jugadores en directo", "nivel, objetos y oro de cada uno", "live_board", self._fill_board, open_=False)

    # ---- tablero de los diez ----
    def _fill_board(self, c):
        ui = self.ui
        self.board_built = True
        self.cells = {}
        pair = self.width >= 900
        mine_n = len(_rows(self.snap)[0]) if self.snap else 5
        other_n = len(_rows(self.snap)[1]) if self.snap else 5
        maxref = lambda: max([p["value"] for p in (self.snap or {"players": []})["players"]] + [1])
        cw = max(180, (self.width - 150) // 2 - 20) if pair else max(240, self.width - 150)
        self.board = ui.frame(c)
        self.board.pack(fill="x")
        if pair:
            for i in range(max(mine_n, other_n)):
                row = ui.frame(self.board)
                row.pack(fill="x", pady=4)
                row.grid_columnconfigure(0, weight=1, uniform="lv")
                row.grid_columnconfigure(1, weight=1, uniform="lv")
                for col, (key, side) in enumerate((("mine", "L"), ("other", "R"))):
                    cell = PlayerCell(ui, row, side, cw, maxref)
                    cell.frame.grid(row=0, column=col, sticky="ew", padx=8)
                    self.cells[(key, i)] = cell
        else:
            for key, n, title in (("other", other_n, "RIVALES"), ("mine", mine_n, "TU EQUIPO")):
                ui.lbl(self.board, title, 10, "dim", True, anchor="w").pack(anchor="w", pady=(8, 2))
                for i in range(n):
                    cell = PlayerCell(ui, self.board, "L", cw, maxref)
                    cell.frame.pack(fill="x", pady=4)
                    self.cells[(key, i)] = cell
        if self.snap:
            self._update_board(self.snap)

    def _update_board(self, snap):
        mine, other, known, kmine, kother = _rows(snap)
        c_mine = self.ui.hexm(PAL["good"]) if known else NEUTRAL
        c_other = self.ui.hexm(PAL["bad"]) if known else NEUTRAL
        opp = self.opp
        for key, lst, color in (("mine", mine, c_mine), ("other", other, c_other)):
            for i, p in enumerate(lst):
                cell = self.cells.get((key, i))
                if cell is not None:
                    cell.update(p, color, p["me"], bool(opp) and key == "other" and p["cid"] == opp)

    # ---- actualización ----
    def update(self, snap, opp_cid=0, plan=None):
        ui = self.ui
        self.snap, self.opp, self.plan = snap, opp_cid, plan
        mine, other, known, kmine, kother = _rows(snap)
        c_mine = ui.hexm(PAL["good"]) if known else NEUTRAL
        c_other = ui.hexm(PAL["bad"]) if known else NEUTRAL
        self.clock.configure(text=f"EN VIVO  ·  {live.clock(snap['t'])}")
        st = live.game_state(snap) if known and snap.get("mode") != "CHERRY" else None   # Arena: ocho duetos, sin torres ni dragones: «vais por delante» no significa nada
        self.state.configure(text=f"{ {'good': '▲', 'bad': '▼'}.get(st[1], '=') }  {st[0]}" if st else "", fg=ui.hexm(PAL[st[1]]) if st else ui.hexm(PAL["dim"]))
        self.gold.configure(text=f"Tu oro: {snap['gold']}" if snap.get("gold") else "")
        teams = snap["teams"]
        a, b = teams.get(kmine, {}), teams.get(kother, {})
        self.bar_kills.update(a.get("kills", 0), b.get("kills", 0), str, c_mine, c_other)
        self.bar_gold.update(a.get("value", 0), b.get("value", 0), live.money, c_mine, c_other, known and live.unseen(snap["players"], kother))
        good, bad, dim = ui.hexm(PAL["good"]), ui.hexm(PAL["bad"]), ui.hexm(PAL["dim"])
        for key, _title in self.objectives:
            va, vb = a.get(key, 0), b.get(key, 0)
            self.obj[key].configure(text=f"{self.obj_title[key]} {va}·{vb}" if self.compact_obj else f"{va} · {vb}", fg=(good if known else ui.hexm(PAL["fg"])) if va > vb else (bad if known else ui.hexm(PAL["fg"])) if vb > va else dim)
        self._rebuy()
        counter, buy = counter_hint(ui, snap, plan, other), buy_hint(ui, snap, plan)
        if counter and buy and counter[1] == buy[1]:   # ya es tu siguiente compra: no se dice dos veces
            counter = None
        elif counter:   # el reparto exacto ya está en la barra de daño
            counter = (re.sub(r" \(\d+ %\)", "", counter[0]), counter[1])
        self.counter.set(counter)
        pareja = live.duel(snap, opp_cid)
        goal = live.cs_goal_note(*(live.duel(snap, opp_cid) or (None, None)), snap["t"] / 60, (plan or {}).get("role") or "")
        me_ = next((p for p in snap.get("players", []) if p.get("me")), None)
        sight = live.vision_note(me_, snap["t"] / 60, (plan or {}).get("role") or "") if snap.get("mode") == "CLASSIC" else ""   # sin centinelas fuera de la Grieta
        pair = live.duel(snap, opp_cid) or (None, None)
        spike = live.level_note(*pair, snap["t"] / 60, (plan or {}).get("role") or "")
        recall = live.recall_note(snap, bool(buy and buy[2]))
        aviso = " ".join(x for x in (goal, spike, sight, recall, live.window_note(snap), live.sin_repetir(recall, live.timers(snap))) if x)
        self.glance = {"t": snap.get("t") or 0, "compra": buy[0] if buy else "", "lista": bool(buy and buy[2]), "aviso": aviso}   # lo lee la vista rápida (ui_vistazo)
        self._text(self.timer, "timer_on", aviso, 6)
        self.duel.set(pareja, opp_cid, (plan or {}).get("role") in ("SUPPORT", "UTILITY"))
        champ = ui.champs.get((plan or {}).get("cid"))
        items = live.itemization(other, ui.items or {})
        self._damage(live.damage_split(items))
        self._threats([p for p in live.threats(snap["players"], kother, 3) if not opp_cid or p["cid"] != opp_cid][:2])   # tu rival de línea ya está en su barra
        apoyo = (plan or {}).get("role") in ("SUPPORT", "UTILITY")   # un apoyo no pega lo bastante para que «le afecta poco» le diga algo útil
        frases = [f for f in live.reading(items, mine=0.0 if apoyo or not champ else asesor.lean(champ)) if not f.startswith("Daño del equipo rival")]   # va en barra
        if self.counter.last:   # la sugerencia ya dice qué acumulan: no se repite
            frases = [f for f in frases if not f.startswith("Acumulan")]
        self._text(self.reading, "reading_on", " ".join(frases) + "  (orientativo)" if frases else "", 6)
        if self.board_built:
            self._update_board(snap)

    def _threats(self, hot):
        """«Cuidado con»: los rivales que van muy por delante, con su icono y marcador. Solo se repinta si cambia algo."""
        ui = self.ui
        key = tuple((p["cid"], p["k"], p["d"], p["a"]) for p in hot)
        if key == self.threat_key:
            return
        self.threat_key = key
        for w in self.threat_row.winfo_children():
            w.destroy()
        if not hot:
            self.threat_row.configure(height=1)
            return
        ui.lbl(self.threat_row, "Cuidado con", 10, "dim", True).pack(side="left", padx=(0, 12), pady=(8, 0))
        for p in hot:
            ui.champ(self.threat_row, p["cid"], 24, False, ui.hexm(PAL["bad"])).pack(side="left", pady=(8, 0))
            ui.lbl(self.threat_row, f" {p['k']}/{p['d']}/{p['a']}  ", 11, "bad", True).pack(side="left", pady=(8, 0), padx=(2, 12))

    def _damage(self, split):
        """El reparto físico/mágico del equipo rival como barra; solo aparece cuando llevan oro suficiente para que signifique algo."""
        if split:
            self.damage.update(split[0], split[1], lambda v: f"{v} % físico", self.ui.hexm(PAL["warn"]), self.ui.hexm(PAL["info"]),
                               fmt_b=lambda v: f"{v} % mágico")
        if bool(split) == self.damage_on:
            return
        self.damage_on = bool(split)
        if split:
            self.damage.cv.pack(anchor="w", pady=(8, 0), before=self.threat_row)
        else:
            self.damage.cv.pack_forget()
            self.damage.cv.master.configure(height=1)

    def _rebuy(self):
        """La siguiente compra y lo que viene después; también al pulsar, sin esperar a la próxima lectura."""
        buy = buy_hint(self.ui, self.snap, self.plan)
        self.buy.set((buy[0], buy[1], bool(buy[2])) if buy else None)
        self.steps.set(buy)

    def _text(self, lab, flag, text, pady):
        """Etiqueta que se muestra solo si tiene texto; no se vuelve a empaquetar si ya estaba puesta."""
        on = bool(text)
        if text and lab.cget("text") != text:
            lab.configure(text=text)
        if on and not getattr(self, flag):
            lab.pack(anchor="w", pady=(pady, 0))
        elif not on and getattr(self, flag):
            lab.pack_forget()
            lab.master.configure(height=1)
        setattr(self, flag, on)

    def alive(self):
        try:
            return bool(self.clock.winfo_exists())
        except Exception:
            return False
