"""Patrones que se repiten en tus partidas analizadas: no «qué pasó en esta», sino «qué te pasa una y otra vez cuando pierdes».

Sin ventana ni red. Entrada: los análisis guardados en cache/analysis (uno por partida, ver analysis.compute). Solo cuentan partidas de la Grieta
(las colas con línea y rival directo) y solo se enseña un patrón si hay muestra suficiente y se separa claramente entre derrotas y victorias."""
import glob
import json
import os

import analysis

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
    head = ("Tu objetivo" + (f" con {champ}" if scope == "campeon" and champ else f" {ROLE_NAMES[role]}" if scope == "linea" and role in ROLE_NAMES
                             else " en línea" if scope == "lineas" else ""))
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
    """Como current(), pero para tu línea y campeón de ahora."""
    import time
    key = (cache_dir, role, champ)
    t, p = _FOR.get(key, (0, None))
    if time.time() - t < every:
        return p
    try:
        p = find_for(load(cache_dir), role, champ)
    except Exception:
        p = None
    _FOR[key] = (time.time(), p)
    return p


def reset(cache_dir):
    """Hay análisis nuevos: todo se recalcula."""
    _NOW.pop(cache_dir, None)
    for key in [k for k in _FOR if k[0] == cache_dir]:
        _FOR.pop(key, None)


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
    return (not bad), ("Objetivo cumplido: " if not bad else "Objetivo no cumplido: ") + GOAL[p["clave"]]


MAP = 14800                  # lado del mapa de la Grieta en unidades del juego


def zone(x, y, team):
    """Dónde cae un punto del mapa para el equipo `team` (100 azul, abajo a la izquierda; 200 rojo, arriba a la derecha): «río», «línea»,
    «jungla propia» o «jungla rival». Es una clasificación aproximada por geometría del mapa, no por los límites exactos del juego."""
    if abs(x + y - MAP) < 1800:
        return "río"
    edge = 2600
    lane = (x < edge or y < edge or x > MAP - edge or y > MAP - edge or abs(x - y) < 1500)
    if lane:
        return "línea"
    side = (x + y - MAP) * (1 if team == 100 else -1)      # >0: mitad del equipo rojo (para el azul, territorio rival)
    return "jungla rival" if side > 0 else "jungla propia"


def death_spots(a):
    """Zonas aproximadas de tus muertes en una partida: la posición se toma del fotograma de minuto más cercano (error de hasta 30 s)."""
    out = []
    pos = analysis.me(a).get("pos") or []
    mins = a.get("minutes") or []
    for k in a.get("kills") or []:
        if k.get("victim") != a["me"] or not pos or not mins:
            continue
        i = min(range(len(mins)), key=lambda j: abs(mins[j] - k.get("t", 0)))
        if i < len(pos) and pos[i] and abs(mins[i] - k.get("t", 0)) <= 1.2:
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
    z, n = max(((k, v) for k, v in dm.items() if k != "línea"), key=lambda kv: kv[1], default=(None, 0))
    if z and n / total >= 0.4:
        return f"Dónde mueres (aprox.): el {round(n / total * 100)} % de tus {total} muertes localizadas ocurren en {ZONAS.get(z, z)}."
    return None


ZONAS = {"río": "el río", "jungla rival": "la jungla rival", "jungla propia": "tu jungla", "jungla": "la jungla"}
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


def load(cache_dir, limit=80):
    """Los análisis guardados más recientes (se releen solo si cambia la carpeta)."""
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
