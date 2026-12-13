"""Panel de build: runas, hechizos, objetos y habilidades más usados (Lolalytics), con iconos y descripción al pasar el ratón."""
import tkinter as tk

import customtkinter as ctk

import builds
import opgg_builds
import lol_advisor as core
import nucleo
import runes as runemod
import itemtext
import shopping
import ui_opp
from ui_kit import PAL, ctl, ON_FILL

CACHE_DIR = nucleo.CACHE   # (en render() «core» es una lista de objetos)

SKILLS = {"q": "Q", "w": "W", "e": "E", "r": "R"}


def current_patch():
    """Parche del juego instalado, con la numeración pública (26.22). A nivel de módulo porque en render() «core» es otra cosa."""
    return nucleo.publico(nucleo.parche_juego())


def source_note(d, current="", now=None):
    """Nota de procedencia de una build: la fuente, el parche de sus datos y cuándo se leyeron. Si el parche es anterior al
    que tiene el juego, lo dice (cuando cambia el parche, la web tarda en tener datos nuevos). Sin parche no inventa ninguno."""
    import time as _t
    now = now or _t.time()
    partes = []
    if d.get("patch"):
        partes.append(f"parche {d['patch']}")
    if d.get("read"):
        dias = int((now - d["read"]) // 86400)
        partes.append("leída hoy" if dias <= 0 else "leída ayer" if dias == 1 else f"leída hace {dias} días")
    txt = "Fuente: Lolalytics (build más jugada" + (", " + ", ".join(partes) if partes else "") + ")."
    if d.get("stale"):
        txt += " No se pudo actualizar ahora: son los últimos datos guardados."
    if d.get("patch") and current and d["patch"] != current:
        if nucleo.orden(d["patch"]) < nucleo.orden(current):
            txt += f" Es de un parche anterior al actual ({current}): puede haber cambiado."
        else:
            txt += f" Es de un parche que aún no está en tu juego (tienes el {current})."
    return txt


def _ph(ui, parent, size):
    return ctk.CTkFrame(parent, width=size, height=size, corner_radius=6, fg_color=PAL["card2"], border_width=1, border_color=PAL["border"])


VIEWS = ["Más usada", "Variantes", "Situaciones"]


_VIEW = {}


def build_panel(ui, parent, cid, lane, enemy=None, width=520, ens=None, in_game=False, export=True, auto_runes=False, intro=None, al_final=False):
    """Devuelve un contenedor que se rellena solo cuando llegan los datos (sin bloquear la ventana).
    `ens`: composición del equipo rival (comp_stats) para marcar qué situaciones aplican ahora. `intro(marco)`: lo que va entre los botones de envío
    y la build (tu historial contra el rival): así los botones quedan a la vista."""
    box = ui.frame(parent)
    champs = ui.champs
    key = builds.request(nucleo.CACHE, champs[cid], lane, champs[enemy] if enemy else None)
    content = ui.frame(box)
    content.pack(fill="x")
    # la vista elegida se recuerda por campeón y línea: en la selección el panel se reconstruye con cada pick y volvía a "Más usada"
    state = {"n": 0, "m": 0, "view": _VIEW.get((cid, lane), VIEWS[0])}

    def again():
        """Vuelve a pintar mientras llega la segunda fuente (op.gg), sin bloquear la ventana."""
        if state["m"] < 40 and box.winfo_exists():
            state["m"] += 1
            box.after(900, paint)

    def setv(v):
        state["view"] = _VIEW[(cid, lane)] = v
        paint()

    def paint():
        if not box.winfo_exists():
            return
        st = builds.peek(key)
        ui.clear(content)
        if intro and st[0] != "ok":
            intro(content)
        if st[0] == "loading":
            ui.lbl(content, "Cargando la build…", 10, "dim").pack(anchor="w", pady=4)
            state["n"] += 1
            if state["n"] < 90:
                box.after(400, paint)
        elif st[0] == "error":
            ui.lbl(content, st[1], 10, "dim", anchor="w", justify="left", wraplength=max(200, width - 40)).pack(anchor="w", pady=4)
        else:
            d = st[1]
            rich = bool(d.get("stats") or d.get("palette"))
            cols = 3 if width >= 1500 else 2 if width >= 960 else 1
            auto = auto_runes and export and not in_game
            extras = []   # con `al_final` (ficha de campeón): primero la build; el envío y los rivales, debajo
            if auto:   # antes de pintar: vale con cualquier vista abierta
                auto_send(ui, box, champs, cid, d, (cid, lane, enemy))
            if not in_game and export:   # arriba del todo: en la selección es lo primero que se pulsa (durante la partida enviarlo ya no sirve)
                extras.append(lambda: export_row(ui, content, d, champs, cid, enemy, lane, build_blocks(ui, d, cid, lane, ens), auto=auto))
            if intro:   # tu historial contra el rival, entre los botones de envío y los enfrentamientos
                extras.append(lambda: intro(content))
            if lane:   # los peores y mejores enfrentamientos de este campeón en su línea
                extras.append(lambda: ui_opp.strip(ui, content, cid, lane, width, enemy=enemy or 0, folded=in_game).pack(fill="x", pady=(0, 8)))
            if not al_final:
                for poner in extras:
                    poner()
            if rich and cols > 1:
                # cabe en el ancho: se ven todas las vistas a la vez, en columnas
                grid = ui.frame(content)
                grid.pack(fill="x")
                cw = int((width - 28 * (cols - 1)) / cols)
                slots = []
                for k in range(cols):
                    s_ = ui.frame(grid)
                    s_.grid(row=0, column=k, sticky="nw", padx=(0 if k == 0 else 16, 0))
                    grid.columnconfigure(k, weight=1, uniform="bp")
                    slots.append(s_)
                render(ui, slots[0], d, champs, cid, enemy, cw, lane, again, in_game, send=export and not in_game, auto=auto)
                if d.get("stats"):
                    variants(ui, slots[1], d, champs, cid, cw, lane, again)
                situations(ui, slots[2] if cols == 3 else slots[0], d, champs, ens, cw)
                if al_final:
                    for poner in extras:
                        poner()
                return
            width1 = min(width, 720)
            if rich:
                ui.seg(content, VIEWS, state["view"], setv, height=26).pack(fill="x", pady=(0, 8))
            if state["view"] == "Variantes" and d.get("stats"):
                variants(ui, content, d, champs, cid, width1, lane, again)
            elif state["view"] == "Situaciones":
                situations(ui, content, d, champs, ens, width1)
            else:
                render(ui, content, d, champs, cid, enemy, width1, lane, again, in_game, send=export and not in_game, auto=auto)
            if al_final:
                for poner in extras:
                    poner()
    paint()
    return box


def _row(ui, parent, label):
    row = ui.frame(parent)
    row.pack(fill="x", pady=4)
    ui.lbl(row, label.upper(), 10, "dim", True, width=84, anchor="w").pack(side="left", anchor="n", pady=(4, 0))
    body = ui.frame(row)
    body.pack(side="left", fill="x", expand=True)
    return body


def is_boots(ui, iid):
    return "Boots" in (ui.items.get(iid) or {}).get("t", [])


def slot_labels(ui, it):
    """Rótulos de los huecos 4/5/6 de Lolalytics contando solo objetos completos: allí las botas ocupan un hueco,
    así que si van entre los principales (o en un hueco anterior) el «4.º» de la web es en realidad el 3.º objeto."""
    boots_seen = any(is_boots(ui, i) for i in (it.get("core") or []))
    out = {}
    for raw, k in ((4, "i4"), (5, "i5"), (6, "i6")):
        opts = it.get(k) or []
        if not boots_seen and opts and is_boots(ui, opts[0]):
            out[k] = "Con las botas"  # este hueco suele ser las botas: lo que no son botas se compra a la vez
            boots_seen = True
            continue
        out[k] = f"{raw - (1 if boots_seen else 0)}.º objeto"
    return out


def tier3(ui, iid):
    """Botas de nivel 3 a las que mejoran unas botas de nivel 2 (Data Dragon), o None."""
    for nxt in (ui.items.get(iid) or {}).get("into", []):
        if "Boots" in (ui.items.get(nxt) or {}).get("t", []):
            return nxt
    return None


def shop_boots(ui, ids):
    """Las botas tal y como se compran: la mejora (nivel 3, de misión) que a veces trae la web se cambia por las de nivel 2 de las que viene, sin repetir."""
    return list(dict.fromkeys(shopping.base_boots(i, ui.items) for i in ids))


def upgrade_of(ui, lane, iid):
    """La mejora de unas botas, solo en la línea cuya misión las mejora (central, ver ROLE_QUEST). En las demás se enseñan solo las que se compran."""
    return tier3(ui, iid) if lane == "middle" else None


def item_tip(ui, iid):
    return itemtext.tip(ui.items, iid)   # el mismo globo en todas las pantallas (ver itemtext.py)


# Misión de rol (parche 26.1, fuentes públicas secundarias: conviene confirmarlo en las notas oficiales del parche)
ROLE_QUEST = {
    "bottom": "Misión de rol: las botas pasan a la ranura de la misión y no ocupan uno de los objetos (7.ª ranura).",
    "middle": "Misión de rol: al completarla, tus botas de nivel 2 se mejoran gratis a nivel 3 (y si no las tienes, al comprarlas).",
    "top": "Misión de rol (sin confirmar oficialmente): al completarla, el nivel máximo sube a 20 y, según algunas fuentes, obtienes "
           "Teletransporte si no lo llevas.",
    "jungle": "Misión de rol: al completarla, más oro y experiencia y más velocidad de movimiento en la jungla.",
    "support": "Misión de rol: tras completarla, las Balizas de control cuestan menos y se guardan en la ranura de la misión (hasta 2).",
}


def _item(ui, parent, iid, size=30):
    ph = ui.item_photo(iid, size) if iid else None
    if ph is not None:
        lab = tk.Label(parent, image=ph, bd=0, highlightthickness=0, bg=ui.bg(parent))
        lab.image = ph
        if ui.items.get(iid):
            ui.tip(lab, item_tip(ui, iid))
    else:
        lab = tk.Frame(parent, width=int(size * ui.scale_px()), height=int(size * ui.scale_px()), bg=ui.hexm(PAL["card2"]))
    lab.pack(side="left", padx=2)
    return lab


def pct_txt(o):
    return f"{o['wr']:.1f} %".replace(".", ",") + f" · {o['games']:,}".replace(",", ".") + " partidas"


def _chain(ui, parent, ids, notes=None):
    """Una fila de objetos unidos con «›»; el globo de cada uno dice su porcentaje si se conoce."""
    for n, i in enumerate(ids):
        if n:
            ui.lbl(parent, "›", 13, "dim").pack(side="left")
        lab = _item(ui, parent, i)
        if notes and notes.get(i) and hasattr(lab, "winfo_exists"):
            try:
                ui.tip(lab, item_tip(ui, i) + "\n" + notes[i])
            except Exception:
                pass


def other_source(ui, parent, d, champs, cid, width, lane, again):
    """Builds de op.gg junto a las de Lolalytics: cada web calcula con su muestra, y ver las dos enseña en qué hay acuerdo."""
    ui.lbl(parent, "SEGÚN OP.GG", 10, "dim", True, anchor="w").pack(anchor="w", pady=(16, 4))
    key = opgg_builds.request(nucleo.CACHE, champs[cid], lane)
    st = opgg_builds.peek(key)
    if st[0] == "loading":
        ui.lbl(parent, "Consultando op.gg…", 10, "dim").pack(anchor="w")
        again()
        return
    if st[0] == "error":
        ui.lbl(parent, st[1], 10, "dim", anchor="w", justify="left", wraplength=max(240, width - 60)).pack(anchor="w")
        return
    o = st[1]
    txt = lambda r: f"{r['pr']:.1f} % de uso".replace(".", ",") + f" · {r['wr']:.1f} % victorias".replace(".", ",") + f" · {r['games']:,}".replace(",", ".") + " partidas"
    mine = set((d.get("items") or {}).get("core") or [])
    usual = shopping.build_kind(ui.items or {}, list(mine))
    for n, r in enumerate(o["core"][:4], 1):
        kind = shopping.build_kind(ui.items or {}, r["items"])
        row = _row(ui, parent, f"Principal {n}")
        line = ui.frame(row)
        line.pack(anchor="w")
        _chain(ui, line, r["items"])
        ui.lbl(row, (f"Build {kind}" + (" (distinta de la habitual)" if usual and kind != usual else "")
                                                            + (f" · sube {opgg_builds.rising(o, r['items']):.1f} puntos de uso".replace(".", ",") if opgg_builds.rising(o, r["items"]) else "") + " · " if kind else "") + txt(r),
               9, "info" if kind and usual and kind != usual else "dim", anchor="w").pack(anchor="w")
    top = set(o["core"][0]["items"])
    same = len(top & mine)
    nboots = sum(1 for i in mine if is_boots(ui, i))
    ui.lbl(parent, f"Sus objetos principales más usados comparten {same} de {len(top)} con los de Lolalytics" + ("." if same < len(top) else ": coinciden."),
           9, "good" if same == len(top) else "dim", anchor="w").pack(anchor="w", pady=(2, 4))
    if o.get("boots"):
        b = _row(ui, parent, "Botas")
        for n, r in enumerate(o["boots"][:3]):
            cell = ui.frame(b)
            cell.pack(side="left", padx=(0, 16))
            _item(ui, cell, shopping.base_boots(r["id"], ui.items))   # las que se compran, aunque op.gg cuente la mejora
            ui.lbl(cell, f"{r['pr']:.0f} % · {r['wr']:.1f} %".replace(".", ","), 10, "dim").pack(side="left")
    if o.get("starters"):
        b = _row(ui, parent, "Inicio")
        for r in o["starters"][:2]:
            cell = ui.frame(b)
            cell.pack(side="left", padx=(0, 16))
            for i in r["items"]:
                _item(ui, cell, i)
            ui.lbl(cell, f"{r['pr']:.0f} % · {r['wr']:.1f} %".replace(".", ","), 10, "dim").pack(side="left")
    if o.get("skills"):
        b = _row(ui, parent, "Habilidades")
        ui.lbl(b, " › ".join(o["skills"]) + "  (orden de subida más jugado según op.gg; la R siempre que puedas)", 10, "fg", anchor="w", justify="left",
               wraplength=max(200, width - 140)).pack(anchor="w")
    ui.lbl(parent, "Los porcentajes de uso y victorias de cada web salen de su propia muestra y su filtro de rango; compara el orden, no las cifras. "
                   "LeagueOfGraphs no se consulta: bloquea las lecturas automáticas.", 10, "dim", anchor="w", justify="left",
           wraplength=max(240, width - 60)).pack(anchor="w", pady=(8, 0))


def variants(ui, parent, d, champs, cid, width, lane=None, again=None):
    """Builds completas para elegir según cómo vaya la partida, y las opciones de cada hueco con su porcentaje."""
    it, st = d.get("items") or {}, d.get("stats") or {}
    core = [i for i in (it.get("core") or []) if not is_boots(ui, i)]
    boots = next((shopping.base_boots(i, ui.items) for k in ("core", "i4", "i5", "i6") for i in (it.get(k) or []) if is_boots(ui, i)), None)
    opts = {k: [o for o in (st.get(k) or []) if not is_boots(ui, o["id"])] for k in ("i4", "i5", "i6")}
    notes = {o["id"]: pct_txt(o) for k in opts for o in opts[k]}

    def pick(key):
        """Un objeto por hueco: el mejor según `key`, sin repetir los ya elegidos."""
        used, out = set(core), []
        for k in ("i4", "i5", "i6"):
            cand = [o for o in opts[k] if o["id"] not in used]
            if not cand:
                continue
            o = max(cand, key=key)
            used.add(o["id"])
            out.append(o["id"])
        return out
    a = core + pick(lambda o: o["games"])
    b = core + pick(lambda o: (o["games"] >= 30, o["wr"]))
    ui.lbl(parent, "BUILDS COMPLETAS", 11, "fg", True, anchor="w").pack(anchor="w", pady=(0, 4))
    shown = [("Más jugada", a)] + ([("Más victorias", b)] if b != a else [])
    for label, ids in shown:
        row = ui.frame(parent)
        row.pack(fill="x", pady=4)
        ui.lbl(row, label.upper(), 10, "dim", True, width=110, anchor="w").pack(side="left", anchor="n", pady=(8, 0))
        body = ui.frame(row)
        body.pack(side="left", fill="x", expand=True)
        line = ui.frame(body)
        line.pack(anchor="w")
        _chain(ui, line, ids, notes)
        gold = sum((ui.items.get(i) or {}).get("g", 0) for i in ids)
        ui.lbl(body, f"{gold:,}".replace(",", ".") + " de oro en total" + (f"  ·  botas: {ui.items[boots]['n']}" if boots and boots in ui.items else ""),
               9, "dim", anchor="w").pack(anchor="w")
    if len(shown) == 1:
        ui.lbl(parent, "La build más jugada es también la de mayor porcentaje de victorias.", 10, "dim", anchor="w").pack(anchor="w")
    ui.lbl(parent, "ALTERNATIVAS POR OBJETO", 11, "fg", True, anchor="w").pack(anchor="w", pady=(12, 4))
    if st.get("start"):
        b0 = _row(ui, parent, "Inicio")
        for i in it.get("start") or []:
            _item(ui, b0, i)
        ui.lbl(b0, "  " + pct_txt(st["start"]), 10, "dim").pack(side="left")
    if st.get("core"):
        b0 = _row(ui, parent, "Principales")
        _chain(ui, b0, core)
        ui.lbl(b0, "  " + pct_txt(st["core"]), 10, "dim").pack(side="left")
    for k, label in slot_labels(ui, it).items():
        if not opts[k]:
            continue
        b0 = _row(ui, parent, label)
        for n, o in enumerate(sorted(opts[k], key=lambda o: -o["games"])[:3 if width >= 520 else 2]):   # en estrecho la tercera opción salía cortada
            cell = ui.frame(b0)
            cell.pack(side="left", padx=(0, 16))
            _item(ui, cell, o["id"])
            ui.lbl(cell, pct_txt(o), 10, "dim").pack(side="left")
    ui.lbl(parent, "Los porcentajes de los objetos tardíos salen algo inflados: solo los compran las partidas que duran lo suficiente, y esas "
                   "se ganan más. Úsalos para comparar opciones entre sí, no como probabilidad de ganar. Fuente: Lolalytics.",
           9, "dim", anchor="w", justify="left", wraplength=max(240, width - 60)).pack(anchor="w", pady=(8, 0))
    if lane and again:
        other_source(ui, parent, d, champs, cid, width, lane, again)


SITUATIONS = [
    ("Mucho daño físico rival", "armadura", lambda i: "Armor" in i["t"], lambda e: e and e["ad"] >= 3 and e["ap"] <= 1),
    ("Mucho daño mágico rival", "resistencia mágica", lambda i: "SpellBlock" in i["t"], lambda e: e and e["ap"] >= 3 and e["ad"] <= 1),
    ("Rivales con curación o regeneración", "heridas graves", lambda i: "antiheal" in i.get("x", []), lambda e: None),
    ("Mucho control rival", "tenacidad o resistencia", lambda i: "tenacidad" in i.get("x", []) or "Tenacity" in i["t"], lambda e: e and e["cc"] >= 2.3),
    ("Rivales con mucha vida (tanques)", "daño porcentual o penetración", lambda i: "vidamax" in i.get("x", []) or "penarm" in i.get("x", []) or "penmag" in i.get("x", []),
     lambda e: e and e["tanks"] >= 2),
    ("Si vas por delante", "más daño", lambda i: "Damage" in i["t"] or "SpellDamage" in i["t"] or "CriticalStrike" in i["t"], lambda e: None),
    ("Si vas por detrás", "aguantar más", lambda i: "Health" in i["t"] and ("Armor" in i["t"] or "SpellBlock" in i["t"]), lambda e: None),
]


def situations(ui, parent, d, champs, ens, width):
    """Objetos sueltos para cada situación, elegidos entre los que más se compran con este campeón (cantera de Lolalytics)."""
    pool = shopping.candidate_pool(ui.items, d)
    ui.lbl(parent, "SEGÚN LA SITUACIÓN", 11, "fg", True, anchor="w").pack(anchor="w", pady=(16, 2))
    if ens:
        ui.lbl(parent, f"Equipo rival ahora: {ens['ad']} de daño físico, {ens['ap']} de mágico, {ens['tanks']} {'tanque' if ens['tanks'] == 1 else 'tanques'}, control {ctl(ens['cc'])}.",
               9, "dim", anchor="w").pack(anchor="w", pady=(0, 8))
    n = 0
    for title, what, test, now in SITUATIONS:
        found = [i for i in pool if test(ui.items[i])][:5]
        if not found:
            continue
        n += 1
        row = ui.frame(parent)
        row.pack(fill="x", pady=4)
        head = ui.frame(row)
        head.pack(fill="x")
        ui.lbl(head, title, 12, "fg", True, anchor="w").pack(side="left")
        ui.lbl(head, f"  ·  {what}", 10, "dim").pack(side="left")
        if now(ens):
            ui.chip(head, "recomendado ahora", "good").pack(side="left", padx=(8, 0))
        line = ui.frame(row)
        line.pack(anchor="w", pady=(4, 0))
        for i in found:
            _item(ui, line, i, 32)
    if not n:
        ui.lbl(parent, "Aún no hay datos para sugerir objetos por situación.", 10, "dim").pack(anchor="w")
    ui.lbl(parent, "Elegidos entre los objetos que más se compran con este campeón, según sus etiquetas y su descripción oficial. Orientativo: "
                   "no sustituyen a leer la partida.", 10, "dim", anchor="w", justify="left", wraplength=max(240, width - 60)).pack(anchor="w", pady=(8, 0))


def build_blocks(ui, d, cid, lane, ens):
    """Bloques del conjunto de objetos: lo principal y, debajo, variantes y objetos por situación (los de «recomendado ahora» primero)."""
    it, st = d.get("items") or {}, d.get("stats") or {}
    nb = lambda ids: [i for i in ids if not is_boots(ui, i)]
    blocks = []
    if it.get("start"):
        blocks.append(("Inicio", list(it["start"])))
    boots = shop_boots(ui, [i for k in ("core", "i4", "i5", "i6") for i in (it.get(k) or []) if is_boots(ui, i)])
    if boots:
        blocks.append(("Botas", [x for i in boots[:2] for x in (i, upgrade_of(ui, lane, i)) if x]))
    elif lane:
        ost = opgg_builds.peek(opgg_builds.request(CACHE_DIR, ui.champs[cid], lane))
        if ost[0] == "ok" and ost[1].get("boots"):
            blocks.append(("Botas", [x for i in shop_boots(ui, [r["id"] for r in ost[1]["boots"][:2]]) for x in (i, upgrade_of(ui, lane, i)) if x]))
    mainl = nb(it.get("core") or [])
    if mainl:
        blocks.append(("Principales (en este orden)", mainl))
    used = set(mainl)
    for k, label in slot_labels(ui, it).items():
        opts = nb(it.get(k) or [])[:3]
        if opts:
            blocks.append((label + " (a elegir)", opts))
            used.update(opts)
    # variante: lo más ganador de cada hueco, si añade algo distinto
    win = []
    for k in ("i4", "i5", "i6"):
        cand = [o for o in st.get(k, []) if not is_boots(ui, o["id"]) and o["id"] not in used and o["games"] >= 30]
        if cand:
            win.append(max(cand, key=lambda o: o["wr"])["id"])
    if win:
        blocks.append(("Variante: más victorias", win))
        used.update(win)
    # situaciones
    pool = shopping.candidate_pool(ui.items, d)
    sit = []
    for title, what, test, now in SITUATIONS:
        found = [i for i in pool if test(ui.items[i])][:4]
        if found:
            hot = bool(now(ens))
            sit.append((not hot, (("★ " if hot else "") + (title if title.startswith("Si ") else f"Si: {title.lower()}") + f" ({what})"), found))
    for _, name, found in sorted(sit, key=lambda x: x[0]):
        blocks.append((name, found))
    return blocks


_SENT = {}  # uid -> lo último enviado con él: no se repite en cada repintado, pero sí si el cliente tiene ahora otra cosa
_VS = {}   # uid -> rival del «contra X» enviado; conjuntos que en esta selección ya salieron «contra X»


def apuntar_envio(uid, title, content, enemy):
    """Recuerda lo que se manda con este identificador (y contra quién)."""
    if " vs " in title:
        _VS[uid] = enemy
    else:
        _VS.pop(uid, None)
    _SENT[uid] = content


def toca_enviar(uid, title, content, enemy):
    """Envío automático: ¿hay que mandar este conjunto? Si sí, queda apuntado. No se repite lo mismo, y si ya salió el de «contra X» y ahora
    el rival está en duda o sin datos, no se pisa con el genérico."""
    if _SENT.get(uid) == content or (" vs " not in title and uid in _VS and enemy in (None, 0, "", _VS[uid])):
        return False
    apuntar_envio(uid, title, content, enemy)
    nucleo.diag(f"Objetos {uid}: rival {enemy or 0} ({'con' if ' vs ' in title else 'sin'} datos contra él)")   # para ver por qué cambia entre «contra X» y el genérico
    return True


def item_content(d, champs, cid, enemy, lane, blocks):
    """(identificador, título, contenido) del conjunto de objetos de esta build."""
    import itemset
    import matchups
    vs = d.get("vs") and enemy and enemy in champs
    uid = f"{itemset.PREFIX}{cid}-{lane or 'x'}"
    title = (f"LOL-E · {champs[cid]['name']}" + (f" · {matchups.LANE_NAMES.get(lane, '')}" if lane else "")
             + (f" vs {champs[enemy]['name']}" if vs else ""))
    return uid, title, (title, tuple((n, tuple(i)) for n, i in blocks))


def auto_items(ui, widget, champs, d, cid, enemy, lane, blocks):
    """Envío automático de objetos sin depender de que la build esté pintada (otra pestaña o ventana minimizada)."""
    import itemset
    if not blocks or not ui.conf.get("auto_itemset"):
        return
    uid, title, content = item_content(d, champs, cid, enemy, lane, blocks)
    if not toca_enviar(uid, title, content, enemy):
        return
    res = {}
    itemset.send_async(ui.conf, uid, title, cid, blocks, res, champs[cid].get("icon"))

    def check():
        if res.get("state") == "sending":
            widget.after(500, check)
        elif not res.get("ok"):
            _SENT.pop(uid, None)   # no llegó: se puede volver a intentar
    widget.after(500, check)


def send_button(ui, row, what, command):
    """Un botón del grupo «Enviar al cliente» («objetos», «runas» o «hechizos»)."""
    return ctk.CTkButton(row, text=what.capitalize(), height=30, width=120, corner_radius=8, font=ui.font(11, True), fg_color=PAL["card2"],
                         hover_color=PAL["border"], border_width=1, border_color=ui.acc, text_color=PAL["fg"], text_color_disabled=PAL["dim"], command=command)


def export_row(ui, parent, d, champs, cid, enemy, lane, blocks, auto=False):
    """Botón «Enviar al cliente» (y envío automático opcional): crea en League un conjunto de objetos propio con esta build.
    `auto`: es la build de TU campeón ya bloqueado; las demás (las que solo estás mirando) nunca se envían solas."""
    import itemset
    if not blocks:
        return
    uid, title, content = item_content(d, champs, cid, enemy, lane, blocks)
    ui.lbl(parent, "ENVIAR AL CLIENTE", 10, "dim", True, anchor="w").pack(fill="x", pady=(4, 4))
    row = ui.frame(parent)
    row.pack(fill="x", pady=(0, 4))
    res = {}
    msg = ui.lbl(parent, "", 10, "dim", anchor="w", justify="left", wraplength=420)

    def poll():
        if not row.winfo_exists():
            return
        if res.get("state") == "sending":
            row.after(300, poll)
            return
        if res.get("state") == "done":
            msg.configure(text=res["msg"])
            btn.configure(state="normal")
            if not res.get("ok"):
                _SENT.pop(uid, None)   # no llegó: se puede volver a intentar solo

    def go():
        apuntar_envio(uid, title, content, enemy)
        btn.configure(state="disabled")
        msg.configure(text="Enviando al cliente…")
        itemset.send_async(ui.conf, uid, title, cid, blocks, res, champs[cid].get("icon"))
        row.after(300, poll)

    btn = send_button(ui, row, "objetos", go)
    btn.pack(side="left", padx=(0, 8))
    rd, pick_key = ui.runedata or {}, (cid, lane, enemy)
    if current_page(champs, cid, d, rd, pick_key) is not None:
        rmsg = ui.lbl(parent, "", 10, "dim", anchor="w", justify="left", wraplength=420)   # su propia línea: el aviso de los objetos (que se envían solos) la pisaba
        # las runas corren prisa y su fila queda muy abajo (en partidas reales se llegaba con segundos de margen): el botón también aquí arriba
        def poll_runes(res_r, ids):
            if not row.winfo_exists():
                return
            text, warn = rune_note(ids, res_r, _RUNE_LAST.get("ids"))
            rmsg.configure(text=text, fg=ui.hexm(PAL["warn" if warn else "dim"]))
            if not rmsg.winfo_manager():
                rmsg.pack(fill="x", after=msg)
            if res_r.get("state") == "sending":
                row.after(300, poll_runes, res_r, ids)

        def go_runes():
            page = current_page(champs, cid, d, rd, pick_key)   # la que se vea al pulsar, no la de cuando se pintó el botón
            if page is None:
                return
            key = pick_key + (page["label"],)
            send_runes(ui, champs, cid, page["runes"], rd, key)
            poll_runes(_RUNE_SENT[key], rune_ids(page["runes"]))
        rbtn = send_button(ui, row, "runas", go_runes)
        rbtn.pack(side="left", padx=(0, 8))
        ui.tip(rbtn, "Envía la página de runas que se está enseñando más abajo (la más usada, o la que hayas elegido) a tu cliente, como «LOL-E · campeón».")
    msg.pack(fill="x")
    if len(d.get("spells") or []) == 2:
        spell_button(ui, parent, row, msg, list(d["spells"]))
    var = ctk.BooleanVar(value=bool(ui.conf.get("auto_itemset")))

    def toggle():
        ui.conf["auto_itemset"] = bool(var.get())
        nucleo.save_conf(ui.conf)
        if var.get():
            go_auto()
    sw = ctk.CTkSwitch(parent, text="Enviar los objetos siempre al elegir campeón", variable=var, font=ui.font(10), progress_color=ui.acc, command=toggle)
    sw.pack(anchor="w", pady=(0, 8))
    explica = ("Crea un conjunto de objetos propio en tu cliente («LOL-E · campeón · línea»). El juego lo lee al EMPEZAR la partida: envíalo durante la "
               "selección; si lo envías con la partida ya cargada, aparecerá en la siguiente. Solo se tocan los conjuntos de LOL-E; los tuyos no. "
               "Las runas y los hechizos van aparte, con sus botones «Runas» y «Hechizos».")
    ui.tip(btn, explica)
    ui.tip(sw, explica)

    def go_auto():
        if auto and row.winfo_exists() and toca_enviar(uid, title, content, enemy):
            go()
    if auto and ui.conf.get("auto_itemset"):
        row.after(400, go_auto)


def spell_button(ui, parent, row, after, spells):
    """«Enviar hechizos», en la misma fila: solo al pulsarlo se ponen en tu selección (ver spellsend.py)."""
    res = {}
    note = ui.lbl(parent, "", 10, "dim", anchor="w", justify="left", wraplength=420)

    def poll():
        if not note.winfo_exists():
            return
        sending = res.get("state") == "sending"
        btn.configure(state="disabled" if sending else "normal")
        note.configure(text="Enviando los hechizos…" if sending else res.get("msg", ""),
                       fg=ui.hexm(PAL["warn" if not sending and not res.get("ok") else "dim"]))
        if not note.winfo_manager():
            note.pack(fill="x", after=after)
        if sending:
            note.after(300, poll)

    def go():
        import spellsend
        names = {s: (((ui.runedata or {}).get("spells") or {}).get(s) or {}).get("n", s) for s in spells}
        spellsend.send_async(ui.conf, spells, names, res)
        poll()
    btn = send_button(ui, row, "hechizos", go)
    btn.pack(side="left")
    ui.tip(btn, "Pone en tu selección los hechizos de esta build. Destello se queda en la tecla en la que lo llevas.")


_RUNE_PICK = {}   # (campeón, línea, rival) -> página de runas elegida (se recuerda al repintar)


def rune_names(rn, rd):
    """[(«Principal», «A  ·  B  ·  C»), («Secundaria», …), («Fragmentos», …)] de una página de runas; solo los grupos cuyos nombres se conocen todos."""
    runes = rd.get("runes") or {}
    groups = (("Principal", [(runes.get(i) or {}).get("n") for i in rn.get("primary") or []]),
              ("Secundaria", [(runes.get(i) or {}).get("n") for i in rn.get("secondary") or []]),
              ("Fragmentos", [(runemod.SHARDS.get(i) or (None,))[0] for i in rn.get("shards") or []]))
    return [(title, "  ·  ".join(names)) for title, names in groups if names and all(names)]


def rune_icons(ui, parent, rn, rd, width):
    """Una página de runas: piedra angular, las tres del árbol, las dos del secundario y los tres fragmentos, con su nombre al pasar el ratón."""
    line = ui.frame(parent)
    line.pack(anchor="w")
    groups = [([rn["keystone"]], 38), (rn.get("primary") or [], 26), (rn.get("secondary") or [], 26)]
    for gi, (ids, size) in enumerate(groups):
        if gi:
            ui.lbl(line, "│", 12, "dim").pack(side="left", padx=4)
        for rid in ids:
            img = ui.rune_icon(rid, size)
            lab = ctk.CTkLabel(line, image=img, text="", width=size, height=size) if img is not None else _ph(ui, line, size)
            info = (rd.get("runes") or {}).get(rid)
            if info:
                ui.tip(lab, f"{info['n']}\n{info['d']}" if info["d"] else info["n"])
            lab.pack(side="left", padx=2)
    if rn.get("shards"):
        ui.lbl(line, "│", 12, "dim").pack(side="left", padx=4)
        for sid in rn["shards"]:
            img = ui.shard_icon(sid, 22)
            lab = ctk.CTkLabel(line, image=img, text="", width=22, height=22) if img is not None else _ph(ui, line, 22)
            nm = runemod.SHARDS.get(sid)
            if nm:
                ui.tip(lab, f"{nm[0]}\n{nm[1]}")
            lab.pack(side="left", padx=2)
    rune_columns(ui, parent, rn, rd, width)


def rune_columns(ui, parent, rn, rd, width):
    """Los nombres de la página en columnas (árbol principal con la clave destacada, secundario y fragmentos), en el mismo orden que en el cliente:
    las pones a mano allí y una frase seguida costaba de seguir."""
    runes, trees = rd.get("runes") or {}, rd.get("trees") or {}
    key = runes.get(rn.get("keystone")) or {}
    names = dict(rune_names(rn, rd))
    sec = trees.get((runes.get((rn.get("secondary") or [0])[0]) or {}).get("t"))
    cols = []
    if key.get("n") or "Principal" in names:
        cols.append((trees.get(key.get("t")) or "Principal", key.get("n"), names.get("Principal")))
    if "Secundaria" in names:
        cols.append((sec or "Secundaria", None, names["Secundaria"]))
    if "Fragmentos" in names:
        cols.append(("Fragmentos", None, names["Fragmentos"]))
    if not cols:
        return
    box = ui.frame(parent)
    box.pack(fill="x", pady=(8, 0))
    wrap = int(max(110, min(220, (width - 60) / len(cols))))
    for i, (title, big, rest) in enumerate(cols):
        col = ui.frame(box)
        col.grid(row=0, column=i, sticky="nw", padx=(0, 16))
        ui.lbl(col, title.upper(), 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 2))
        if big:
            ui.lbl(col, big, 11, ui.acc, True, anchor="w", justify="left", wraplength=wrap).pack(anchor="w")
        for text in (rest or "").split("  ·  "):
            if text:
                ui.lbl(col, text, 10, "fg", anchor="w", justify="left", wraplength=wrap).pack(anchor="w")


OPEN_RUNES = set()   # (campeón, línea, rival) cuyo pliegue «Runas, hechizos e inicio» está abierto: cualquier repintado lo volvía a cerrar


_RUNE_SENT = {}   # (campeón, línea, rival, página) -> resultado del último envío: un repintado no borra el aviso
_RUNE_LAST = {}   # {"ids": [...]}: las runas que se enviaron bien por última vez en esta selección (las que tiene ahora el cliente)


def rune_note(ids, res, last):
    """(frase, ¿es un aviso?) bajo el botón de runas: si cambias de rival o de página después de enviar, lo que hay en el cliente ya no es lo que ves."""
    if res.get("state") == "sending":
        return "Enviando las runas…", False
    if res.get("state") == "done" and not res.get("ok"):   # el motivo del fallo manda: antes lo tapaba el aviso de «tienes las anteriores»
        return res.get("msg", ""), True
    if last and sorted(last) != sorted(ids):
        return "En el cliente están las que enviaste antes: pulsa para cambiarlas por estas.", True
    if res.get("state") == "done":
        return res.get("msg", ""), False
    return ("Estas son las que enviaste.", False) if last else ("", False)


_RUNE_AUTO = {}   # «sent»: (campeón, runas) del último envío automático: un repintado no lo repite ni pisa lo que cambies luego en el cliente


def rune_ids(rn):
    return [rn["keystone"]] + list(rn["primary"]) + list(rn["secondary"]) + list(rn["shards"])


def auto_due(conf, cid, ids):
    """¿Toca enviar solas estas runas? Solo con el interruptor puesto y si no son las del último envío automático."""
    return bool(conf.get("auto_runes")) and _RUNE_AUTO.get("sent") != (cid, tuple(sorted(ids)))


def send_runes(ui, champs, cid, rn, rd, key):
    import runesend
    res, ids = _RUNE_SENT.setdefault(key, {}), rune_ids(rn)
    runesend.send_async(ui.conf, champs[cid]["name"], rn, rd, res, sent=lambda: _RUNE_LAST.update(ids=ids))


def current_page(champs, cid, d, rd, pick_key):
    """La página de runas que se está enseñando para esa build (la elegida, o la más usada) si se puede enviar; None si no."""
    import runesend
    pages = d.get("rune_pages") or ([{"label": "Más usada", "runes": d["runes"]}] if d.get("runes") else [])
    if not pages:
        return None
    label = _RUNE_PICK.get(pick_key)
    page = next((p for p in pages if p["label"] == label), pages[0])
    return page if runesend.page_body(champs[cid]["name"], page["runes"], rd) is not None else None


def auto_send(ui, widget, champs, cid, d, pick_key):
    """Envío automático de la página que se está enseñando (la elegida, o la más usada) para tu campeón bloqueado."""
    rd = ui.runedata or {}
    page = current_page(champs, cid, d, rd, pick_key)
    if page is None or not auto_due(ui.conf, cid, rune_ids(page["runes"])):
        return
    rn = page["runes"]
    _RUNE_AUTO["sent"] = (cid, tuple(sorted(rune_ids(rn))))   # se apunta antes de enviar: si falla no se insiste solo
    send_runes(ui, champs, cid, rn, rd, pick_key + (page["label"],))


def rune_send_row(ui, parent, champs, cid, rn, rd, key, width, auto=False):
    """«Enviar runas al cliente»: solo al pulsarlo se escribe la página «LOL-E» (ver runesend.py)."""
    import runesend
    if runesend.page_body(champs[cid]["name"], rn, rd) is None:
        return
    row = ui.frame(parent)
    row.pack(anchor="w", fill="x", pady=(8, 0))
    res = _RUNE_SENT.setdefault(key, {})
    ids = rune_ids(rn)

    def paint():
        if not row.winfo_exists():
            return
        sending = res.get("state") == "sending"
        btn.configure(state="disabled" if sending else "normal")
        text, warn = rune_note(ids, res, _RUNE_LAST.get("ids"))
        msg.configure(text=text, fg=ui.hexm(PAL["warn" if warn else "dim"]))
        if sending:
            row.after(300, paint)

    def go():
        send_runes(ui, champs, cid, rn, rd, key)
        paint()
    btn = send_button(ui, row, "runas", go)
    btn.configure(text="Enviar runas al cliente", width=180)
    btn.pack(anchor="w")
    msg = ui.lbl(row, "", 10, "dim", anchor="w", justify="left", wraplength=max(200, width - 140))
    msg.pack(anchor="w", fill="x", pady=(2, 0))
    var = ctk.BooleanVar(value=bool(ui.conf.get("auto_runes")))

    def toggle():
        ui.conf["auto_runes"] = bool(var.get())
        nucleo.save_conf(ui.conf)
        if var.get() and auto:
            go_auto()

    def go_auto():
        if row.winfo_exists() and auto_due(ui.conf, cid, ids):
            _RUNE_AUTO["sent"] = (cid, tuple(sorted(ids)))
            go()
    sw = ctk.CTkSwitch(row, text="Enviar las runas solas al bloquear campeón", variable=var, font=ui.font(10), progress_color=ui.acc, command=toggle)
    sw.pack(anchor="w", pady=(8, 0), before=msg)
    ui.tip(sw, "Apagado: solo se envían con el botón, para esta partida. Encendido: al bloquear campeón se envían las que se estén enseñando, "
               "y otra vez si cambian (por el rival o porque elijas la otra página).")
    if auto:
        row.after(400, go_auto)   # al cambiar de página (más usada / mayor % de victorias) con el interruptor puesto
    ui.tip(btn, "Escribe estas runas en una página de tu cliente llamada «LOL-E · campeón» y la selecciona. Si no hay hueco, no borra ninguna: te lo dice. "
                "Los hechizos van aparte, con el botón «Hechizos».")
    paint()


def render(ui, parent, d, champs, cid, enemy, width, lane=None, again=None, in_game=False, send=False, auto=False):
    rd = ui.runedata or {}
    title = f"BUILD MÁS USADA DE {champs[cid]['name'].upper()}" + (f" CONTRA {champs[enemy]['name'].upper()}" if d.get("vs") and enemy else "")
    ui.lbl(parent, title, 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 4))
    # hechizos
    sp = d.get("spells") or []

    def spells_row(parent):
        if not sp:
            return
        b = _row(ui, parent, "Hechizos")
        ui.reg("build.hechizos", b.master)
        for sid in sp:
            img = ui.spell_icon(sid, 28)
            lab = ctk.CTkLabel(b, image=img, text="", width=28, height=28) if img is not None else _ph(ui, b, 28)
            info = (rd.get("spells") or {}).get(sid)
            if info:
                ui.tip(lab, info["n"])
            lab.pack(side="left", padx=2)
        names = [(rd.get("spells") or {}).get(s, {}).get("n") for s in sp]
        if all(names):
            ui.lbl(b, "  " + " + ".join(names), 11, "fg").pack(side="left")

    if not in_game:   # en partida van primero los objetos; hechizos, inicio y runas (ya elegidos) quedan plegados al final
        spells_row(parent)
    # runas: la página más usada y la de mayor % de victorias (si la fuente las da), con su % y su uso.
    # Durante la partida (`in_game`) ya están elegidas: la fila va al final del bloque y plegada (un clic las abre)
    def runes_row(host):
        b = _row(ui, host, "Runas")
        ui.reg("build.runas", b.master)
        pages = d.get("rune_pages") or [{"id": "pick", "label": "Más usada", "runes": d["runes"]}]
        holder = ui.frame(b)
        holder.pack(anchor="w", fill="x")
        pick_key = (cid, lane, enemy)

        def paint_runes(sel=None):
            ui.clear(holder)
            names = [p["label"] for p in pages]
            cur = sel or _RUNE_PICK.get(pick_key) or names[0]
            cur = cur if cur in names else names[0]
            _RUNE_PICK[pick_key] = cur
            if len(pages) > 1:
                ui.seg(holder, names, cur, lambda v: paint_runes(v), height=26).pack(anchor="w", pady=(0, 8))   # compacto: no se confunde con el de la build
            page = next(p for p in pages if p["label"] == cur)
            rune_icons(ui, holder, page["runes"], rd, width)
            if page.get("wr"):
                es = lambda x: f"{x:.1f}".replace(".", ",")
                partes = [f"{es(page['wr'])} % de victorias"] + ([f"{es(page['pr'])} % de uso"] if page.get("pr") else []) + [f"{page['n']:,} partidas".replace(",", ".")]
                ui.lbl(holder, "  ·  ".join(partes), 10, "dim", anchor="w").pack(anchor="w", pady=(4, 0))
            if send:
                rune_send_row(ui, holder, champs, cid, page["runes"], rd, (cid, lane, enemy, cur), width, auto)
        paint_runes()

    if not in_game:
        runes_row(parent)

    def skills_row():
        if d.get("skills"):
            b = _row(ui, parent, "Habilidades")
            ui.lbl(b, "  ›  ".join(SKILLS[s] for s in d["skills"]), 12, ui.acc, True, True).pack(side="left")
            ui.lbl(b, "   prioridad para subirlas (la R siempre que puedas)", 10, "dim").pack(side="left")

    if not in_game:
        skills_row()
    # objetos: las botas van aparte (en la Grieta tienen su propia mejora y, en tirador, su propia ranura)
    it = d.get("items") or {}
    boots = shop_boots(ui, [i for k in ("core", "i4", "i5", "i6") for i in (it.get(k) or []) if is_boots(ui, i)])
    def start_row(host):
        if it.get("start"):
            b = _row(ui, host, "Inicio")
            for i in it["start"]:
                _item(ui, b, i)

    if not in_game:
        start_row(parent)
    if boots:
        b = _row(ui, parent, "Botas")
        for n, i in enumerate(boots[:2]):
            if n:
                ui.lbl(b, "o", 10, "dim").pack(side="left", padx=2)
            _item(ui, b, i)
            n3 = upgrade_of(ui, lane, i)
            if n3:
                ui.lbl(b, "→", 12, "dim").pack(side="left", padx=(2, 0))
                _item(ui, b, n3)
        if any(upgrade_of(ui, lane, i) for i in boots[:2]):
            ui.lbl(b, "  la misión de tu línea las mejora gratis", 10, "dim").pack(side="left")
    elif lane and again is not None:
        # Lolalytics no puso botas entre los objetos de esta build (pasa en algunos campeones de jungla): se toman las más usadas de op.gg
        okey = opgg_builds.request(CACHE_DIR, champs[cid], lane)
        ost = opgg_builds.peek(okey)
        b = _row(ui, parent, "Botas")
        if ost[0] == "loading":
            ui.lbl(b, "Consultando op.gg…", 10, "dim").pack(side="left")
            again()
        elif ost[0] == "ok" and ost[1].get("boots"):
            for n, bid in enumerate(shop_boots(ui, [r["id"] for r in ost[1]["boots"][:2]])):
                if n:
                    ui.lbl(b, "o", 10, "dim").pack(side="left", padx=2)
                _item(ui, b, bid)
                n3 = upgrade_of(ui, lane, bid)
                if n3:
                    ui.lbl(b, "→", 12, "dim").pack(side="left", padx=(2, 0))
                    _item(ui, b, n3)
            ui.lbl(b, "  según op.gg (Lolalytics no las incluye en esta build)" + (" · últimos datos guardados" if ost[1].get("stale") else ""), 10, "dim").pack(side="left")
        else:
            ui.lbl(b, "Sin datos de botas para esta build.", 10, "dim").pack(side="left")
    core = [i for i in (it.get("core") or []) if not is_boots(ui, i)]
    if core:
        b = _row(ui, parent, "Principales")
        for n, i in enumerate(core):
            if n:
                ui.lbl(b, "›", 13, "dim").pack(side="left")
            _item(ui, b, i)
    for k, label in slot_labels(ui, it).items():
        opts = [i for i in (it.get(k) or []) if not is_boots(ui, i)]
        if opts:
            b = _row(ui, parent, label)
            for n, i in enumerate(opts[:3]):
                if n:
                    ui.lbl(b, "o", 10, "dim").pack(side="left", padx=2)
                _item(ui, b, i)
    if in_game:
        skills_row()
        slot = ui.frame(parent)
        slot.pack(fill="x")
        fold = ui.lbl(slot, "▸ Runas, hechizos e inicio (ya elegidos): ver", 10, "info", True, anchor="w")
        ui.reg("build.runas", fold)      # la visita guiada señala este enlace hasta que se abre
        ui.reg("build.hechizos", fold)
        fold.pack(anchor="w", pady=(8, 0))
        fold.configure(cursor="hand2")

        def open_runes(_e=None):
            OPEN_RUNES.add((cid, lane, enemy))
            fold.destroy()
            spells_row(slot)
            start_row(slot)
            runes_row(slot)
        fold.bind("<Button-1>", open_runes)
        if (cid, lane, enemy) in OPEN_RUNES:
            open_runes()
    notes = []
    quest = ROLE_QUEST.get(lane)
    if quest:
        ui.lbl(parent, quest, 10, "dim", anchor="w", justify="left", wraplength=max(200, width - 20)).pack(anchor="w", pady=(8, 0))
    if d.get("vs_missing"):
        notes.append("Sin datos suficientes de este enfrentamiento: se muestra la build general de la línea.")
    if d.get("tier") == "all":
        notes.append("Pocos datos en tu rango: se usan los de todos los rangos.")
    notes.append(source_note(d, current_patch()) + " Pasa el ratón por un icono para ver su descripción.")
    ui.lbl(parent, " ".join(notes), 10, "dim", anchor="w", justify="left", wraplength=max(200, width - 20)).pack(anchor="w", pady=(8, 0))
