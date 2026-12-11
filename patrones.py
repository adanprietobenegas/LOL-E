"""Patrones que se repiten en tus partidas analizadas: no «qué pasó en esta», sino «qué te pasa una y otra vez cuando pierdes».

Sin ventana ni red. Entrada: los análisis guardados en cache/analysis (uno por partida, ver analysis.compute). Solo cuentan partidas de la Grieta
(las colas con línea y rival directo) y solo se enseña un patrón si hay muestra suficiente y se separa claramente entre derrotas y victorias."""
import glob
import json
import os
import time

import analysis
import safeio

QUEUES = {400, 420, 430, 440}
MIN_GAMES, MIN_LOSSES, MIN_WINS = 8, 4, 3
MIN_RATE, MIN_GAP = 0.6, 0.25          # en derrotas ≥ 60 % y al menos 25 puntos más que en victorias
EARLY = 15                            # minuto límite de «temprano»


def early_deaths(a):
    """Veces que moriste antes del minuto 15."""
    return sum(1 for k in a.get("kills") or [] if k.get("victim") == a["me"] and k.get("t", 99) < EARLY)


def _checks(a):
    """Cada condición de la partida: {clave: bool o None si no se puede saber}."""
    out = {"muertes_pronto": early_deaths(a) >= 2}
    opp = analysis.default_opp(a)
    m = analysis.me(a)
    cp = analysis.checkpoints(a, opp) if opp and analysis.player(a, opp) else {}
    cs10 = (cp.get(10) or {}).get("cs")
    out["farmeo_10"] = (cs10[0] - cs10[1] <= -10) if cs10 and m.get("role") in ("TOP", "MIDDLE", "BOTTOM") else None
    g15 = (cp.get(15) or {}).get("gold")
    out["oro_15"] = (g15[0] - g15[1] <= -1000) if g15 else None
    # propias de una línea: de jungla los campamentos (el farmeo del minuto 10 incluye los monstruos); de apoyo la visión frente al otro apoyo
    out["jungla_10"] = (cs10[0] - cs10[1] <= -10) if cs10 and m.get("role") == "JUNGLE" else None
    o = analysis.player(a, opp) if opp else None
    out["vision_apoyo"] = (m.get("vision", 0) < 0.8 * o["vision"]) if m.get("role") == "SUPPORT" and o and o.get("vision") else None
    return out


TEXT = {
    "muertes_pronto": "moriste 2 o más veces antes del minuto 15",
    "farmeo_10": "ibas 10 súbditos o más por detrás de tu rival en el minuto 10",
    "oro_15": "ibas 1.000 de oro o más por detrás de tu rival en el minuto 15",
    "jungla_10": "ibas 10 de farmeo o más por detrás del jungla rival en el minuto 10",
    "vision_apoyo": "acabaste con menos del 80 % de la visión del apoyo rival",
}
GENERAL = ("muertes_pronto", "farmeo_10", "oro_15")   # las que se buscan mezclando líneas
ONLY = {"farmeo_10": ("TOP", "MIDDLE", "BOTTOM"), "jungla_10": ("JUNGLE",), "vision_apoyo": ("SUPPORT",)}


def applies(key, role):
    """¿Tiene sentido ese objetivo en esa línea? Sin línea conocida, cualquiera."""
    return not role or role not in ROLE_NAMES or role in ONLY.get(key, (role,))


def find(analyses, keys=GENERAL):
    """El patrón más claro entre las derrotas, o None. Resultado: {clave, texto, derrotas: (cumplen, total), victorias: (cumplen, total)}."""
    rows = []
    for a in analyses:
        try:
            if a.get("queue") not in QUEUES or not a.get("players") or str(a.get("me")) not in a["players"]:
                continue
            if a.get("dur") is not None and a["dur"] < 900:   # un remake o una partida muy corta no dice nada de cómo juegas
                continue
            rows.append((bool(a.get("win")), _checks(a)))
        except Exception:
            continue
    if len(rows) < MIN_GAMES:
        return None
    best = None
    for key in keys:
        text = TEXT[key]
        lo = [c[key] for w, c in rows if not w and c.get(key) is not None]
        wi = [c[key] for w, c in rows if w and c.get(key) is not None]
        if len(lo) < MIN_LOSSES or len(wi) < MIN_WINS:
            continue
        rl, rw = sum(lo) / len(lo), sum(wi) / len(wi)
        if rl >= MIN_RATE and rl - rw >= MIN_GAP and (best is None or rl - rw > best[0]):
            best = (rl - rw, {"clave": key, "texto": text, "derrotas": (sum(lo), len(lo)), "victorias": (sum(wi), len(wi))})
    return best[1] if best else None


MIN_STYLE = 10   # partidas analizadas para hablar de tu estilo en positivo


def strengths(analyses):
    """Frases de lo que se te da bien de forma sostenida (en positivo), con muestra mínima: [texto]. Solo la Grieta. Dos cosas: llegar por delante al minuto 10
    (oro de +300 o más frente a tu rival en el 60 % o más de tus partidas) y casi no morir antes del minuto 10 (como mucho una muerte en el 80 % o más)."""
    rows = [a for a in analyses if a.get("queue") in QUEUES and a.get("players") and str(a.get("me")) in a["players"]]
    out = []
    ahead, seen = 0, 0
    for a in rows:
        try:
            opp = analysis.default_opp(a)
            if analysis.me(a).get("role") in ("SUPPORT", "UTILITY") or not opp or not analysis.player(a, opp):
                continue
            g10 = ((analysis.checkpoints(a, opp).get(10) or {}).get("gold"))
            if g10:
                seen += 1
                ahead += (g10[0] - g10[1]) >= 300
        except Exception:
            continue
    if seen >= MIN_STYLE and ahead / seen >= 0.6:
        out.append(f"Tus inicios son tu punto fuerte: llegaste por delante en oro al minuto 10 en {ahead} de tus {seen} partidas.")
    few = sum(1 for a in rows if sum(1 for k in a.get("kills") or [] if k.get("victim") == a["me"] and k.get("t", 99) < 10) <= 1)
    if len(rows) >= MIN_STYLE and few / len(rows) >= 0.8:
        out.append(f"Rara vez mueres antes del minuto 10: como mucho una vez en {few} de tus {len(rows)} partidas.")
    return out


def sentence(p):
    """La frase para el jugador."""
    if not p:
        return None
    (a, b), (c, d) = p["derrotas"], p["victorias"]
    return f"Patrón en tus derrotas: en {a} de {b} {p['texto']}; en tus victorias, en {c} de {d}."


GOAL = {
    "muertes_pronto": "no mueras más de una vez antes del minuto 15.",
    "farmeo_10": "llega al minuto 10 a menos de 10 súbditos de tu rival.",
    "oro_15": "no vayas 1.000 de oro por detrás en el minuto 15: si pierdes la línea, juega seguro y cede el farmeo.",
    "jungla_10": "llega al minuto 10 con menos de 10 de farmeo de diferencia con el jungla rival: limpia tus campamentos antes de forzar jugadas.",
    "vision_apoyo": "acaba con al menos el 80 % de la visión del apoyo rival: centinelas y balizas de control antes de cada objetivo.",
}
GOLD_JUNGLE = "no vayas 1.000 de oro por detrás del jungla rival en el minuto 15: si vas por detrás, asegura campamentos y no fuerces."
GOLD_SUPPORT = "no vayas 1.000 de oro por detrás en el minuto 15: juega pegado a tu tirador y no regales muertes."
ROLE_NAMES = {"TOP": "de superior", "JUNGLE": "de jungla", "MIDDLE": "de central", "BOTTOM": "de tirador", "SUPPORT": "de apoyo"}


UNTIL = {"muertes_pronto": 15 * 60, "farmeo_10": 10 * 60, "oro_15": 15 * 60, "jungla_10": 10 * 60}   # segundo de partida a partir del cual el objetivo ya está decidido


def until(p):
    """Cuándo deja de tener sentido enseñar el objetivo durante la partida (segundos), o None."""
    return UNTIL.get((p or {}).get("clave"))


LANERS = ("TOP", "MIDDLE", "BOTTOM")


def goal(p, role="", champ=""):
    """Un objetivo medible para la próxima partida, sacado del patrón (None si no hay patrón o no vale para tu línea). Dice de dónde sale:
    de tus partidas con ese campeón, de esa línea, de tus partidas en línea o de todas."""
    if not p or p.get("clave") not in GOAL or not applies(p["clave"], role):
        return None
    scope = p.get("ambito")
    head = ("Tu objetivo" + (" de la semana" if scope == "semana" else f" con {champ}" if scope == "campeon" and champ
                             else f" {ROLE_NAMES[role]}" if scope == "linea" and role in ROLE_NAMES else " en línea" if scope == "lineas" else ""))
    text = GOAL[p["clave"]]
    if p["clave"] == "oro_15" and role in ("JUNGLE", "SUPPORT"):
        text = GOLD_JUNGLE if role == "JUNGLE" else GOLD_SUPPORT
    return f"{head}: {text}"


def find_for(analyses, role="", champ=0):
    """El patrón que más te toca para la partida: primero el de tus derrotas con ese campeón en esa línea, luego el de la línea, el de tus líneas
    (superior, central y tirador juntas) y por último el general, siempre que valga para tu línea. Cada paso exige la misma muestra mínima."""
    if not role or role not in ROLE_NAMES:
        return find(analyses)
    mine = []
    for a in analyses:
        try:
            m = a["players"][str(a["me"])]
            mine.append((("SUPPORT" if m.get("role") == "UTILITY" else m.get("role")), m.get("champ"), a))
        except Exception:
            continue
    keys = tuple(k for k in TEXT if applies(k, role))
    steps = [("campeon", [a for r, c, a in mine if r == role and c == champ] if champ else []),
             ("linea", [a for r, _c, a in mine if r == role])]
    if role in LANERS:
        steps.append(("lineas", [a for r, _c, a in mine if r in LANERS]))
    steps.append(("", [a for _r, _c, a in mine]))
    for scope, group in steps:
        p = find(group, tuple(k for k in keys if k in GENERAL) if not scope else keys)
        if p:
            return {**p, "ambito": scope}
    return None


_FOR = {}   # (cache_dir, línea, campeón) -> (instante, patrón)


def current_for(cache_dir, role="", champ=0, every=30):
    """Como current(), pero para tu línea y campeón de ahora. Si has elegido un objetivo para la semana y vale para esa línea, es ese."""
    week = weekly(cache_dir)
    if week and not week_over(week) and applies(week["clave"], role):
        return {"clave": week["clave"], "ambito": "semana"}
    key = (cache_dir, role, champ)
    t, p = _FOR.get(key, (0, None))
    if time.time() - t < every:
        return p
    try:
        p = find_for(load(cache_dir, rapido=True), role, champ)
    except Exception:
        p = None
    _FOR[key] = (time.time(), p)
    return p


def reset(cache_dir):
    """Hay análisis nuevos: todo se recalcula."""
    _VISTA.pop(cache_dir, None)
    _NOW.pop(cache_dir, None)
    _SEMANA.pop(cache_dir, None)
    for key in [k for k in _FOR if k[0] == cache_dir]:
        _FOR.pop(key, None)


# ---------- el objetivo de la semana: UNA cosa, elegida por ti ----------
WEEK_MS = 7 * 86400 * 1000


def _week_path(cache_dir):
    import history
    return os.path.join(cache_dir, f"semana_{history.ACCOUNT}.json" if history.ACCOUNT else "semana.json")


def weekly(cache_dir):
    """{clave, desde} del objetivo que elegiste, o None."""
    d, _ = safeio.read(_week_path(cache_dir))
    return d if isinstance(d, dict) and d.get("clave") in GOAL and isinstance(d.get("desde"), int) else None


def choose_week(cache_dir, key, now_ms=None):
    """Empieza una semana con ese objetivo; con None se deja de seguir."""
    safeio.write(_week_path(cache_dir), {"clave": key, "desde": now_ms or int(time.time() * 1000)} if key in GOAL else {})


def week_over(week, now_ms=None):
    return (now_ms or int(time.time() * 1000)) >= week["desde"] + WEEK_MS


def week_progress(week, games, now_ms=None):
    """{ok, n, marcas, dias, over}: en cuántas partidas de la semana lo cumpliste, y los días que quedan. `games`: [(instante en ms, análisis)].
    Solo cuentan las de la Grieta, de 15 minutos o más, jugadas dentro de la semana y en las que se puede saber (la visión, solo de apoyo)."""
    now_ms = now_ms or int(time.time() * 1000)
    marcas = []
    for t, a in sorted(games, key=lambda g: g[0]):
        if not (week["desde"] <= t < week["desde"] + WEEK_MS) or (a.get("dur") or 900) < 900:
            continue
        done = result(a, {"clave": week["clave"]})
        if done is not None:
            marcas.append(bool(done[0]))
    left = week["desde"] + WEEK_MS - now_ms
    return {"ok": sum(marcas), "n": len(marcas), "marcas": marcas, "dias": max(0, -(-left // 86400000)), "over": left <= 0}


def week_text(p):
    """«Cumplido en 3 de 5 partidas · quedan 4 días.»"""
    count = f"Cumplido en {p['ok']} de {p['n']} {'partida' if p['n'] == 1 else 'partidas'}" if p["n"] else "Aún no has jugado ninguna partida que cuente"
    if p["over"]:
        return f"La semana ha terminado. {count}."
    d = p["dias"]
    return f"{count} · " + ("queda 1 día." if d == 1 else f"quedan {d} días.")


def games_with_times(cache_dir):
    """[(instante en ms, análisis)] de tus partidas analizadas, para `week_progress`."""
    import history
    when = {str(e.get("id")): e.get("t", 0) for e in history.load_all(history.hpath(cache_dir), history.gpath(cache_dir))}
    return [(when[str(a.get("gid"))], a) for a in load(cache_dir) if str(a.get("gid")) in when]


_SEMANA = {}   # cache_dir -> (instante, estado)


def week_state(cache_dir, every=30):
    """Lo que enseña la tarjeta de Inicio: {week, progress, suggested}, o None si no hay ni objetivo elegido ni partidas analizadas."""
    t, estado = _SEMANA.get(cache_dir, (0, None))
    if time.time() - t < every:
        return estado
    week, games = weekly(cache_dir), games_with_times(cache_dir)
    estado = None
    if week or games:
        estado = {"week": week, "progress": week_progress(week, games) if week else None, "suggested": (current(cache_dir) or {}).get("clave")}
    _SEMANA[cache_dir] = (time.time(), estado)
    return estado


def result(a, p):
    """¿Se cumplió el objetivo en esta partida? (cumplido, frase), o None si no hay patrón, no es de la Grieta o no se puede saber."""
    try:
        if not p or p.get("clave") not in GOAL or a.get("queue") not in QUEUES or str(a.get("me")) not in a["players"]:
            return None
        bad = _checks(a).get(p["clave"])
    except Exception:
        return None
    if bad is None:
        return None
    frase = ("Objetivo cumplido: " if not bad else "Objetivo no cumplido: ") + GOAL[p["clave"]]
    if p["clave"] == "muertes_pronto":   # el dato que lo decide, para no tener que adivinarlo
        n = early_deaths(a)
        frase += " No moriste antes del 15." if n == 0 else f" Moriste {n} {'vez' if n == 1 else 'veces'} antes del 15."
    return (not bad), frase


MAP = 14800                  # lado del mapa de la Grieta en unidades del juego


def zone(x, y, team):
    """Dónde cae un punto del mapa para el equipo `team` (100 azul, abajo a la izquierda; 200 rojo, arriba a la derecha): «río», «línea»,
    «jungla propia» o «jungla rival» (y «base» cerca de las esquinas). Es una clasificación aproximada por geometría del mapa, no por los límites exactos del juego.
    Las líneas se miran antes que el río: la franja del río pasa por las esquinas de las líneas laterales y por el centro de la central."""
    if x * x + y * y < 3000 ** 2 or (MAP - x) ** 2 + (MAP - y) ** 2 < 3000 ** 2:
        return "base"
    edge = 2600
    lane = (x < edge or y < edge or x > MAP - edge or y > MAP - edge or abs(x - y) < 1500)
    if lane:
        return "línea"
    if abs(x + y - MAP) < 1800:
        return "río"
    side = (x + y - MAP) * (1 if team == 100 else -1)      # >0: mitad del equipo rojo (para el azul, territorio rival)
    return "jungla rival" if side > 0 else "jungla propia"


def death_spots(a):
    """Zonas aproximadas de tus muertes en una partida: la posición se toma del fotograma de minuto más cercano (error de hasta 30 s: unas 10 000 unidades si te mueves rápido)."""
    out = []
    pos = analysis.me(a).get("pos") or []
    mins = a.get("minutes") or []
    for k in a.get("kills") or []:
        if k.get("victim") == a["me"] and k.get("x") is not None and k.get("y") is not None:
            out.append(zone(k["x"], k["y"], a.get("team")))   # el punto exacto de la muerte, si el análisis lo guardó
            continue
        if k.get("victim") != a["me"] or not pos or not mins:
            continue
        i = min(range(len(mins)), key=lambda j: abs(mins[j] - k.get("t", 0)))
        if i < len(pos) and pos[i] and abs(mins[i] - k.get("t", 0)) <= 0.6:
            out.append(zone(pos[i][0], pos[i][1], a.get("team")))
    return out


MIN_DEATHS = 12


def death_map(analyses):
    """{zona: muertes} de tus partidas de la Grieta, o None si hay menos de 12 muertes localizadas."""
    from collections import Counter
    c = Counter()
    for a in analyses:
        try:
            if a.get("queue") in QUEUES and str(a.get("me")) in a.get("players", {}):
                c.update(death_spots(a))
        except Exception:
            continue
    return dict(c) if sum(c.values()) >= MIN_DEATHS else None


def death_sentence(dm):
    """Frase con dónde mueres más si una zona concentra el 40 % o más (y no es tu propia línea); None si no."""
    if not dm:
        return None
    total = sum(dm.values())
    z, n = max(((k, v) for k, v in dm.items() if k not in ("línea", "base")), key=lambda kv: kv[1], default=(None, 0))
    if z and n / total >= 0.4:
        return f"Dónde mueres (aprox.): el {round(n / total * 100)} % de tus {total} muertes localizadas ocurren en {ZONAS.get(z, z)}."
    return None


ZONAS = {"río": "el río", "jungla rival": "la jungla rival", "jungla propia": "tu jungla", "jungla": "la jungla", "base": "las bases"}
_CACHE = {}
_NOW = {}      # cache_dir -> (instante, patrón): lo calculado se reutiliza unos segundos, porque el Plan se repinta a menudo


def current(cache_dir, every=30):
    """El patrón vigente (None si no hay), recalculado como mucho cada `every` segundos: leer y analizar hasta 80 partidas en cada repintado costaría."""
    import time
    t, p = _NOW.get(cache_dir, (0, None))
    if time.time() - t < every:
        return p
    try:
        p = find(load(cache_dir))
    except Exception:
        p = None
    _NOW[cache_dir] = (time.time(), p)
    return p




def history_sig(when):
    """Huella de la lista de partidas de la cuenta (para repetir la lectura si cambia de cuenta)."""
    return (len(when), max(when.values(), default=0))


_VISTA = {}   # cache_dir -> (instante, firma) de la última vez que se miró el disco


def load(cache_dir, limit=80, rapido=False):
    """Los análisis guardados más recientes (se releen solo si cambia la carpeta). Con `rapido` y la carpeta mirada hace menos de 5 s se devuelve lo mismo sin tocar el disco:
    cada campeón nuevo de la selección repetía el glob y la lectura del historial entero en el hilo de la ventana."""
    vista = _VISTA.get(cache_dir) if rapido else None
    if vista and time.time() - vista[0] < 5 and _CACHE.get(cache_dir, (None,))[0] == vista[1]:
        return _CACHE[cache_dir][1]
    files = glob.glob(os.path.join(cache_dir, "analysis", "*.json"))
    try:   # solo las partidas de la cuenta actual (la carpeta de análisis es de todas), de la más reciente a la más antigua por la fecha de la PARTIDA, no del archivo
        import history
        hist = history.load_all(history.hpath(cache_dir), history.gpath(cache_dir))
        when = {str(e.get("id")): e.get("t", 0) for e in hist}
    except Exception:
        when = {}
    if when:
        files = [f for f in files if os.path.splitext(os.path.basename(f))[0] in when]
    sig = (len(files), max((os.path.getmtime(f) for f in files), default=0), history_sig(when))
    _VISTA[cache_dir] = (time.time(), sig)
    if _CACHE.get(cache_dir, (None,))[0] == sig:
        return _CACHE[cache_dir][1]
    out = []
    key = (lambda f: when.get(os.path.splitext(os.path.basename(f))[0], 0)) if when else os.path.getmtime
    for f in sorted(files, key=key, reverse=True)[:limit]:
        try:
            with open(f, encoding="utf-8") as fh:
                out.append(json.load(fh))
        except Exception:
            continue
    _CACHE[cache_dir] = (sig, out)
    return out
