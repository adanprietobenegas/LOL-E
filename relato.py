"""Cómo se decidió la partida: un relato corto con los momentos que la inclinaron, sacado solo del análisis ya guardado (bajas, objetivos, torres y el
oro de los dos equipos minuto a minuto). Sin red y sin ventana, para poder probarlo.

No inventa causas: cuenta lo que pasó y cuándo («minuto 28: pelea de 5 bajas contra 1; el oro pasó de +2,1k a −3,9k»). Con poca información
(partida corta, sin oro por minuto) dice menos, o nada.
Cada momento es un dict: {t: minuto, tone: good|bad|info, text, key: lo que lo disparó}."""

FIGHT_GAP = 0.5      # minutos entre dos bajas para que sigan siendo la misma pelea (30 s)
MIN_FIGHT = 3        # bajas de una pelea para contarla
WINDOW = 3           # minutos sobre los que se mide un vuelco de oro
MIN_SWING = 2000     # vuelco de oro de equipo (en tres minutos) que merece una frase
MAX_MOMENTS = 5
TOWERS_SHOWN = 2


def clock(minutes):
    s = int(round(minutes * 60))
    return f"{s // 60}:{s % 60:02d}"


def _gold(v):
    sign = "+" if v > 0 else "−" if v < 0 else "±"
    return f"{sign}{abs(v) / 1000:.1f}k".replace(".", ",")


def _team_of(a, pid):
    p = (a.get("players") or {}).get(str(pid))
    return p["team"] if p else None


def fights(a):
    """Las peleas: grupos de bajas seguidas. [{t0, t1, mine, theirs}] con las bajas que hizo tu equipo y las que hizo el rival (una baja de torre o de
    súbdito, sin campeón asesino, no cuenta para ninguno)."""
    kills = sorted((k for k in a.get("kills") or [] if k.get("t") is not None), key=lambda k: k["t"])
    groups, cur = [], []
    for k in kills:
        if cur and k["t"] - cur[-1]["t"] > FIGHT_GAP:
            groups.append(cur)
            cur = []
        cur.append(k)
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        mine = theirs = 0
        for k in g:
            team = _team_of(a, k.get("killer"))
            if team is None:
                continue
            if team == a["team"]:
                mine += 1
            else:
                theirs += 1
        if mine + theirs >= MIN_FIGHT:
            out.append({"t0": g[0]["t"], "t1": g[-1]["t"], "mine": mine, "theirs": theirs})
    return out


def gold_series(a):
    """Diferencia de oro de equipo por minuto (tu equipo menos el rival), o None si el análisis no la lleva."""
    ps = list((a.get("players") or {}).values())
    mine = [p for p in ps if p["team"] == a["team"]]
    their = [p for p in ps if p["team"] != a["team"]]
    mins = a.get("minutes") or []
    if not mine or not their or not mins or any(len(p.get("gold_s") or []) != len(mins) for p in ps):
        return None
    return [sum(p["gold_s"][i] for p in mine) - sum(p["gold_s"][i] for p in their) for i in range(len(mins))]


def biggest_swing(a, series=None):
    """El vuelco de oro más grande en `WINDOW` minutos: (minuto_inicio, minuto_fin, antes, después) o None si no llega a `MIN_SWING`."""
    tg = gold_series(a) if series is None else series
    mins = a.get("minutes") or []
    if not tg or len(tg) <= WINDOW:
        return None
    best = None
    for i in range(len(tg) - WINDOW):
        d = tg[i + WINDOW] - tg[i]
        if abs(d) >= MIN_SWING and (best is None or abs(d) > abs(best[0])):
            best = (d, i)
    if not best:
        return None
    _d, i = best
    return mins[i], mins[i + WINDOW], tg[i], tg[i + WINDOW]


def _objective_text(x, mine):
    what = x.get("what") or "objetivo"
    art = {"Barón": "el Barón", "Atakhan": "a Atakhan"}.get(what, f"el {what}")
    return f"{'tu equipo' if mine else 'el rival'} se llevó {art}"


def moments(a):
    """Los momentos que inclinaron la partida, en orden: [{t, tone, text, key}], como mucho `MAX_MOMENTS`."""
    if not a or "team" not in a:
        return []
    out = []
    swing = biggest_swing(a)
    fs = fights(a)
    if swing:
        t0, t1, before, after = swing
        lost = after < before
        inside = [f for f in fs if f["t1"] >= t0 - 0.5 and f["t0"] <= t1 + 0.5]
        signo = -1 if lost else 1   # la pelea que se cuenta va en el mismo sentido que el vuelco (si no, el titular se contradice)
        main = max((f for f in inside if (f["mine"] - f["theirs"]) * signo > 0), key=lambda f: abs(f["mine"] - f["theirs"]), default=None)
        txt = f"Entre el minuto {t0:.0f} y el {t1:.0f} el oro de equipo pasó de {_gold(before)} a {_gold(after)}"
        if main and main["mine"] != main["theirs"]:
            txt += f": pelea de {main['mine']} bajas vuestras contra {main['theirs']} suyas en el minuto {main['t0']:.0f}"
        out.append({"t": t0, "tone": "bad" if lost else "good", "text": txt + ".", "key": "swing"})
    elif fs:
        main = max(fs, key=lambda f: abs(f["mine"] - f["theirs"]))
        if main["mine"] != main["theirs"]:
            ganada = main["mine"] > main["theirs"]
            out.append({"t": main["t0"], "tone": "good" if ganada else "bad", "key": "fight",
                        "text": f"La pelea más desigual fue en el minuto {main['t0']:.0f}: {main['mine']} bajas vuestras contra {main['theirs']} suyas."})
    for x in sorted((x for x in a.get("objectives") or [] if x.get("type") in ("BARON_NASHOR", "ATAKHAN") and x.get("team") is not None), key=lambda x: x["t"]):   # sin equipo conocido (matador 0) no se atribuye a nadie
        mine = x.get("team") == a["team"]
        out.append({"t": x["t"], "tone": "good" if mine else "bad", "key": "objective", "text": f"Minuto {x['t']:.0f}: {_objective_text(x, mine)}."})
    inhibs = [t for t in a.get("towers") or [] if "INHIB" in str(t.get("kind", "")).upper()]
    for t in sorted(inhibs, key=lambda t: t["t"])[:1]:
        mine_lost = t.get("owner") == a["team"]
        out.append({"t": t["t"], "tone": "bad" if mine_lost else "good", "key": "inhib",
                    "text": f"Minuto {t['t']:.0f}: {'cayó vuestro primer inhibidor' if mine_lost else 'tirasteis su primer inhibidor'}."})
    towers = sorted((t for t in a.get("towers") or [] if "INHIB" not in str(t.get("kind", "")).upper()), key=lambda t: t["t"])
    if towers:
        first = towers[0]
        mine_lost = first.get("owner") == a["team"]
        out.append({"t": first["t"], "tone": "bad" if mine_lost else "good", "key": "tower",
                    "text": f"Minuto {first['t']:.0f}: {'cayó vuestra primera torre' if mine_lost else 'tirasteis la primera torre rival'}."})
    out.sort(key=lambda m: m["t"])
    if len(out) > MAX_MOMENTS:   # se quedan el vuelco de oro y los de más peso (objetivos épicos, inhibidor), no las torres sueltas
        keep = {"swing": 0, "fight": 0, "objective": 1, "inhib": 2, "tower": 3}
        out = sorted(sorted(out, key=lambda m: keep.get(m["key"], 9))[:MAX_MOMENTS], key=lambda m: m["t"])
    return out


def headline(a, items=None):
    """Una frase que resume cómo se decidió: según quién llevó la delantera a mitad de partida y quién ganó. '' si no se sabe."""
    tg = gold_series(a)
    if not tg or not a or "win" not in a:
        return ""
    mins = a.get("minutes") or []
    if not mins or mins[-1] < 12:
        return ""
    win = bool(a["win"])
    best, worst = max(tg), min(tg)
    if not win and best >= 2500:
        return f"Llegasteis a ir por delante ({_gold(best)} en el minuto {mins[tg.index(best)]:.0f}) y la ventaja se os escapó."
    if win and worst <= -2500:
        return f"Ibais por detrás ({_gold(worst)} en el minuto {mins[tg.index(worst)]:.0f}) y le disteis la vuelta."
    i = min(range(len(mins)), key=lambda j: abs(mins[j] - mins[-1] / 2))
    mid = tg[i]
    if abs(mid) < 1500:
        return "La partida estuvo igualada a mitad y se decidió en la segunda mitad." if win else "La partida estuvo igualada a mitad y la perdisteis en la segunda mitad."
    if mid > 0 and win:
        return "Llegasteis por delante a mitad de partida y lo convertisteis en victoria."
    if mid > 0 and not win:
        return "Llegasteis por delante a mitad de partida y la ventaja se os escapó."
    if mid < 0 and win:
        return "Ibais por detrás a mitad de partida y le disteis la vuelta."
    return "Ibais por detrás a mitad de partida y no pudisteis remontar."


def story(a):
    """(frase, momentos) listos para enseñar; ('', []) si no hay con qué contar nada."""
    items = moments(a)
    line = headline(a)
    return (line, items) if (line or items) else ("", [])
