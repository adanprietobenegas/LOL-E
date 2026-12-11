"""Partida en vivo: convierte lo que devuelve la API local del juego (puerto 2999, solo existe durante la partida) en un resumen
para la pantalla. Sin red ni ventana: solo datos, para poder probarlo.

Entrada: el JSON de /liveclientdata/allgamedata. Salida de `summarize`:
  {"t": segundos de partida, "mode": «CLASSIC», «KIWI»…, "gold": tu oro, "me_team": «ORDER»|«CHAOS»|«»,
   "players": [{"cid", "name", "team", "me", "level", "k", "d", "a", "cs", "dead", "respawn", "items": [ids], "value", "pos"}],
   "teams": {"ORDER": {"kills", "value", "towers", "inhibs", "dragons", "barons", "heralds", "grubs"}, "CHAOS": {…}}}
«value» es el oro gastado en objetos que lleva ahora (suma de los precios de lo que tiene en el inventario): una estimación, no el
oro total que ha ganado. Todo lo que falte en los datos queda en 0 o vacío: la API cambia entre modos y parches.
"""
import re

PREFIX = "game_character_displayname_"
ORDER = {"TOP": 0, "JUNGLE": 1, "MIDDLE": 2, "BOTTOM": 3, "UTILITY": 4, "SUPPORT": 4}
EMPTY_TEAM = {"kills": 0, "value": 0, "towers": 0, "inhibs": 0, "dragons": 0, "barons": 0, "heralds": 0, "grubs": 0}


def champ_id(p, champs):
    """Id del campeón de un jugador: por su clave interna (la del icono) y, si no, por su nombre; 0 si no se reconoce."""
    raw = (p.get("rawChampionName") or "").replace(PREFIX, "").lower()
    name = (p.get("championName") or "").lower()
    for cid, c in champs.items():
        if raw and c.get("icon", "").lower() == raw:
            return cid
    for cid, c in champs.items():
        if name and c.get("name", "").lower() == name:
            return cid
    return 0


def item_value(items, items_db=None):
    """Oro en objetos: coste completo (por unidades) de lo que lleva, sin consumibles ni la baliza (coste 0). El «price» de la API en vivo es solo
    lo que costó la última combinación (un objeto terminado valdría menos que sus piezas), así que manda el catálogo; «price» queda para lo que no esté."""
    total = 0
    for i in items or []:
        if i.get("consumable"):
            continue
        known = (items_db or {}).get(i.get("itemID"))
        total += int((known.get("g") if known else i.get("price")) or 0) * max(1, int(i.get("count") or 1))
    return total


def _names(p):
    return {x for x in (p.get("riotId"), p.get("summonerName"), p.get("riotIdGameName")) if x}


def team_of_name(name, players):
    """Equipo del jugador con ese nombre (el que traen los eventos), o «» si no se encuentra."""
    exact = next((p["team"] for p in players if name and name in p.get("full", ())), "")   # el nombre completo manda sobre el corto, que pueden compartir dos jugadores
    return exact or next((p["team"] for p in players if name and name in p["names"]), "")


def _side(code):
    """Equipo AL QUE PERTENECÍA la estructura destruida. Formato real (comprobado en una partida de la Grieta): «Turret_TOrder_L0_P3_…» y
    «Inhib_TChaos_L2_P1_…»; se aceptan también «_T1_» (azul) y «_T2_» (rojo) por si algún modo los usa."""
    for tag, team in (("_TOrder_", "ORDER"), ("_TChaos_", "CHAOS"), ("_T1_", "ORDER"), ("_T2_", "CHAOS")):
        if tag in (code or ""):
            return team
    return ""


def unseen(players, team):
    """¿Hay alguien de ese equipo del que aún no se ha visto ningún objeto? Los del rival llegan según se ven: sin ellos, su total no se puede comparar."""
    return any(p["team"] == team and not p["value"] for p in players or [])


ORO_GRANDE = 3000   # diferencia de oro en objetos (y un 12 % del total) que por sí sola vale doble en `game_state`
ORO_MIN = 1000   # diferencia mínima de oro en objetos (de todo el equipo) para contar como señal en `game_state`


def game_state(snap):
    """Cómo va la partida de un vistazo: («Vais por delante», «good»), («Igualada», «warn») o («Vais por detrás», «bad»), o None si no se sabe qué equipo es el tuyo.
    Cuentan cuatro datos que se ven en pantalla: el oro en objetos (con diferencia de un 4 % o más y de ORO_MIN, y solo si ya se han visto los objetos de todos; una ventaja de
    ORO_GRANDE y un 12 % o más cuenta doble), las bajas (un 15 % del total o más y 3 de diferencia, desde 6 bajas), las torres derribadas (2 de diferencia antes del 14:00, 1 después)
    y los objetivos (dragón y Heraldo valen 1, larvas 0,5 y Barón 2; con una diferencia de 2 o más). Con dos puntos a favor, o en contra, decide; si no, igualada."""
    teams, mine = (snap or {}).get("teams") or {}, (snap or {}).get("me_team")
    other = next((k for k in teams if k != mine), None)
    if not mine or mine not in teams or other is None:
        return None
    a, b = teams[mine], teams[other]
    score = 0
    total = a.get("value", 0) + b.get("value", 0)
    t = snap.get("t") or 99999   # sin reloj (otras pruebas) se trata como partida avanzada
    if total >= 3000 and not unseen(snap.get("players"), other):
        dif = a["value"] - b["value"]
        gap = dif / total
        score += 1 if gap >= 0.04 and dif >= ORO_MIN else -1 if gap <= -0.04 and dif <= -ORO_MIN else 0   # 4 % de unos 8.000 de oro son 320: quién volvió a base último
        if abs(dif) >= ORO_GRANDE and abs(gap) >= 0.12:   # +7.300 de oro en objetos con las bajas a 17-15 salía «Igualada» (visto en una partida real, minuto 14): una ventaja así vale por dos señales
            score += 1 if dif > 0 else -1
    kills = a.get("kills", 0) + b.get("kills", 0)
    if kills >= 6:
        dif = a["kills"] - b["kills"]
        gap = dif / kills
        score += 1 if gap >= 0.15 and dif >= 3 else -1 if gap <= -0.15 and dif <= -3 else 0   # 7-5 son 16,7 % y 2 bajas: no dice nada
    towers = a.get("towers", 0) - b.get("towers", 0)
    need = 1 if t >= 840 else 2   # antes del 14:00 una torre de diferencia es una torre de diferencia, no una partida
    score += 1 if towers >= need else -1 if towers <= -need else 0
    peso = lambda t: t.get("dragons", 0) + t.get("heralds", 0) + 2 * t.get("barons", 0) + 0.5 * t.get("grubs", 0)
    objetivos = peso(a) - peso(b)   # con 0·3 dragones, 0·1 Heraldo y 0·3 larvas la partida no estaba «igualada», aunque el oro y las bajas lo parecieran
    score += 1 if objetivos >= 2 else -1 if objetivos <= -2 else 0
    return ("Vais por delante", "good") if score >= 2 else ("Vais por detrás", "bad") if score <= -2 else ("Igualada", "warn")


def summarize(d, champs, items_db=None):
    """Resumen de una muestra de la API en vivo; None si no se parece a una (sin jugadores)."""
    if not isinstance(d, dict) or not d.get("allPlayers"):
        return None
    ap = d.get("activePlayer") or {}
    full = {x for x in (ap.get("riotId"), ap.get("summonerName")) if x}
    short = {x for x in (ap.get("riotIdGameName"),) if x}
    # «tú»: primero por el nombre completo (con etiqueta); el nombre sin etiqueta solo vale si lo lleva un único jugador (dos «Ahri#EUW» y «Ahri#1234» no son el mismo)
    by_full = [i for i, p in enumerate(d["allPlayers"]) if full & {x for x in (p.get("riotId"), p.get("summonerName")) if x}]
    by_short = [i for i, p in enumerate(d["allPlayers"]) if short & _names(p)]
    me_idx = set(by_full) if len(by_full) == 1 else set(by_short) if len(by_short) == 1 and not by_full else set()
    players = []
    for idx, p in enumerate(d["allPlayers"]):
        sc = p.get("scores") or {}
        items = [i for i in (p.get("items") or []) if i.get("itemID")]
        players.append({"cid": champ_id(p, champs), "name": p.get("championName") or "", "team": p.get("team") or "",
                        "me": idx in me_idx, "names": _names(p), "full": {x for x in (p.get("riotId"), p.get("summonerName")) if x}, "level": int(p.get("level") or 0),
                        "k": int(sc.get("kills") or 0), "d": int(sc.get("deaths") or 0), "a": int(sc.get("assists") or 0),
                        "cs": int(sc.get("creepScore") or 0), "ward": float(sc["wardScore"]) if sc.get("wardScore") is not None else None, "dead": bool(p.get("isDead")), "respawn": float(p.get("respawnTimer") or 0),
                        "items": [i["itemID"] for i in sorted(items, key=lambda i: i.get("slot", 0))],
                        "value": item_value(items, items_db), "pos": p.get("position") or ""})
    teams = {"ORDER": dict(EMPTY_TEAM), "CHAOS": dict(EMPTY_TEAM)}
    for p in players:
        t = teams.setdefault(p["team"], dict(EMPTY_TEAM))
        t["kills"] += p["k"]
        t["value"] += p["value"]
    for e in (d.get("events") or {}).get("Events") or []:
        n = e.get("EventName")
        if n in ("TurretKilled", "InhibKilled"):
            lost = _side(e.get(n))
            gainer = {"ORDER": "CHAOS", "CHAOS": "ORDER"}.get(lost)
            if gainer:
                teams[gainer]["towers" if n == "TurretKilled" else "inhibs"] += 1
        elif n in ("DragonKill", "BaronKill", "HeraldKill", "HordeKill"):   # HordeKill: una larva del vacío (salen tres juntas)
            who = team_of_name(e.get("KillerName"), players)
            if who:
                teams[who][{"DragonKill": "dragons", "BaronKill": "barons", "HeraldKill": "heralds", "HordeKill": "grubs"}[n]] += 1
    baron_kills = sorted(float(e.get("EventTime") or 0) for e in (d.get("events") or {}).get("Events") or [] if e.get("EventName") == "BaronKill")
    inhib_kills = sorted((float(e.get("EventTime") or 0), _side(e.get("InhibKilled"))) for e in (d.get("events") or {}).get("Events") or []
                         if e.get("EventName") == "InhibKilled" and _side(e.get("InhibKilled")))   # (cuándo cayó, de qué equipo era)
    drake_kills = sorted((float(e.get("EventTime") or 0), str(e.get("DragonType") or "")) for e in (d.get("events") or {}).get("Events") or []
                         if e.get("EventName") == "DragonKill")
    for p in players:
        p.pop("names", None)
        p.pop("full", None)
    me = next((p for p in players if p["me"]), None)
    players.sort(key=lambda p: (0 if p["team"] == "ORDER" else 1, ORDER.get(p["pos"], 9)))   # azul primero, y por línea
    return {"t": float((d.get("gameData") or {}).get("gameTime") or 0), "mode": (d.get("gameData") or {}).get("gameMode") or "",
            "baron_kills": baron_kills, "drake_kills": drake_kills, "inhib_kills": inhib_kills, "gold": int(ap.get("currentGold") or 0), "me_team": me["team"] if me else "", "players": players, "teams": teams}


def clock(t):
    """«14:32» a partir de los segundos de partida."""
    t = max(0, int(t))
    return f"{t // 60}:{t % 60:02d}"


def after(t):
    """Tiempo que falta, dicho como duración y no como hora de partida: «45 s» o «1:34 min» (un «0:45» pelado se lee como el minuto 0:45 de la partida)."""
    t = max(0, int(t))
    return f"{t} s" if t < 60 else f"{clock(t)} min"


def money(v):
    """«12,4k» para el oro."""
    return f"{v / 1000:.1f}k".replace(".", ",")


def itemization(players, items_db):
    """Qué llevan en objetos los jugadores dados, en oro: daño físico, daño mágico, armadura y resistencia mágica. Sale de las
    etiquetas oficiales de Data Dragon (`items_db`: {id: {"t": etiquetas, "g": coste}}); no cuenta consumibles ni la baliza."""
    ad = ap = armor = mr = 0
    for p in players:
        for iid in p.get("items") or []:
            it = items_db.get(iid) or {}
            tags, gold = set(it.get("t") or []), int(it.get("g") or 0)
            if tags & {"Trinket", "Consumable"} or ("Lane" in tags and "GoldPer" in tags):   # ni baliza, ni consumibles, ni el objeto de misión del apoyo (su oro no es poder)
                continue
            if "SpellDamage" in tags:
                ap += gold
            elif tags & {"Damage", "CriticalStrike", "AttackSpeed"}:
                ad += gold
            if "Armor" in tags:
                armor += gold
            if tags & {"SpellBlock", "MagicResist"}:
                mr += gold
    return {"ad": ad, "ap": ap, "armor": armor, "mr": mr}


def reading(m, minimum=2500, mine=0.0):
    """Frases cortas sobre un equipo rival a partir de `itemization`. Solo habla cuando hay oro suficiente para que signifique algo
    (con un par de objetos sueltos, cualquier porcentaje engaña). `mine`: tu tipo de daño (>0,2 físico, <-0,2 mágico, ver core.lean): solo se aconseja
    penetración de la defensa que de verdad te frena."""
    out = []
    split = damage_split(m, minimum)
    if split:
        out.append(f"Daño del equipo rival, según sus objetos: {split[0]} % físico · {split[1]} % mágico.")
    if m["armor"] + m["mr"] >= minimum:
        if m["armor"] >= 1.8 * m["mr"]:
            out.append("Acumulan armadura: la penetración de armadura rinde más que el daño bruto." if mine > 0.2 else
                       "Acumulan armadura: a tu daño mágico le afecta poco." if mine < -0.2 else "Acumulan armadura.")
        elif m["mr"] >= 1.8 * m["armor"]:
            out.append("Acumulan resistencia mágica: la penetración mágica rinde más que el daño bruto." if mine < -0.2 else
                       "Acumulan resistencia mágica: a tu daño físico le afecta poco." if mine > 0.2 else "Acumulan resistencia mágica.")
        else:
            out.append("Acumulan armadura y resistencia mágica por igual.")
    return out


def duel(snap, opp_cid):
    """(tú, tu rival directo) a partir del resumen y del campeón rival de tu línea; None si falta alguno de los dos."""
    yo = next((p for p in snap.get("players", []) if p["me"]), None)
    if not yo or not opp_cid:
        return None
    rival = next((p for p in snap["players"] if p["cid"] == opp_cid and p["team"] != yo["team"]), None)
    return (yo, rival) if rival else None


def threats(players, team, limit=2):
    """Los rivales que van claramente por delante (se les nota en las bajas): [jugador], del más peligroso al menos. Hace falta que lleven al menos 4 bajas
    y 3 más que muertes; con menos, es el ruido de cualquier partida. Solo marcador real de la API en vivo."""
    hot = [p for p in players if p["team"] == team and p["k"] >= 4 and p["k"] - p["d"] >= 3]
    return sorted(hot, key=lambda p: (p["k"] - p["d"], p["value"]), reverse=True)[:limit]


BARON_SPAWN, BARON_RESPAWN = 1200, 360   # el Barón sale a los 20:00 y 6 min después de caer (parche 26.x; las fuentes coinciden). Dragón, larvas y Heraldo tienen sus propias constantes más abajo; antes no se
# incluyen: las fuentes discrepan y no se ha podido confirmar el tiempo actual
DRAKE_SPAWN, DRAKE_RESPAWN = 300, 300     # dragón elemental: a los 5:00 y 5 min tras caer (wiki oficial, página «Dragon pit»). Con el alma o el Ancestral ya no se avisa: no está confirmado
GRUBS_SPAWN, GRUBS_END = 480, 885         # larvas del Vacío: aparecen a los 8:00, una sola vez por partida, y se van a los 14:45 (wiki oficial, parche 25.09 en adelante)
HERALD_SPAWN, HERALD_END = 900, 1185      # Heraldo de la Grieta: aparece a los 15:00, una sola vez por partida, y se va a los 19:45 (wiki oficial, infobox y parche 25.09; en una partida real, HeraldKill a los 15:41)
INHIB_RESPAWN = 300                       # un inhibidor destruido reaparece a los 5 minutos (wiki: «Destroyed inhibitors respawn after 5 minutes»; sin cambios desde la V4.20)
BARON_WARN = 60                           # se avisa cuando falta menos de este tiempo


def timers(snap):
    """Frase del Barón según el reloj de la partida (estimada: no lee el estado real de la fosa), o None si no toca decir nada.
    Solo en la Grieta (modo CLASSIC)."""
    if not snap or snap.get("mode") != "CLASSIC":
        return None
    t = snap.get("t", 0)
    kills = snap.get("baron_kills") or []
    out = []
    due = (kills[-1] + BARON_RESPAWN) if kills else BARON_SPAWN
    left = due - t
    if 0 < left <= BARON_WARN:
        out.append(f"El Barón {'reaparece' if kills else 'aparece'} en {after(left)} (estimado).")
    elif -300 < left <= 0:
        out.append("El Barón debería estar disponible (estimado).")
    dk = snap.get("drake_kills") or []
    soul = any((tm or {}).get("dragons", 0) >= 4 for tm in (snap.get("teams") or {}).values())   # alma: un equipo con 4 dragones (con 2-2 o 3-1 sigue reapareciendo)
    if not soul and not any(str(k[1]).lower().startswith("elder") for k in dk):
        dl = ((dk[-1][0] + DRAKE_RESPAWN) if dk else DRAKE_SPAWN) - t
        if 0 < dl <= BARON_WARN:
            out.append(f"El dragón {'reaparece' if dk else 'aparece'} en {after(dl)} (estimado).")
        elif -120 < dl <= 0:
            out.append("El dragón debería estar disponible (estimado).")
    grubs = sum((tm or {}).get("grubs", 0) for tm in (snap.get("teams") or {}).values())
    gl = GRUBS_SPAWN - t
    if 0 < gl <= BARON_WARN:
        out.append(f"Las larvas del Vacío aparecen en {after(gl)} (estimado).")
    elif gl <= 0 < GRUBS_END - t and not grubs:
        out.append(f"Las larvas del Vacío siguen en la fosa hasta el minuto {clock(GRUBS_END)} (estimado).")
    heralds = sum((tm or {}).get("heralds", 0) for tm in (snap.get("teams") or {}).values())
    hl = HERALD_SPAWN - t
    if not heralds:
        if 0 < hl <= BARON_WARN:
            out.append(f"El Heraldo de la Grieta aparece en {after(hl)} (estimado).")
        elif hl <= 0 < HERALD_END - t:
            out.append(f"El Heraldo de la Grieta sigue en el mapa hasta el minuto {clock(HERALD_END)} (estimado).")
    down = sorted((tk + INHIB_RESPAWN - t, lost) for tk, lost in (snap.get("inhib_kills") or []) if 0 < tk + INHIB_RESPAWN - t <= INHIB_RESPAWN)
    mine = snap.get("me_team")
    for left, lost in down[:2]:   # los dos que antes reaparecen
        who = "Tu inhibidor" if mine and lost == mine else "Un inhibidor rival" if mine else "Un inhibidor"
        out.append(f"{who} reaparece en {after(left)} (estimado).")
    return " ".join(out) or None


OBJECTIVE_WARN = 30   # segundos de antelación del aviso sonoro de un objetivo


def objective_due(snap, warn=OBJECTIVE_WARN):
    """Los objetivos que aparecen o reaparecen en `warn` segundos o menos, con la misma cuenta que `timers`: [(clave, texto)]. La clave incluye la hora a la que sale
    (el Barón que reaparece a las 26:00 no es el de las 20:00), así que cada aviso suena una sola vez. Vacío fuera de la Grieta."""
    if not snap or snap.get("mode") != "CLASSIC":
        return []
    t = snap.get("t", 0)
    out = []
    kills = snap.get("baron_kills") or []
    due = (kills[-1] + BARON_RESPAWN) if kills else BARON_SPAWN
    if 0 < due - t <= warn:
        out.append((("baron", int(due)), "El Barón sale en medio minuto."))
    dk = snap.get("drake_kills") or []
    soul = any((tm or {}).get("dragons", 0) >= 4 for tm in (snap.get("teams") or {}).values())
    if not soul and not any(str(k[1]).lower().startswith("elder") for k in dk):
        due = (dk[-1][0] + DRAKE_RESPAWN) if dk else DRAKE_SPAWN
        if 0 < due - t <= warn:
            out.append((("drake", int(due)), "El dragón sale en medio minuto."))
    grubs = sum((tm or {}).get("grubs", 0) for tm in (snap.get("teams") or {}).values())
    if not grubs and 0 < GRUBS_SPAWN - t <= warn:
        out.append((("grubs", GRUBS_SPAWN), "Las larvas del Vacío salen en medio minuto."))
    heralds = sum((tm or {}).get("heralds", 0) for tm in (snap.get("teams") or {}).values())
    if not heralds and 0 < HERALD_SPAWN - t <= warn:
        out.append((("herald", HERALD_SPAWN), "El Heraldo de la Grieta sale en medio minuto."))
    return out



def window_note(snap):
    """«Ventana» cuando hay rivales muertos: con 2 o más y más de 15 s de reaparición para el más largo. Es lo que ya muestra el TAB del juego, resumido; no sabe dónde
    está tu equipo ni si el objetivo está cogido, así que solo dice «ventana». '' si no toca. Solo en la Grieta."""
    if not snap or snap.get("mode") != "CLASSIC" or not snap.get("me_team"):
        return ""
    jugadores = snap.get("players") or []
    dead = [p for p in jugadores if p.get("team") != snap["me_team"] and p.get("dead")]
    aliados = [p for p in jugadores if p.get("team") == snap["me_team"] and p.get("dead")]
    primero = min((p.get("respawn") or 0 for p in dead), default=0)   # la ventana dura hasta que revive el PRIMERO, no el último
    if len(dead) < 2 or len(dead) - len(aliados) < 2 or primero < 12:
        return ""
    jg = " (entre ellos su jungla)" if any(p.get("pos") == "JUNGLE" for p in dead) else ""
    return f"{len(dead)} rivales muertos{jg}, el primero revive en {int(primero)} s: ventana para presionar torre u objetivo."


def recall_note(snap, affordable, warn=120, margin=45):
    """Volver a base antes del objetivo: si un objetivo sale en entre `margin` y `warn` segundos y ya te llega el oro de tu siguiente compra (`affordable`), sugiere
    comprar antes. Sin el dato del oro o sin objetivo cerca, ''. Es una sugerencia: no sabe el estado de la oleada."""
    if not affordable or not snap or snap.get("mode") != "CLASSIC":
        return ""
    t = snap.get("t", 0)
    for key, _ in objective_due(snap, warn):
        left = key[1] - t
        if left >= margin:
            name = {"baron": "El Barón", "drake": "El dragón", "grubs": "Las larvas", "herald": "El Heraldo"}[key[0]]
            return f"{name} sale en {after(left)} y ya te llega para tu siguiente compra: si vuelves a base ahora, llegas con ella."
    return ""


def sin_repetir(recall, timers):
    """Los temporizadores sin la frase del objetivo del que ya habla el consejo de volver a base (si no, el mismo Heraldo salía dos veces seguidas)."""
    if not recall or not timers:
        return timers
    nombre = recall.split(" sale en ")[0]   # «El Heraldo», «El dragón», «El Barón», «Las larvas»
    frases = re.split(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚ])", timers)
    return " ".join(f for f in frases if not f.startswith(nombre)) or None


def lane_rival(snap):
    """El campeón rival que ocupa tu misma línea según la partida en vivo, o 0 si no se sabe sin adivinar."""
    players = (snap or {}).get("players") or []
    me = next((p for p in players if p.get("me")), None)
    if not me or not me.get("pos"):
        return 0
    found = [p["cid"] for p in players if p["team"] != me["team"] and p.get("pos") == me["pos"] and p.get("cid")]
    return found[0] if len(found) == 1 else 0


def duel_line(yo, rival, name=""):
    """Una frase con cómo vas frente a tu rival directo: nivel, objetos y marcador. Solo opina de los objetos si la diferencia es clara
    (15 % o más y al menos 500 de oro): con menos, es ruido."""
    suyos = money(rival["value"]) if rival["value"] else "sin ver"
    txt = (f"Tu rival directo{', ' + name if name else ''}: nivel {rival['level']} (tú {yo['level']}) · objetos {suyos} "
           f"(tú {money(yo['value'])}) · {rival['k']}/{rival['d']}/{rival['a']}.")
    note = duel_note(yo, rival)
    return f"{txt} {note}" if note else txt


SPIKES = (6, 11, 16)   # los niveles en los que se sube la definitiva


def level_note(yo, rival, minutes, role):
    """El momento de fuerza de la definitiva frente a tu rival de línea: si él ya la tiene (nivel 6, 11 o 16) y tú no, que no te adelantes; si la tienes tú y él no, que es
    tu momento. Solo en línea y hasta el minuto 25 (después lo decide la partida entera). '' si no toca."""
    if role in ("SUPPORT", "UTILITY", "JUNGLE") or not yo or not rival or minutes >= 25:
        return ""
    a, b = yo.get("level") or 0, rival.get("level") or 0
    for sp in sorted(SPIKES, reverse=True):
        if b >= sp > a:
            if sp == SPIKES[0]:
                return f"Tu rival ya tiene la definitiva (nivel {sp}) y tú no: no te adelantes hasta tenerla."
            return f"Tu rival ya sube la definitiva (nivel {sp}) y tú aún no: no te adelantes hasta subirla."
        if a >= sp > b:
            if sp == SPIKES[0]:
                return f"Tienes la definitiva (nivel {sp}) y tu rival no: es tu momento para presionar."
            return f"Subes la definitiva (nivel {sp}) y tu rival aún no: es tu momento para presionar."
    return ""


def cs_goal_note(yo, rival, minutes, role):
    """Aviso del objetivo de línea («llega al minuto 10 a menos de 10 súbditos de tu rival») mientras aún se puede arreglar: entre el minuto 4,5 y el 10,
    con 12 súbditos o más de desventaja. Solo en las líneas y la jungla; de apoyo no se farmea. '' si no toca."""
    if role not in ("TOP", "MIDDLE", "BOTTOM", "JUNGLE") or not yo or not rival or not (4.5 <= minutes < 10.2):
        return ""
    gap = (rival.get("cs") or 0) - (yo.get("cs") or 0)
    if role == "JUNGLE":   # un campamento más o menos es normal tras una invasión o una emboscada: solo avisa una diferencia grande
        if gap < 20:
            return ""
        return f"Vas {gap} de farmeo por detrás del jungla rival: limpia tus campamentos antes de forzar más jugadas."
    if gap < 12:
        return ""
    if minutes >= 8:   # a estas alturas recortar todo hasta el minuto 10 es casi imposible: lo útil es no perder más oleadas
        return f"Vas {gap} súbditos por detrás de tu rival: no pierdas más oleadas y recorta lo que puedas antes del minuto 10."
    return f"Vas {gap} súbditos por detrás de tu rival: tu objetivo es llegar al minuto 10 a menos de 10."


def vision_note(yo, minutes, role):
    """Un recordatorio si tu visión por minuto (la puntuación de visión de la API en vivo) va muy baja: de apoyo, por debajo de 0,8; en el resto de líneas,
    por debajo de 0,3 (0,6 en la jungla, que se mueve más por el mapa). Entre el minuto 8 y el 30; antes no hay muestra y después ya da igual. '' si no toca o no hay dato."""
    if not yo or yo.get("ward") is None or not (8 <= minutes < 30):
        return ""
    vpm = yo["ward"] / minutes
    limit = 0.8 if role in ("SUPPORT", "UTILITY") else 0.6 if role == "JUNGLE" else 0.3
    if vpm >= limit:
        return ""
    return f"Visión baja ({vpm:.1f} por minuto): coloca un centinela donde vayas a pelear o a por un objetivo.".replace(".", ",", 1)


def duel_note(yo, rival):
    """Quién va claramente por delante en objetos frente a tu rival directo, o "" si no se sabe o la diferencia es ruido."""
    if not rival["value"]:
        return ""
    dif = rival["value"] - yo["value"]
    if abs(dif) >= 800 and abs(dif) >= 0.15 * max(1, yo["value"], rival["value"]):   # con menos, es quién compró el último componente
        return "Tu rival va por delante en objetos." if dif > 0 else "Tú vas por delante en objetos."
    return ""


def duel_note_good(note):
    """¿Es buena noticia la frase de `duel_note`? Sí cuando empieza por «Tú vas…» (el color salía siempre rojo: se miraba un «Vas» que ya no existía)."""
    return (note or "").startswith("Tú ")


def damage_split(m, minimum=2500):
    """(% físico, % mágico) del daño de un equipo según sus objetos (`itemization`), o None con tan poco oro que no significa nada."""
    attack = m["ad"] + m["ap"]
    if attack < minimum:
        return None
    ad = round(100 * m["ad"] / attack)
    return ad, 100 - ad
