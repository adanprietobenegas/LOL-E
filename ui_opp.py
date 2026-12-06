"""Selector de rival de línea: cuando no sabes contra quién vas (o quieres ver cómo te iría contra cada uno), eliges entre los campeones
rivales ya visibles y la build, las runas y la guía de juego se recalculan contra ese. «Auto» vuelve a lo que la app deduce de la selección.

Cada rival muestra el % de victorias de tu campeón contra él en tu línea (Lolalytics, página de tu campeón: una sola consulta para todos).
El rival de línea de los rivales NO lo da el cliente en todas las colas: por eso se puede corregir a mano, también durante la partida."""
import threading, time

import customtkinter as ctk

import lol_advisor as core
import matchups
from ui_kit import PAL

_ROWS = {}  # (campeón, línea) -> filas | "cargando" | ("error", texto, hora)
RETRY = 60  # segundos hasta volver a intentar tras un error de red


def _rows(ui, cid, lane):
    key = (cid, lane)
    got = _ROWS.get(key)
    if isinstance(got, tuple) and time.time() - got[2] > RETRY:
        got = None  # un fallo puntual (sin red, Lolalytics caído) no se queda para toda la sesión
    if got is None:
        _ROWS[key] = "cargando"

        def go():
            try:
                _ROWS[key] = matchups.load(core.CACHE, ui.champs[cid], lane)
            except Exception as e:
                _ROWS[key] = ("error", str(e), time.time())
        threading.Thread(target=go, daemon=True).start()
        return "cargando"
    return got


def wr_vs(ui, rows, opp):
    """% de victorias de tu campeón contra `opp` y partidas, o None si no hay datos."""
    if not isinstance(rows, list) or opp not in ui.champs:
        return None
    n = matchups.norm(ui.champs[opp]["name"])
    for r in rows:
        if matchups.norm(r["name"]) == n and r.get("games", 0) >= 20:
            return r["wr"], r["games"]
    return None


def picker(ui, parent, cid, lane, enemies, auto, chosen, on_pick, width=520, guess=False):
    """Fila con una ficha por rival. `auto`: el rival que se deduce solo (0 si no se sabe); `chosen`: el elegido a mano (0 si ninguno);
    `on_pick(cid)`: se llama con el rival elegido, o con 0 para volver a «Auto»."""
    enemies = [e for e in dict.fromkeys(enemies) if e in ui.champs]
    if not enemies:
        return None
    box = ui.frame(parent)
    ui.lbl(box, "RIVAL DE LÍNEA", 10, "dim", True, anchor="w").pack(anchor="w")
    if chosen:
        state = f"Elegido por ti: {core.name(chosen, ui.champs)}. Pulsa «Auto» para volver a la detección."
    elif auto:
        state = (f"Probable: {core.name(auto, ui.champs)}, por la línea en la que suele jugarse. Si no es tu rival, elige otro." if guess
                 else f"Detectado: {core.name(auto, ui.champs)}. Si no es tu rival, elige otro.")
    else:
        state = "Aún no se sabe contra quién vas. Elige uno para ver tu build, runas y guía contra él, y cámbialo cuando lo sepas."
    ui.lbl(box, state, 10, "dim", anchor="w", justify="left", wraplength=max(240, width - 40)).pack(anchor="w", pady=(2, 8))
    row = ui.frame(box)
    row.pack(anchor="w")
    tiles = []

    def tile(label_cid, title, selected, cb):
        import customtkinter as ctk
        t = ctk.CTkFrame(row, corner_radius=10, fg_color=core_color("well"), border_width=2,
                         border_color=core_color("acc", ui) if selected else core_color("edge"))
        t.pack(side="left", fill="y", padx=(0, 8), pady=2)   # todas igual de altas: la de «Auto» quedaba más baja y cortaba «sin datos»
        inner = ui.frame(t, fg_color="transparent")
        inner.pack(padx=8, pady=4)
        if label_cid:
            ui.champ(inner, label_cid, 34, False).pack()
        else:
            ui.lbl(inner, "AUTO", 11, ui.acc, True).pack(pady=(6, 6), padx=4)
        ui.lbl(inner, title, 10, "fg", selected).pack(pady=(2, 0))
        sub = ui.lbl(inner, "", 10, "dim")
        sub.pack()
        ui.clickable(t, cb)
        tiles.append((label_cid, sub))

    tile(0, "Auto", not chosen, lambda: on_pick(0))
    for e in enemies:
        tile(e, core.name(e, ui.champs)[:10], chosen == e, (lambda e=e: on_pick(e)))
    state_ = {"n": 0}

    def paint():
        if not box.winfo_exists():
            return
        rows = _rows(ui, cid, lane) if lane else ("error", "", 0)
        for e, sub in tiles:
            if not e:
                sub.configure(text=core.name(auto, ui.champs)[:10] if auto else "sin datos")
                continue
            w = wr_vs(ui, rows, e)
            if w:
                sub.configure(text=f"{w[0]:.0f} %".replace(".", ",") if abs(w[0] - round(w[0])) < .05 else f"{w[0]:.1f} %".replace(".", ","),
                              fg=ui.hexm("good" if w[0] >= 52 else "bad" if w[0] <= 48 else "dim"))
            elif rows == "cargando":
                sub.configure(text="…")
            else:
                sub.configure(text="s/d")
        if rows == "cargando" and state_["n"] < 60:
            state_["n"] += 1
            box.after(500, paint)
    paint()
    ui.lbl(box, "El % es la tasa de victorias de tu campeón contra ese rival en tu línea (Lolalytics, todas las partidas). «s/d»: sin datos suficientes.",
           9, "dim", anchor="w", justify="left", wraplength=max(240, width - 40)).pack(anchor="w", pady=(2, 0))
    return box


def strip(ui, parent, cid, lane, width=520, on_pick=None, enemy=0, folded=False):
    """Los rivales contra los que peor y mejor le va a `cid` en `lane` (Lolalytics, mismas filas que el selector de rival), con su % de victorias.
    Se pinta cuando llegan los datos. `on_pick(cid_rival)`: si se da, pulsar un rival lo elige como rival de línea.
    `enemy`: tu rival de línea, si se sabe: su línea con tu porcentaje contra él va arriba. `folded`: las dos listas empiezan plegadas (en partida
    lo que importa es tu rival de ahora, no con quién te iría mejor); un enlace las despliega."""
    box = ui.frame(parent)
    if not lane:
        return box
    state = {"n": 0, "open": not folded}

    def toggle():
        state["open"] = not state["open"]
        paint()

    def paint():
        if not box.winfo_exists():
            return
        rows = _rows(ui, cid, lane)
        if rows == "cargando":
            if state["n"] < 60:
                state["n"] += 1
                box.after(500, paint)
            return
        if not isinstance(rows, list):
            return
        ui.clear(box)
        worst, best = matchups.extremes(ui.champs, rows, 5, 100)
        mine = core.name(cid, ui.champs)
        w = wr_vs(ui, rows, enemy) if enemy else None
        if w:   # tu rival de línea ahora mismo, con tu porcentaje contra él
            tone = "good" if w[0] >= 52 else "bad" if w[0] < 48 else "fg"
            pill = ctk.CTkFrame(box, fg_color=PAL["card2"], corner_radius=8, border_width=1, border_color=PAL["edge"])   # tarjeta propia: es el dato que decide
            pill.pack(fill="x", pady=(8, 2))
            ui.lbl(pill, f"Con {mine} contra {core.name(enemy, ui.champs)}: {w[0]:.1f} % de victorias".replace(".", ",") + f" ({w[1]:,} partidas)".replace(",", "."),
                   11, tone, True, anchor="w").pack(anchor="w", padx=12, pady=8)
        if folded and (worst or best):
            link = ui.lbl(box, ("▾ " if state["open"] else "▸ ") + f"Con quién ganas más y menos con {mine}", 10, "info", True, anchor="w")
            link.pack(anchor="w", pady=(6, 0))
            ui.clickable(link, toggle)
        for title, group, tone in ((f"CONTRA QUIÉN GANAS MENOS CON {mine.upper()}", worst, "bad"), (f"CONTRA QUIÉN GANAS MÁS CON {mine.upper()}", best, "good")):
            if not group or not state["open"]:
                continue
            ui.lbl(box, title, 10, "dim", True, anchor="w").pack(anchor="w", pady=(6, 2))
            line = ui.frame(box)
            line.pack(anchor="w")
            for x in group:
                cell = ui.frame(line)
                cell.pack(side="left", padx=(0, 10))
                ui.champ(cell, x["cid"], 32, False, ui.hexm(tone)).pack()
                ui.lbl(cell, core.name(x["cid"], ui.champs)[:9], 10, "dim").pack()
                ui.lbl(cell, f"{x['wr']:.1f} %".replace(".", ","), 10, tone, True).pack()
                ui.tip(cell, f"{core.name(cid, ui.champs)} gana el {x['wr']:.1f} % contra {core.name(x['cid'], ui.champs)} en tu línea "
                             f"({x['games']:,} partidas, Lolalytics)".replace(",", "."))
                if on_pick:
                    ui.clickable(cell, (lambda e=x["cid"]: on_pick(e)))
        if (worst or best) and state["open"]:
            ui.lbl(box, f"Tu tasa de victorias con {mine} contra cada rival en su línea, de todos los jugadores (Lolalytics). Rojo: te va peor; verde: te va mejor. "
                        "Solo cuentan rivales con muestra suficiente.", 10, "dim",
                   anchor="w", justify="left", wraplength=max(240, width - 40)).pack(anchor="w", pady=(4, 0))
    paint()
    return box


def core_color(name, ui=None):
    from ui_kit import PAL
    if name == "acc":
        return ui.acc
    return PAL[name]
