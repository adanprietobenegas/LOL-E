"""«Tu forma reciente»: qué ha cambiado en tus últimas partidas frente a las anteriores, a partir del historial real guardado.

Solo cuentan partidas de la Grieta con datos (duración de 15 minutos o más, sin rehacer, con K/D/A). Se compara tu media de las últimas N con la media de
las M anteriores: no hay opiniones, solo tus propios números. Si no hay muestra suficiente en alguno de los dos grupos, no se dice nada.
"""
SR_QUEUES = {400, 420, 430, 440, 480, 490, 700, 710}   # las de la Grieta (la misma lista que analysis.SR_QUEUES)
MIN_SECS = 900          # una partida más corta es un remake o una rendición temprana: no dice nada de tu forma
RECENT, BEFORE = 10, 20  # las últimas partidas, y las anteriores con las que se comparan
MIN_RECENT, MIN_BEFORE = 5, 8
SHIFT = 0.15            # un cambio de menos del 15 % es ruido: no se marca

# (clave del historial, rótulo, cómo se calcula, decimales, ¿subir es mejor?)
METRICS = (
    ("v", "Visión por minuto", "per_min", 1, True),
    ("de", "Muertes por partida", "per_game", 1, False),
    ("cs", "Súbditos por minuto", "per_min", 1, True),
    ("dm", "Daño por minuto", "per_min", 0, True),
)


def usable(g):
    """¿Esta partida del historial sirve para comparar? Grieta, no rehecha, con K/D/A y con duración."""
    return bool(g and not g.get("rm") and g.get("q") in SR_QUEUES and g.get("d") and g["d"] >= MIN_SECS and g.get("k") is not None)


def _fmt(x, decimals):
    """Un número a la española: coma decimal y punto de millares."""
    return f"{x:.{decimals}f}".replace(".", ",") if decimals else f"{x:,.0f}".replace(",", ".")


def _avg(games, key, mode):
    ok = [g for g in games if g.get(key) is not None]
    if not ok:
        return None
    if mode == "per_min":
        mins = sum(g["d"] / 60 for g in ok)
        return sum(g[key] for g in ok) / mins if mins else None
    return sum(g[key] for g in ok) / len(ok)


def _is_support(g):
    return {"UTILITY": "SUPPORT"}.get(g.get("r"), g.get("r")) == "SUPPORT"


def trends(games, recent=RECENT, before=BEFORE, role=None):
    """`games`: registros de history.py, de la más reciente a la más antigua. Devuelve {n, m, wins, rows} o None si no hay muestra.
    `rows`: [{key, label, now, prev, change, tone, now_txt, prev_txt}], `change` = cambio relativo (+0,25 = un 25 % más que antes) y `tone` «good», «bad» o
    «dim» (cambio de menos del 15 %). `wins`: (victorias, partidas) de las últimas."""
    role = {"UTILITY": "SUPPORT"}.get(role, role)
    ok = [g for g in games or [] if usable(g) and (not role or {"UTILITY": "SUPPORT"}.get(g.get("r"), g.get("r")) == role)]   # con `role`, solo partidas de esa línea
    last, prev = ok[:recent], ok[recent:recent + before]
    if len(last) < MIN_RECENT or len(prev) < MIN_BEFORE:
        return None
    rows = []
    for key, label, mode, dec, up_good in METRICS:
        if key == "cs" and role == "SUPPORT":   # de apoyo no se farmea: los súbditos no dicen nada
            continue
        la, pa = last, prev
        if key == "cs" and not role:   # sin línea elegida se mezclan líneas: los súbditos de una partida de apoyo no cuentan (no se farmea)
            la, pa = [g for g in last if not _is_support(g)], [g for g in prev if not _is_support(g)]
            if len(la) < 3 or len(pa) < 3:
                continue
        a, b = _avg(la, key, mode), _avg(pa, key, mode)
        if a is None or not b:
            continue
        change = (a - b) / b
        tone = "dim" if abs(change) < SHIFT else "good" if (change > 0) == up_good else "bad"
        rows.append({"key": key, "label": label, "now": a, "prev": b, "change": change, "tone": tone,
                     "now_txt": _fmt(a, dec), "prev_txt": _fmt(b, dec)})
    if not rows:
        return None
    return {"n": len(last), "m": len(prev), "wins": (sum(1 for g in last if g.get("w")), len(last)),
            "prev_wins": (sum(1 for g in prev if g.get("w")), len(prev)), "rows": rows}


def champion_record(games, cid, role=None, n=10):
    """Cómo te ha ido con este campeón (en tu línea, si se da) en tus últimas `n` partidas de la Grieta con él: (victorias, partidas, KDA medio) o None con menos de 3."""
    mine = [g for g in games or [] if usable(g) and g.get("c") == cid and (not role or {"UTILITY": "SUPPORT"}.get(g.get("r"), g.get("r")) == {"UTILITY": "SUPPORT"}.get(role, role))][:n]
    if len(mine) < 3:
        return None
    kda = sum(g["k"] + (g.get("a") or 0) for g in mine) / max(1, sum(g.get("de") or 0 for g in mine))
    return sum(1 for g in mine if g.get("w")), len(mine), kda


GOALS = {"v": "vuelve a {prev} de visión por minuto", "de": "no pases de {prev} muertes", "cs": "vuelve a {prev} súbditos por minuto",
         "dm": "vuelve a {prev} de daño por minuto"}


LONG_SECS, MIN_CURVE, MIN_SIDE = 1500, 20, 6   # corta: menos de 25 min; hacen falta 20 partidas con el campeón y 6 de cada lado


def length_note(games, cid, role=None, n=40):
    """«Con X ganas más cuando cierras antes de 25 minutos»: compara tus victorias en partidas cortas y largas con este campeón (y línea). Solo si hay muestra
    (20+ partidas, 6+ de cada lado) y la diferencia supera el azar (`sesion.clearly_higher`). '' si no. Es una tendencia tuya, no una orden."""
    import sesion
    norm = lambda r: {"UTILITY": "SUPPORT"}.get(r, r)
    mine = [g for g in games or [] if usable(g) and g.get("c") == cid and (not role or norm(g.get("r")) == norm(role))][:n]
    if len(mine) < MIN_CURVE:
        return ""
    short = [g for g in mine if g["d"] < LONG_SECS]
    long_ = [g for g in mine if g["d"] >= LONG_SECS]
    if len(short) < MIN_SIDE or len(long_) < MIN_SIDE:
        return ""
    a, b = (len(short), sum(1 for g in short if g.get("w"))), (len(long_), sum(1 for g in long_ if g.get("w")))
    if sesion.clearly_higher(a, b):
        return f"Con este campeón ganas más cerrando antes de 25 minutos ({a[1]} de {a[0]}) que alargando ({b[1]} de {b[0]}): busca cerrar pronto."
    if sesion.clearly_higher(b, a):
        return f"Con este campeón ganas más en partidas largas ({b[1]} de {b[0]}) que cortas ({a[1]} de {a[0]}): no fuerces jugadas pronto."
    return ""


def next_goal(t):
    """«Para la siguiente partida: …», un objetivo concreto con tus propios números: volver a tu media anterior en lo que más ha empeorado. '' si nada ha empeorado."""
    bad = sorted((r for r in (t or {}).get("rows", []) if r["tone"] == "bad"), key=lambda r: -abs(r["change"]))
    if not bad:
        return ""
    r = bad[0]
    return "Para la siguiente partida: " + GOALS.get(r["key"], "vuelve a {prev}").format(prev=r["prev_txt"]) + " (tu media anterior)."


def strengths(t):
    """«A tu favor»: lo que ha mejorado de verdad (tono bueno), aunque otra cosa haya empeorado y mande la frase de arriba. '' si nada ha mejorado."""
    good = [r for r in (t or {}).get("rows", []) if r["tone"] == "good"]
    if not good:
        return ""
    return "A tu favor: " + ", ".join(f"{r['label'].lower()} ({'▲' if r['change'] > 0 else '▼'} {abs(r['change']) * 100:.0f} %)" for r in sorted(good, key=lambda r: -abs(r["change"]))) + "."


MIN_STRONG = 10


def champion_strength(games):
    """El campeón de confianza: uno con 10 o más partidas de la Grieta cuya victoria supera de forma clara (más allá del azar) a la del resto de tus partidas (10 o más).
    (campeón, (partidas, victorias), (partidas del resto, victorias del resto)) o None. Con el de más diferencia si hay varios."""
    import sesion
    ok = [g for g in games or [] if usable(g) and g.get("c")]
    best = None
    for cid in {g["c"] for g in ok}:
        mine = [g for g in ok if g["c"] == cid]
        rest = [g for g in ok if g["c"] != cid]
        if len(mine) < MIN_STRONG or len(rest) < MIN_STRONG:
            continue
        a, b = (len(mine), sum(1 for g in mine if g.get("w"))), (len(rest), sum(1 for g in rest if g.get("w")))
        gap = a[1] / a[0] - b[1] / b[0]
        if gap >= 0.2 and sesion.clearly_higher(a, b):   # además de ganar al azar, una diferencia grande: se prueba cada campeón, y con varios aparecerían falsos positivos
            if best is None or gap > best[0]:
                best = (gap, cid, a, b)
    return best[1:] if best else None


def headline(t):
    """La frase de arriba: lo que más ha cambiado a peor (si lo hay), si no lo que más ha mejorado, si no «sin cambios claros». '' sin datos."""
    if not t:
        return ""
    def say(r, prefix):
        sign = "+" if r["change"] > 0 else "−"
        return f"{prefix}: {r['label'].lower()}, de {r['prev_txt']} a {r['now_txt']} ({sign}{abs(r['change']) * 100:.0f} %)."
    bad = sorted((r for r in t["rows"] if r["tone"] == "bad"), key=lambda r: -abs(r["change"]))
    if bad:
        return say(bad[0], "Lo que más ha empeorado")
    good = sorted((r for r in t["rows"] if r["tone"] == "good"), key=lambda r: -abs(r["change"]))
    if good:
        return say(good[0], "Lo que más ha mejorado")
    return "Sin cambios claros respecto a tus partidas anteriores."
