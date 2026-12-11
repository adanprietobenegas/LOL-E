"""Perfil propio y datos de los jugadores de tu equipo, todo leído de tu cliente de LoL (nada sale a internet)."""
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import history
import modos

TIERS_ES = {"IRON": "Hierro", "BRONZE": "Bronce", "SILVER": "Plata", "GOLD": "Oro", "PLATINUM": "Platino",
            "EMERALD": "Esmeralda", "DIAMOND": "Diamante", "MASTER": "Maestro", "GRANDMASTER": "Gran Maestro",
            "CHALLENGER": "Aspirante"}
APEX = ("MASTER", "GRANDMASTER", "CHALLENGER")
SR_QUEUES = modos.SR_QUEUES
RANKED_QUEUES = modos.RANKED_QUEUES
CACHE_TTL = 600  # los datos de un jugador valen 10 minutos
CACHE_TTL_FALLO = 45   # ...salvo si alguna lectura falló: ese perfil a medias solo vale unos segundos
_CACHE_LOCK = threading.Lock()
CACHE_MAX = 120   # perfiles que se guardan a la vez en memoria


on_fail = None   # lo pone lol_advisor: deja rastro de una lectura fallida (este módulo no puede importarlo: sería circular)


def _fail(where):
    if on_fail:
        on_fail(where)


def rank_info(q):
    if not q or not q.get("tier") or str(q["tier"]).upper() in ("NONE", "NA", "UNRANKED"):
        return None   # sin clasificar (el cliente manda «NONE» en vez de dejarlo vacío)
    t = q["tier"].upper()
    w, l = q.get("wins", 0), q.get("losses", 0)
    warn = q.get("warnings") if isinstance(q.get("warnings"), dict) else {}
    return {"key": t, "tier": TIERS_ES.get(t, t.title()), "div": "" if t in APEX else q.get("division", ""),
            "lp": q.get("leaguePoints", 0), "w": w, "l": l, "wr": (w / (w + l)) if w + l else 0.0,
            "series": str(q.get("miniSeriesProgress") or ""), "demotion": int(warn.get("demotionWarning") or 0)}


def rank_note(rk):
    """Una frase sobre tu posición en la división, solo con lo que da el cliente: serie de ascenso en curso, aviso de descenso o estar en el límite (10 PL o menos,
    fuera de los rangos altos). '' si no hay nada que decir. No se inventa ninguna regla de descenso."""
    if not rk:
        return ""
    series = "".join(rk.get("series") or "")
    if series and set(series.upper()) <= set("WLN"):
        gano, perdi = series.upper().count("W"), series.upper().count("L")
        return f"Serie de ascenso en curso: {gano} victorias y {perdi} derrotas."
    if rk.get("demotion"):
        return "El cliente marca un aviso de descenso en este rango."
    if rk.get("key") not in APEX and rk.get("lp", 99) <= 10:
        return f"Estás cerca del límite de la división ({rk['lp']} PL)."
    return ""


def load_profile(lcu):
    """Tu invocador: nombre, nivel, icono y rango en Solo/Dúo y Flexible."""
    me = lcu.get("/lol-summoner/v1/current-summoner") or {}
    qm = (lcu.get("/lol-ranked/v1/current-ranked-stats") or {}).get("queueMap", {})
    return {"name": me.get("gameName", ""), "tag": me.get("tagLine", ""), "level": me.get("summonerLevel", 0),
            "icon": me.get("profileIconId", 0), "puuid": me.get("puuid", ""),
            "solo": rank_info(qm.get("RANKED_SOLO_5x5")), "flex": rank_info(qm.get("RANKED_FLEX_SR")),
            "prem": rank_info(qm.get("RANKED_PREMADE_5x5")),
            "extra": load_extra(lcu)}


def load_extra(lcu):
    """Rango máximo, retos, honor y maestría total, leídos de tu cliente. Cada dato es opcional: si falta, no se muestra."""
    out = {}
    try:
        st = lcu.get("/lol-ranked/v1/current-ranked-stats") or {}
        qm = st.get("queueMap") or {}
        solo = qm.get("RANKED_SOLO_5x5") or {}
        order = {"I": 0, "II": 1, "III": 2, "IV": 3}
        entries = [e for e in list(qm.values()) + [st.get("highestRankedEntry") or {}] if isinstance(e, dict)]
        best = [(e.get("highestTier") or "").upper() for e in entries]
        tiers = list(TIERS_ES)
        peak_t = (st.get("highestCurrentSeasonReachedTierSR") or "").upper()
        if not peak_t or peak_t == "NONE":  # sin dato global: el mejor de las colas
            peak_t = max((t for t in best if t in tiers), key=tiers.index, default="")
        if peak_t and peak_t not in ("NONE", "NA"):
            divs = [e.get("highestDivision") for e in entries if (e.get("highestTier") or "").upper() == peak_t and e.get("highestDivision") in order]
            out["peak"] = {"key": peak_t, "tier": TIERS_ES.get(peak_t, peak_t.title()),
                           "div": "" if peak_t in APEX else (min(divs, key=order.get) if divs else "")}
        prev_t = (solo.get("previousSeasonEndTier") or st.get("highestPreviousSeasonEndTier") or "").upper()
        if prev_t and prev_t not in ("NONE", "NA"):
            out["prev"] = {"key": prev_t, "tier": TIERS_ES.get(prev_t, prev_t.title()),
                           "div": "" if prev_t in APEX else (solo.get("previousSeasonEndDivision") or st.get("highestPreviousSeasonEndDivision") or "").replace("NA", "")}
    except Exception:
        _fail("Leer tu rango máximo")
    try:
        ch = lcu.get("/lol-challenges/v1/summary-player-data/local-player") or {}
        lvl = (ch.get("overallChallengeLevel") or "").upper()
        if lvl and lvl != "NONE":
            cats = [{"cat": c.get("category", ""), "level": (c.get("level") or "").upper(), "pct": c.get("positionPercentile"),
                     "pts": c.get("current", 0), "max": c.get("max", 0)} for c in ch.get("categoryProgress") or [] if c.get("level")]
            out["challenges"] = {"level": lvl, "pct": ch.get("positionPercentile"), "points": ch.get("totalChallengeScore", 0),
                                 "next": ch.get("pointsUntilNextRank", 0), "cats": cats}
    except Exception:
        _fail("Leer tus retos")
    try:
        out["honor"] = (lcu.get("/lol-honor-v2/v1/profile") or {}).get("honorLevel")
    except Exception:
        _fail("Leer tu honor")
    try:
        sc = lcu.get("/lol-champion-mastery/v1/local-player/champion-mastery-score")
        if isinstance(sc, (int, float)):
            out["mastery_score"] = int(sc)
    except Exception:
        _fail("Leer tu puntuación de maestría")
    return out


def _role(p):
    return history.role_of(p)   # no la etiqueta cruda del cliente: ver history.role_of


_cache = {}


def marks_info(st):
    """Rango más alto de la temporada y rango con el que terminó la anterior."""
    out = {}
    pk = (st.get("highestCurrentSeasonReachedTierSR") or "").upper()
    if pk and pk not in ("NONE", "NA"):
        out["peak"] = TIERS_ES.get(pk, pk.title())
    pv = (st.get("highestPreviousSeasonEndTier") or "").upper()
    if pv and pv not in ("NONE", "NA"):
        dv = (st.get("highestPreviousSeasonEndDivision") or "").replace("NA", "")
        out["prev"] = (TIERS_ES.get(pv, pv.title()) + (" " + dv if dv and pv not in APEX else "")).strip()
    return out


def recent_stats(recent, sr, allrec):
    """Cifras de sus últimas partidas de Grieta: KDA, CS, daño, visión, racha, campeones y líneas."""
    st = {"n": len(recent)}
    if recent:
        mins = sum(x["dur"] for x in recent) / 60 or 1
        k, d, a = (sum(x[f] for x in recent) for f in "kda")
        st.update(k=k / len(recent), d=d / len(recent), a=a / len(recent), kda=(k + a) / max(1, d), cspm=sum(x["cs"] for x in recent) / mins,
                  dpm=sum(x["dmg"] for x in recent) / mins, vpm=sum(x["vis"] for x in recent) / mins,
                  dur=sum(x["dur"] for x in recent) / len(recent))
        run = 0
        for x in recent:
            if run == 0:
                run = 1 if x["w"] else -1
            elif (run > 0) == x["w"]:
                run += 1 if run > 0 else -1
            else:
                break
        st["streak"] = run
    by = {}
    for x in sr:
        b = by.setdefault(x["c"], [0, 0, 0, 0, 0])
        b[0] += 1; b[1] += x["w"]; b[2] += x["k"]; b[3] += x["d"]; b[4] += x["a"]
    st["champs"] = [{"c": c, "n": b[0], "w": b[1], "kda": (b[2] + b[4]) / max(1, b[3])} for c, b in sorted(by.items(), key=lambda kv: -kv[1][0])[:5]]
    rc = Counter(x["role"] for x in sr if x["role"])
    tot = sum(rc.values()) or 1
    st["roles"] = [(r, n / tot) for r, n in rc.most_common(3)]
    st["sr_n"] = len(sr)
    if st["champs"] and len(sr) >= 6 and st["champs"][0]["n"] / len(sr) >= .5:
        st["otp"] = st["champs"][0]["c"]
    if allrec:
        st["last_days"] = max(0, (time.time() * 1000 - max(x["t"] for x in allrec)) / 86400000)
    return st


def fetch_player(lcu, puuid):
    """Resumen de un jugador: nombre, nivel, rangos, últimas partidas, campeones y roles habituales y maestrías."""
    hit = _cache.get(puuid)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    out = {"puuid": puuid, "name": "", "level": 0, "icon": 0, "solo": None, "flex": None, "recent": [], "wr10": None,
           "top": [], "roles": [], "mastery": {}}
    s = lcu.get(f"/lol-summoner/v1/summoners-by-puuid-cached/{puuid}") or {}
    out.update(name=s.get("gameName") or s.get("displayName") or "", level=s.get("summonerLevel", 0), icon=s.get("profileIconId", 0))
    qm = (lcu.get(f"/lol-ranked/v1/ranked-stats/{puuid}") or {}).get("queueMap", {})
    out["solo"], out["flex"] = rank_info(qm.get("RANKED_SOLO_5x5")), rank_info(qm.get("RANKED_FLEX_SR"))
    out["prem"] = rank_info(qm.get("RANKED_PREMADE_5x5"))   # clasificatorias de 5: su propia escalera
    out["marks"] = marks_info(lcu.get(f"/lol-ranked/v1/ranked-stats/{puuid}") or {})
    completo = True   # si una lectura falla, el perfil sale a medias y no debe valer 10 minutos
    try:
        games = lcu.get(f"/lol-match-history/v1/products/lol/{puuid}/matches?begIndex=0&endIndex=20", timeout=20)["games"]["games"]
        rec = []
        for g in games:
            pa = history.my_part(g, puuid)   # por puuid; nunca «el primero» si la lista trajera a los diez
            if pa is None or history.is_practice(g):
                continue
            st = pa["stats"]
            rec.append({"c": pa["championId"], "w": bool(st["win"]), "q": g.get("queueId"), "role": _role(pa),
                        "k": st.get("kills", 0), "d": st.get("deaths", 0), "a": st.get("assists", 0),
                        "cs": st.get("totalMinionsKilled", 0) + st.get("neutralMinionsKilled", 0),
                        "dmg": st.get("totalDamageDealtToChampions", 0), "vis": st.get("visionScore", 0),
                        "dur": g.get("gameDuration", 0), "t": g.get("gameCreation", 0)})
        sr = [x for x in rec if x["q"] in SR_QUEUES]
        base = [x for x in sr if x["q"] in RANKED_QUEUES] or sr
        out["recent"] = base[:10]
        if out["recent"]:
            out["wr10"] = sum(x["w"] for x in out["recent"]) / len(out["recent"])
        out["top"] = [c for c, _ in Counter(x["c"] for x in sr).most_common(3)]
        out["roles"] = [r for r, _ in Counter(x["role"] for x in sr if x["role"]).most_common(2)]
        out["stats"] = recent_stats(out["recent"], sr, rec)
    except Exception:
        completo = False
        _fail("Leer las partidas de un jugador")
    try:
        ms = lcu.get(f"/lol-champion-mastery/v1/{puuid}/champion-mastery") or []
        out["mastery"] = {m["championId"]: m["championPoints"] for m in ms}
        out["mastery_top"] = [{"c": m["championId"], "pts": m["championPoints"], "lvl": m.get("championLevel", 0), "last": m.get("lastPlayTime", 0)}
                              for m in sorted(ms, key=lambda m: -m["championPoints"])[:5]]
    except Exception:
        completo = False
        _fail("Leer las maestrías de un jugador")
    with _CACHE_LOCK:   # varios hilos leen jugadores a la vez: sin candado, la poda recorría un dict que otro cambiaba
        if len(_cache) >= CACHE_MAX:   # una sesión de horas veía perfiles de cientos de jugadores que nunca se soltaban: se tiran los caducados y, si hace falta, los más viejos
            ahora = time.time()
            for k in [k for k, v in list(_cache.items()) if ahora - v[0] > CACHE_TTL]:
                _cache.pop(k, None)
            for k, _v in sorted(list(_cache.items()), key=lambda kv: kv[1][0])[:max(0, len(_cache) - CACHE_MAX // 2)]:
                _cache.pop(k, None)
        _cache[puuid] = (time.time() if completo else time.time() - CACHE_TTL + CACHE_TTL_FALLO, out)   # un fallo suelto (corte, tiempo agotado) se vuelve a intentar pronto
    return out


def team_puuids(lcu, session):
    """[(celda, puuid)] de tus aliados (sin ti). Si el cliente no da el puuid, se resuelve por el id de invocador."""
    me = session["localPlayerCellId"]
    res = []
    for p in session["myTeam"]:
        if p["cellId"] == me:
            continue
        pu = p.get("puuid") or ""
        if not pu and p.get("summonerId"):
            pu = (lcu.get(f"/lol-summoner/v1/summoners/{p['summonerId']}") or {}).get("puuid", "")
        res.append((p["cellId"], pu))
    return res


def fetch_team(lcu, session, emit, party=()):
    """Carga en paralelo a tus aliados y va avisando con emit({puuid: datos}) cada vez que llega uno."""
    found = {}
    pus = [pu for _, pu in team_puuids(lcu, session) if pu]
    # en algunas colas (clasificatorias de 5, Clash) el cliente enseña también los nombres del equipo rival: se leen primero (deciden los bans)
    rivals = [p["puuid"] for p in session.get("theirTeam", []) if p.get("puuid")]
    pus = rivals + [pu for pu in pus if pu not in rivals]
    pus += [pu for pu in party if pu not in pus]   # tu dúo también cuando el cliente oculta quién es cada aliado
    if not pus:
        emit({})
        return

    def one(pu):
        try:
            found[pu] = fetch_player(lcu, pu)
        except Exception:
            found[pu] = {"puuid": pu, "name": "", "error": True}
        emit(dict(found))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, pus))


ROLE_ORDER = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"]


def game_roster(gf, my_puuid):
    """Los 10 jugadores de la partida en curso a partir de la sesión de gameflow (pantalla de carga y partida):
    [{team: «ally»|«enemy», cid, puuid, role, spells, me}], aliados primero y por línea. None si el cliente aún no los da
    o si no se sabe cuál es tu equipo (espectador)."""
    gd = (gf or {}).get("gameData") or {}
    one, two = gd.get("teamOne") or [], gd.get("teamTwo") or []
    if not one and not two:
        return None
    spells = {s.get("puuid"): [s.get("spell1Id", 0), s.get("spell2Id", 0)] for s in gd.get("playerChampionSelections") or [] if s.get("puuid")}
    # Las listas de equipo pueden venir cortas aunque la de selecciones traiga a los diez (visto el 09/12: un equipo con 3). Si solo le falta gente a uno,
    # los que no están en ninguno son de ese: con cuenta, campeón y hechizos (la línea la pone luego el juego en vivo).
    dentro = {p.get("puuid") for p in one + two}
    fuera = [{"puuid": s["puuid"], "championId": s["championId"]} for s in gd.get("playerChampionSelections") or []
             if s.get("puuid") and s["puuid"] not in dentro and s.get("championId")]
    if fuera and max(len(one), len(two)) == 5 and min(len(one), len(two)) == 5 - len(fuera):
        one, two = (one + fuera, two) if len(one) < 5 else (one, two + fuera)
    mine = next((t for t in (one, two) if any(p.get("puuid") == my_puuid for p in t)), None) if my_puuid else None
    if mine is None:
        return None
    out = []
    for team, lst in (("ally", mine), ("enemy", two if mine is one else one)):
        for p in lst:
            pu = p.get("puuid") or ""
            role = (p.get("selectedPosition") or "").upper()
            role = "SUPPORT" if role == "UTILITY" else role
            out.append({"team": team, "cid": p.get("championId") or 0, "puuid": pu, "role": role if role in ROLE_ORDER else "",
                        "spells": spells.get(pu, []), "me": bool(pu) and pu == my_puuid, "icon": p.get("profileIconId", 0)})
    out.sort(key=lambda x: (x["team"] != "ally", ROLE_ORDER.index(x["role"]) if x["role"] else 9))
    return out


def complete_roster(roster, snap):
    """El cliente a veces entrega 9 de los 10 (visto en partidas reales, aun releyendo): el que falta se añade con lo que da el juego en vivo
    (campeón y línea, sin cuenta). Devuelve la lista nueva, o None si no hay nada que añadir o no se puede saber sin riesgo de duplicar."""
    mine = (snap or {}).get("me_team")
    if not roster or not mine:
        return None
    if len(roster) > 10 or len((snap or {}).get("players") or []) > 10:   # Arena (equipos de tres, todos «ORDER» en la API en vivo): no es 5 contra 5, no se completa nada
        return None
    added, lineas = [], False
    roster = [dict(x) for x in roster]
    for team in ("ally", "enemy"):
        have = [x for x in roster if x["team"] == team]
        seen = [p for p in snap.get("players") or [] if (p["team"] == mine) == (team == "ally")]
        for x in have:   # los que llegaron sin línea la toman del juego en vivo, si nadie de su equipo la tiene ya
            if x["cid"] and not x["role"]:
                role = next(((p.get("pos") or "").upper() for p in seen if p["cid"] == x["cid"]), "")
                role = "SUPPORT" if role == "UTILITY" else role
                if role in ROLE_ORDER and not any(y["role"] == role for y in have):
                    x["role"], lineas = role, True
        if len(have) >= len(seen) or any(not x["cid"] for x in have):   # con alguien sin campeón no se sabe cuál falta
            continue
        left = [x["cid"] for x in have]
        for p in seen:
            if p["cid"] in left:
                left.remove(p["cid"])
            elif p["cid"] and len(have) + len([a for a in added if a["team"] == team]) < len(seen):
                role = (p.get("pos") or "").upper()
                role = "SUPPORT" if role == "UTILITY" else role
                added.append({"team": team, "cid": p["cid"], "puuid": "", "role": role if role in ROLE_ORDER else "", "spells": [], "me": False, "icon": 0})
    if not added and not lineas:
        return None
    return sorted(roster + added, key=lambda x: (x["team"] != "ally", ROLE_ORDER.index(x["role"]) if x["role"] else 9))


def fetch_roster(lcu, roster, emit, progress=None, known=None):
    """Lee en paralelo el perfil de los jugadores de la partida (incluido el tuyo) y avisa UNA sola vez con emit({puuid: datos}) cuando han llegado todos (así la pantalla se dibuja una vez, sin recargarse por cada jugador).
    `progress(hechos, total)` va diciendo cuántos faltan, para un contador sin redibujar nada."""
    found = dict(known or {})   # lo ya leído (si se vuelve a leer la lista porque faltaba alguien, no se piden otra vez los que ya están)
    pus = [x["puuid"] for x in roster if x["puuid"] and x["puuid"] not in found]   # también el tuyo: tus 10 últimas y tu rendimiento salen igual que los de los demás
    if not pus:
        emit(dict(found))
        return

    def one(pu):
        try:
            found[pu] = fetch_player(lcu, pu)
        except Exception:
            found[pu] = {"puuid": pu, "name": "", "error": True}
        if progress:
            progress(len([p for p in pus if p in found]), len(pus))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, pus))
    emit(dict(found))


NAMES = {}   # {puuid: nombre} de quien va contigo: se sabe ya en la sala, antes de que termine de leerse su perfil


def lobby_party(lcu, my_puuid):
    """Puuids del resto de tu grupo (dúo o grupo de 5) mientras estás en la sala."""
    lob = lcu.get("/lol-lobby/v2/lobby")
    if not lob:
        return None
    party = {m["puuid"] for m in lob.get("members", []) if m.get("puuid") and m["puuid"] != my_puuid}
    for pu in party - set(NAMES):
        try:
            s = lcu.get(f"/lol-summoner/v1/summoners-by-puuid-cached/{pu}") or {}
            name = s.get("gameName") or s.get("displayName") or ""
            if name:
                NAMES[pu] = name
        except Exception:
            pass   # el nombre llegará con su perfil
    return party
