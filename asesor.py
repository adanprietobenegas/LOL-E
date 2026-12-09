"""El asesor: puntúa y ordena campeones, sugiere bans y rivales probables, y arma la recomendación de la selección a partir de lo que dice el cliente y de tus datos. Sin Tk ni red (solo cálculo). El estado del meta (`META`, `TRENDS`) vive aquí y lo rellena `lol_advisor.start_meta`."""
import math, os, re, time
import nucleo
import meta as metamod
import modos
import params
import synergy
import trends


SR_QUEUES = modos.SR_QUEUES  # partidas de Grieta (para winrate y matchups)


ROLE_TAGS = {  # plan B si no hay datos de posicion
    "TOP": {"Fighter": 1.0, "Tank": 0.8},
    "JUNGLE": {"Fighter": 0.7, "Assassin": 0.8, "Tank": 0.7},
    "MIDDLE": {"Mage": 1.0, "Assassin": 0.9},
    "BOTTOM": {"Marksman": 1.0},
    "SUPPORT": {"Support": 1.0, "Tank": 0.3, "Mage": 0.3},
}


def norm_role(r):
    r = (r or "").upper()
    return "SUPPORT" if r == "UTILITY" else r


QUEUE_GROUPS = modos.QUEUE_GROUPS


MODE_ORDER = [g for g, _ in QUEUE_GROUPS] + ["Otros"]


def queue_group(q):
    return next((n for n, qs in QUEUE_GROUPS if q in qs), "Otros")


# ---------- Motor de puntuacion ----------
def _attr(c, key, default=2):
    """Atributo de Meraki (daño, control…) de un campeón; `default` si falta o viene nulo (campeones nuevos)."""
    v = (c.get("attr") or {}).get(key)
    return default if v is None else v


def lean(c):
    """+1 = dano fisico, -1 = dano magico."""
    d = c.get("dmg")
    if d == "PHYSICAL_DAMAGE": return 1.0
    if d == "MAGIC_DAMAGE": return -1.0
    if d == "MIXED_DAMAGE": return 0.0
    a, m = c["info"]["attack"], c["info"]["magic"]
    return (a - m) / max(a + m, 1)


def lane_share(cid, role):
    """Parte de las partidas de un campeón que se juegan en esa línea según el meta (0 si no hay datos)."""
    try:
        return metamod.lane_shares(META["data"], cid).get(role, 0.0)
    except Exception:
        return 0.0


RIVAL_SHARE, RIVAL_OTHERS = 0.6, 0.2   # probado con 70 partidas propias: 47 aciertos, 3 fallos y 20 sin opinar


def likely_opponent(enemies, role):
    """El rival que con casi seguridad ocupa tu línea cuando el cliente no da posiciones: juega ahí al menos el 60 % de sus partidas y ningún otro
    pasa del 20 %. 0 si no está claro (no se adivina entre dos)."""
    rows = sorted(((lane_share(e, role), e) for e in enemies if e), reverse=True)
    if rows and rows[0][0] >= RIVAL_SHARE and (len(rows) == 1 or rows[1][0] <= RIVAL_OTHERS):
        return rows[0][1]
    return 0


def role_fit(c, role, cid=None, conf=None):
    if not role:
        return 0.5
    if c.get("pos") and role in c["pos"]:
        return 1.0
    sh = lane_share(cid, role) if cid else 0.0
    if conf is not None and sh * 100 >= getp(conf, "lane_share_min"):
        return 0.6 + min(0.35, sh)  # línea alternativa pero jugada de verdad: casi tan buena como la habitual
    if c.get("pos"):
        return 0.1
    return max((ROLE_TAGS.get(role, {}).get(t, 0) for t in c["tags"]), default=0)


def getp(conf, key):
    """Valor de un umbral: el que hayas fijado o el de por defecto (ver params.py)."""
    return (conf.get("params") or {}).get(key, params.DEFAULT_PARAMS[key])


META_K = 350   # «partidas virtuales» del meta para campeones muy jugados (más de 20.000 partidas: ≈ 400). Calibrado el 05/12/2026 con la propia tabla de Lolalytics


def meta_k(n):
    """Partidas «virtuales» según la muestra: cuanto menos jugado, más dispersión real entre campeones y menos hay que contraer (≈100/150/340/400)."""
    return 120 if n < 1000 else 150 if n < 5000 else 340 if n < 20000 else 400


def meta_adjust(wr, n):
    """Tasa de victorias del meta ya contraída hacia lo esperable para esa muestra. Los campeones poco jugados rinden de media por debajo de 50 % (se juegan
    poco porque van peor): el centro baja hasta 44 con muy pocas partidas, en vez de ser siempre 50. (La tabla medida bajaba más, hasta 36; se usa la mitad
    porque es de un solo parche y rango.)"""
    if not n:
        return wr
    mu = max(44.0, 50.0 - 4.0 * max(0.0, 4.0 - math.log10(n)))
    return mu + (wr - mu) * n / (n + meta_k(n))


def player_mean(P):
    """Hacia dónde se acercan tus campeones con pocas partidas: la mitad del camino entre 50 % y tu media de victorias (suavizada y entre 0,42 y 0,58). Quien
    gana más de la mitad ve que sus campeones nuevos no parten de cero, pero sin darles tu media entera (los tuyos de siempre ya la suben)."""
    got = P.get("_mu")
    if got is None:
        g = w = 0
        for cid in set(P["stats"]) | set(P["season"]):
            cg, cw = max(P["stats"].get(cid, [0, 0]), P["season"].get(cid, [0, 0]))
            g, w = g + cg, w + cw
        got = P["_mu"] = 0.5 + 0.5 * (min(0.58, max(0.42, (w + 10) / (g + 20))) - 0.5)
    return got


ESTILO_STEP = 1.35   # cuánto cambia el peso por cada punto del control «Estilo de recomendación» (±2 puntos: de 0,55 a 1,82 veces)


def eff_weights(conf):
    """Los pesos con el control «Estilo de recomendación» aplicado: hacia «lo tuyo» (+) suben tu maestría y tus victorias y baja el meta del parche; hacia el meta (−),
    al revés. Con 0 son exactamente los del preajuste. El resto de pesos (rol, equipo, rival, sinergia) no cambia."""
    w = dict(conf["weights"])
    e = max(-2.0, min(2.0, float(getp(conf, "estilo") or 0)))
    if e:
        f = ESTILO_STEP ** e
        w["mastery"] = w.get("mastery", 0) * f
        w["winrate"] = w.get("winrate", 0) * f
        w["meta"] = w.get("meta", 0) / f
    return w


def familiarity(P, cid, mmax):
    """De 0 a 1: cuánto conoces un campeón. Lo máximo de tus partidas (8 o más = todo) y de tu maestría respecto a tu campeón más jugado (raíz, como en la puntuación)."""
    g = max(P["stats"].get(cid, [0, 0])[0], P["season"].get(cid, [0, 0])[0])
    return max(min(1.0, g / 8), min(1.0, (P["mastery"].get(cid, 0) / max(mmax, 1)) ** 0.5))


def pocos_datos(allies, enemies, champs):
    """De 0 a 1: cuánto FALTA por saber de la partida. Con la selección vacía (primer pick) es 1; con seis campeones ya elegidos entre los dos equipos, 0.
    Sin datos de equipo ni de rival, lo único fiable es lo tuyo (maestría, victorias) y lo que va bien en el meta: se les da más peso y a lo demás, menos."""
    n = sum(1 for x in list(allies) + list(enemies) if x in champs)
    return 1.0 - min(1.0, n / 6)


def bonus_scale(fam):
    """Lo que no depende de ti (meta, composición del equipo, flexibilidad) pesa entero con un campeón que dominas y 0,4 con uno que no has tocado:
    una recomendación «para ti» no debe salir solo de lo que le falta al equipo o de lo que va bien en el meta."""
    return 0.4 + 0.6 * fam


def fuentes_de_dano(ids, champs):
    """(físico, mágico): cuántas «fuentes» de cada tipo tiene un equipo. Un aliado de mucho daño y de un solo tipo cuenta casi 1; uno de poco daño, menos;
    uno mixto, algo de cada."""
    ad = ap = 0.0
    for a in ids:
        d, l = _attr(champs[a], "damage") / 3, lean(champs[a])
        if l > 0.2:
            ad += d * l
        elif l < -0.2:
            ap += d * -l
        else:
            ad += 0.4 * d
            ap += 0.4 * d
    return ad, ap


HUECO = 0.6   # por debajo de esto un tipo de daño «no tiene fuente»: ni un mago de poco daño llega


def hueco_de_dano(ids, champs):
    """('mag' | 'fis' | '', fuerza de 0 a 1): el tipo de daño que le falta a un equipo. Solo con 3 o más aliados elegidos, con al menos dos fuentes del otro
    tipo y ninguna del que falta; con UNA fuente de ese tipo ya no hay hueco (decisión del 09/12/2026: antes se empujaba a magos aun con uno en el equipo)."""
    if len(ids) < 3:
        return "", 0.0
    ad, ap = fuentes_de_dano(ids, champs)
    fuerza = min(1.0, (len(ids) - 2) / 2)
    if ap < HUECO <= 1.5 <= ad:
        return "mag", (1 - ap / HUECO) * fuerza
    if ad < HUECO <= 1.5 <= ap:
        return "fis", (1 - ad / HUECO) * fuerza
    return "", 0.0


def score(cid, champs, role, allies, enemies, lane_opp, pend, P, conf, mmax):
    """Puntos de un campeón y su desglose: {factor: puntos}. Todo sale de conf['weights'] y conf['params']."""
    w, c, why = eff_weights(conf), champs[cid], []
    prior = getp(conf, "winrate_prior")
    parts = {}
    m = P["mastery"].get(cid, 0)
    pd = pocos_datos(allies, enemies, champs)   # 1 = primer pick, 0 = ya se sabe casi todo
    parts["mastery"] = w["mastery"] * (1 + 0.3 * pd) * min(m / max(mmax, 1), 1.0) ** 0.5   # raíz: con un main de 1,5 M, uno de 100 k vale 0,26 y no 0,07
    if m:
        why.append(f"maestría {m // 1000}k")
    # primero tu historial en este rol; si no hay, lo que tenga mas muestra entre el historial local y la temporada
    tg, tw = max(P["stats"].get(cid, [0, 0]), P["season"].get(cid, [0, 0]))   # todas las líneas: lo que tenga más muestra entre lo local y la temporada
    rg, rw_ = P["rstats"].get((cid, role), (0, 0))
    mu = player_mean(P)   # hacia dónde se suaviza (ver player_mean); la puntuación sigue midiéndose contra 50 %
    if rg:   # tu historial EN ESTE ROL, suavizado hacia lo que sabemos del campeón en general (1 de 1 en este rol no anula 150 partidas al 57 %)
        og, ow = max(0, tg - rg), max(0, tw - rw_)   # el resto de líneas (sin contar dos veces las partidas de este rol)
        base = (ow + prior * mu) / (og + prior) if og + prior else mu
        g, wins = rg, rw_
        rate = (wins + prior * base) / (g + prior) if g + prior else mu
    else:
        g, wins = tg, tw
        rate = (wins + prior * mu) / (g + prior) if g + prior else mu
    parts["winrate"] = w["winrate"] * (rate - 0.5) * 2 if g + prior else 0.0
    if g:
        why.append(f"{wins}/{g} victorias")
    fit = role_fit(c, role, cid, conf)
    if P["rstats"].get((cid, role), [0, 0])[0] >= getp(conf, "off_role_games") and fit < 0.5:   # partidas EN ESTE ROL (no las de otra línea)
        fit = 0.5  # lo has jugado bastante, asumimos que sabes usarlo
    parts["role"] = w["role"] * fit
    if role and fit < 0.5:
        why.append("fuera de tu rol")
    ids = [a for a in allies if a in champs]
    tanks = sum(1 for a in ids if "Tank" in champs[a]["tags"])
    comp = 0.0
    if tanks == 0 and "Tank" in c["tags"] and len(ids) >= 2:   # crece con los aliados ya elegidos (2: poco; 4: todo), sin el escalón de antes en 3
        comp += 0.45 * min(1.0, (len(ids) - 1) / 3)   # 0,6 antes: un equipo sin tanque es corriente y no siempre falla; empuja menos, igual que el hueco de daño
        if len(ids) >= 3:
            why.append("te falta un tanque")
    # daño: solo cuenta si al equipo le falta UNA fuente entera de un tipo (nadie hace daño mágico, o nadie físico). Con una sola fuente ya basta:
    # el resto se arregla con objetos (una Cuchilla negra, unas botas), así que un equipo con un mago y tres de físico NO necesita otro mago.
    hole, hs = hueco_de_dano(ids, champs)
    if hole:
        dmg_c = _attr(c, "damage") / 3   # un campeón de poco daño no arregla el hueco
        side = lean(c)
        if abs(side) > 0.2:
            if (hole == "mag") == (side < 0):
                comp += 0.5 * hs * max(dmg_c, 0.34)
                if hs >= 0.4:
                    why.append("cubre la falta de daño mágico" if hole == "mag" else "cubre la falta de daño físico")
            else:
                comp -= 0.3 * hs
    ctrl = [_attr(champs[a], "control") for a in ids]
    if ctrl and sum(ctrl) / len(ctrl) < 1.5 and _attr(c, "control", 0) >= 3:
        comp += 0.5; why.append("aporta control")
    fam = familiarity(P, cid, mmax)
    k = bonus_scale(fam)
    parts["comp"] = w["comp"] * (1 - 0.3 * pd) * (comp * k if comp > 0 else comp * (1 - 0.5 * fam))   # lo que sumas por la composición, según lo familiar; lo que restas, menos si lo dominas
    jugadas = sum(1 for r in ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT") if P["rstats"].get((cid, r), (0, 0))[0] > 0)
    if pend >= 2 and len(c.get("pos", [])) >= 2 and jugadas >= 2:  # quedan picks rivales: uno flexible no revela tu línea (solo si ya lo has jugado en más de una)
        parts["comp"] += w["comp"] * (1 - 0.3 * pd) * 0.3 * k; why.append("elección flexible")
    ebal = sum(lean(champs[e]) for e in enemies if e in champs)
    if ebal > 1.0 and c["info"]["defense"] >= 7:
        parts["comp"] += w["comp"] * (1 - 0.3 * pd) * 0.5 * k; why.append("resiste su daño físico")
    parts["counter"] = 0.0
    if lane_opp:  # tu historial contra el rival de tu linea
        mg, mw = P["matchups"].get((cid, lane_opp), [0, 0])
        if mg:
            kc = 8   # peso del campeón en general: una sola partida contra ese rival mueve poco (1/1 ≈ +0,3 en lugar de +1,0) y no cuenta dos veces lo que ya está en tus victorias
            parts["counter"] = w["counter"] * ((mw + kc * rate) / (mg + kc) - rate) * 2
            why.append(f"contra {champs[lane_opp]['name']}: {mw}/{mg}")
    return sum(parts.values()), why, parts


def ban_suggestions(champs, P, taken, n, conf=None, role=""):
    """Rivales de linea contra los que mas has perdido (umbrales en params.py). Con tu línea de ahora solo cuentan las partidas jugadas en ella
    (perder dos veces contra Darius en superior no dice nada de tu apoyo)."""
    mg, ml = (getp(conf, "ban_games"), getp(conf, "ban_loss") / 100) if conf else (2, 0.6)
    src = {o: v for (r_, o), v in (P.get("oppr") or {}).items() if r_ == role} if role and P.get("oppr") else P["opp"]
    cand = [(l, g, o) for o, (g, l) in src.items()
            if g >= mg and l / g >= ml and o in champs and o not in taken]
    cand.sort(reverse=True)
    return [(champs[o]["name"], g - l, g, o) for l, g, o in cand[:n]]


def ban_near(champs, P, taken, role="", n=8):
    """Cuando nadie llega al umbral de `ban_suggestions`: contra quién peor te va en tu línea (has perdido al menos la mitad), aunque sean pocas partidas.
    Mismo formato: (nombre, victorias, partidas, id)."""
    src = {o: v for (r_, o), v in (P.get("oppr") or {}).items() if r_ == role} if role and P.get("oppr") else P.get("opp") or {}
    cand = sorted(((l / g, l, g, o) for o, (g, l) in src.items() if g and l and l / g >= .5 and o in champs and o not in taken), reverse=True)
    return [(champs[o]["name"], g - l, g, o) for _r, l, g, o in cand[:n]]


META_THREAT_PR = 2.0   # % de uso mínimo en la línea para sugerirlo como amenaza (con menos, es una rareza con pocas partidas)


def meta_threats(champs, meta_data, role, taken, n=3):
    """Para quien aún no tiene partidas suficientes: lo que mejor está ganando en tu línea este parche (entre lo que se juega de verdad), sin lo ya
    elegido o baneado. [(nombre, % de victorias, id)]. Vacío si no hay datos de meta o de línea."""
    rows = ((meta_data or {}).get("lanes") or {}).get(metamod.LANES.get(role, ""), {})
    if not rows:
        return []
    cand = sorted(((v["wr"], cid) for cid, v in rows.items() if cid in champs and cid not in taken and (v.get("pr") or 0) >= META_THREAT_PR and v.get("wr", 0) > 50),
                  reverse=True)
    return [(champs[cid]["name"], wr, cid) for wr, cid in cand[:n]]


def my_turn(session):
    if (session.get("timer") or {}).get("phase") == "PLANNING":   # planificando el cliente ya marca acciones «en curso», pero aún no se banea ni se elige
        return None
    me = session["localPlayerCellId"]
    for group in session.get("actions", []):
        for a in group:
            if a.get("actorCellId") == me and a.get("isInProgress") and not a.get("completed"):
                return a.get("type")  # "ban" o "pick"
    return None


def situaciones(cands, allies, champs, n=3, enemies=()):
    """Cuándo encajaría OTRO campeón aparte del primero: lo que de verdad le falta al equipo. Solo si no hay NINGUNA fuente de un tipo de daño (o ningún tanque)
    con tres o más aliados elegidos; con una sola ya no sale nada. Son alternativas entre tus candidatos de la línea, ordenadas por tu afinidad."""
    ids = [a for a in allies if a in champs]
    pool = [c for c in cands if not c["off_role"] and c["cid"] in champs]
    out = []
    hole, hs = hueco_de_dano(ids, champs)
    if hole and hs >= 0.4:
        ok = (lambda c: lean(champs[c["cid"]]) < -0.2) if hole == "mag" else (lambda c: lean(champs[c["cid"]]) > 0.2)
        picks = [c["cid"] for c in pool if ok(c) and _attr(champs[c["cid"]], "damage") >= 2][:n]
        if picks:
            out.append({"clave": "dano_" + hole, "cids": picks,
                        "texto": "A tu equipo apenas le queda daño mágico (ninguno de los elegidos lo hace de verdad). Si quieres cubrirlo:" if hole == "mag"
                        else "A tu equipo apenas le queda daño físico (ninguno de los elegidos lo hace de verdad). Si quieres cubrirlo:"})
    if len(ids) >= 3 and not any("Tank" in champs[a]["tags"] for a in ids):
        picks = [c["cid"] for c in pool if "Tank" in champs[c["cid"]]["tags"]][:n]
        if picks:
            out.append({"clave": "tanque", "cids": picks, "texto": "Tu equipo no tiene ningún tanque. Si quieres hacer de frontal:"})
    en = [e for e in enemies if e in champs]
    if len(en) >= 3:   # los rivales no hacen un tipo de daño (ninguna fuente de verdad): toda la defensa de ese tipo que compres rinde frente a todo su daño
        ehole, ehs = hueco_de_dano(en, champs)
        if ehole and ehs >= 0.5:
            picks = [c["cid"] for c in pool if champs[c["cid"]]["info"]["defense"] >= 7][:n]
            if picks:
                que, defensa = ("mágico", "la armadura") if ehole == "mag" else ("físico", "la resistencia mágica")
                out.append({"clave": "rivales_fisicos" if ehole == "mag" else "rivales_magicos", "cids": picks,
                            "texto": f"Los rivales {'' if len(en) >= 5 else '(por ahora) '}casi no hacen daño {que}: {defensa} te da mucho más. Si quieres aprovecharlo:"})
    return out


def comp_stats(ids, champs, tips=False):
    ids = [i for i in ids if i in champs]
    if not ids:
        return None
    ad = sum(1 for i in ids if lean(champs[i]) > 0.2)
    ap = sum(1 for i in ids if lean(champs[i]) < -0.2)
    tip = ""
    if tips and ad >= 3 and ap == 0: tip = "Solo daño físico: compra armadura"
    elif tips and ap >= 3 and ad == 0: tip = "Solo daño mágico: compra resistencia mágica"
    return {"ad": ad, "ap": ap, "mix": len(ids) - ad - ap, "tanks": sum(1 for i in ids if "Tank" in champs[i]["tags"]),
            "cc": sum(_attr(champs[i], "control") for i in ids) / len(ids), "tip": tip}


def champ_record(P, cid, role):
    """[partidas, victorias] de un campeon: primero tu historial en este rol, si no, lo que tenga mas muestra."""
    return P["rstats"].get((cid, role)) or max(P["stats"].get(cid, [0, 0]), P["season"].get(cid, [0, 0]))


def build_tips(c, ens, als):
    """Consejos de construccion segun la composicion. Son orientativos: no sustituyen a la build del parche."""
    tips = []
    lean_ = lean(c)
    if lean_ > 0.2:
        tips.append(("Tu daño", "Es sobre todo físico: prioriza el daño de ataque y, si el rival lleva tanques, la penetración de armadura."))
    elif lean_ < -0.2:
        tips.append(("Tu daño", "Es sobre todo mágico: prioriza el poder de habilidad y la penetración mágica."))
    else:
        tips.append(("Tu daño", "Es mixto o depende de la construcción: elige según lo que más te funcione en la partida."))
    if ens:
        if ens["ad"] >= 3 and ens["ap"] <= 1:
            tips.append(("Defensa", "El rival hace mucho daño físico: añade armadura, empezando por las botas."))
        elif ens["ap"] >= 3 and ens["ad"] <= 1:
            tips.append(("Defensa", "El rival hace mucho daño mágico: añade resistencia mágica."))
        elif ens["ad"] + ens["ap"] >= 3:
            tips.append(("Defensa", "El rival tiene daño mixto: combina vida con una defensa equilibrada."))
        if ens["cc"] >= 2.3:
            tips.append(("Control", "Hay mucho control en el rival: valora la tenacidad o algo que te limpie los controles."))
        if ens["tanks"] >= 2:
            tips.append(("Tanques rivales", "Hay varios tanques: la penetración y el daño porcentual rinden más."))
    else:
        tips.append(("Rivales", "Cuando los rivales elijan, aquí verás consejos adaptados a su composición."))
    if als and als["tanks"] == 0 and "Tank" in c["tags"]:
        tips.append(("Tu equipo", "No tiene tanque: serás la primera línea, así que prioriza vida y resistencias."))
    return tips


TRENDS = {"data": None}  # picks en auge (parche anterior y Corea), en segundo plano


META = {"data": None, "error": ""}  # meta del parche, se rellena en segundo plano


def is_off_role(champs, cid, role, P, conf):
    """Fuera de rol: la línea no es de ese campeón y tú tampoco lo has jugado ahí las veces necesarias."""
    if not role:
        return False
    c = champs[cid]
    ok = (role in c["pos"]) if c.get("pos") else role_fit(c, role) >= 0.5
    ok = ok or lane_share(cid, role) * 100 >= getp(conf, "lane_share_min")  # se juega ahí de verdad, aunque no sea su línea habitual
    return (not ok) and P["rstats"].get((cid, role), [0, 0])[0] < getp(conf, "off_role_games")


def detect_mode(lcu):
    """Tipo de partida: la Grieta (con roles y bans), ARAM u otro modo (Arena, personalizadas...). Sin dato, se asume la Grieta."""
    qid, gm, custom = 0, "", False
    try:
        gf = lcu.get("/lol-gameflow/v1/session") or {}
        gd = gf.get("gameData") or {}
        q = gd.get("queue") or {}
        qid = q.get("id", 0) or 0
        gm = str(q.get("gameMode") or (gf.get("map") or {}).get("gameMode") or "").upper()
        custom = bool(gd.get("isCustomGame"))
    except Exception:
        nucleo.soft_fail("Detectar el modo de la partida")
    if custom:  # personalizadas: sin roles asignados; solo las de ARAM tienen banquillo
        return {"id": qid, "group": "Personalizada", "kind": "aram" if gm in ("ARAM", "KIWI") else "other"}
    if gm == "CHERRY":
        return {"id": qid, "group": "Arena", "kind": "other"}
    grp = queue_group(qid) if qid else ""
    return {"id": qid, "group": grp, "kind": "sr" if (not qid or qid in SR_QUEUES) else "aram" if (grp == "ARAM" or gm in ("ARAM", "KIWI")) else "other"}


ARENA_QUEUES = modos.ARENA_QUEUES


def sanitize_session(s):
    """Rellena lo que falte en la sesión del cliente (cada modo trae campos distintos) para que nada falle más adelante."""
    s = dict(s or {})

    def team(t):
        out = []
        for i, p in enumerate(t or []):
            if isinstance(p, dict):
                out.append({**p, "cellId": p.get("cellId", i), "championId": p.get("championId") or 0})
        return out
    s["myTeam"], s["theirTeam"] = team(s.get("myTeam")), team(s.get("theirTeam"))
    if s.get("queueId") in ARENA_QUEUES and len(s["myTeam"]) > 5 and isinstance(s.get("localPlayerCellId"), int):
        # Arena: el cliente mete a los 18 jugadores en «tu equipo» (equipos de 3). Tu grupo son las tres casillas que comparten `cellId // 3` con la tuya:
        # visto el 02/12 (cola 1740), solo las casillas 3, 4 y 5 tenían ya los hechizos de Arena asignados siendo yo la 3
        s["myTeam"] = [p for p in s["myTeam"] if p["cellId"] // 3 == s["localPlayerCellId"] // 3]
    b = s.get("bans") if isinstance(s.get("bans"), dict) else {}
    s["bans"] = {"myTeamBans": list(b.get("myTeamBans") or []), "theirTeamBans": list(b.get("theirTeamBans") or [])}
    t = s.get("timer") if isinstance(s.get("timer"), dict) else {}
    s["timer"] = {**t, "phase": t.get("phase") or "", "adjustedTimeLeftInPhase": t.get("adjustedTimeLeftInPhase") or 0,
                  "totalTimeInPhase": t.get("totalTimeInPhase") or 0}
    s["actions"] = [[a for a in g if isinstance(a, dict)] for g in (s.get("actions") or []) if isinstance(g, list)]
    # en varias colas (clasificatorias de 5, Clash) el cliente deja los bans en las acciones y no en "bans": se pasan a su sitio
    for grp in s["actions"]:
        for a in grp:
            cid = a.get("championId") or 0
            if a.get("type") == "ban" and a.get("completed") and cid > 0:
                lst = s["bans"]["myTeamBans" if a.get("isAllyAction") else "theirTeamBans"]
                if cid not in lst:
                    lst.append(cid)
    s["benchChampions"] = [b_ for b_ in (s.get("benchChampions") or []) if isinstance(b_, dict)]
    lp = s.get("localPlayerCellId")
    s["localPlayerCellId"] = lp if isinstance(lp, int) else -1
    return s


def my_champion(session):
    """(campeón, confirmado): el que has marcado o bloqueado. Su build se muestra aunque no esté entre las recomendaciones."""
    me_cell = session.get("localPlayerCellId")
    me = next((p for p in session.get("myTeam") or [] if p.get("cellId") == me_cell), {})
    cid = me.get("championId") or 0
    for grp in session.get("actions") or []:
        for a in grp or []:
            if a.get("type") == "pick" and a.get("actorCellId") == me_cell and a.get("championId"):
                if a.get("completed"):
                    return (cid or a["championId"]), True   # tras un intercambio manda championId
                return a["championId"], False
    return (cid, True) if cid else (me.get("championPickIntent") or 0, False)


def pick_state(session, p):
    """(campeón, confirmado) de un jugador de TU equipo. «Confirmado» = ya lo bloqueó; si solo lo tiene marcado (el cliente lo llama «intención»
    o es el campeón de una acción de elegir sin completar) devuelve el campeón con False. Sin acciones de elegir (ARAM, modos sin draft) lo que
    el cliente entrega como campeón cuenta como confirmado."""
    cell = p.get("cellId")
    cid = p.get("championId") or 0
    hover = p.get("championPickIntent") or 0
    acts = [a for g in session.get("actions") or [] for a in g if a.get("type") == "pick" and a.get("actorCellId") == cell]
    if acts:
        done = [a for a in acts if a.get("completed") and a.get("championId")]
        if done:
            return (cid or done[0]["championId"]), True   # tras un intercambio el cliente cambia championId, no la acción original
        marked = cid or hover or next((a.get("championId") for a in acts if a.get("championId")), 0) or 0
        return marked, False
    return (cid, True) if cid else (hover, False)


def _result(session, champs, P, conf, mode, role, allies, enemies, lane_opp, bans, taken, cands, ens, als):
    w = eff_weights(conf)   # con el estilo aplicado: la escala del porcentaje sigue a las puntuaciones
    top = [(c["score"], c["cid"], c["why"]) for c in cands if not c["off_role"]][: conf["top_n"]]
    md = META["data"] if (conf.get("meta_enabled", True) and mode["kind"] == "sr") else None
    ideas = ban_suggestions(champs, P, taken, conf["ban_n"], conf, role) if mode["kind"] == "sr" else []
    shown = set(taken) | {x[3] for x in ideas}
    spare = meta_threats(champs, md, role, shown, 12) if mode["kind"] == "sr" else []   # de sobra: la ventana quita lo que juega tu dúo y rellena
    threats = spare[: max(0, 3 - len(ideas))]
    near = ban_near(champs, P, shown, role) if mode["kind"] == "sr" else []
    me_cell = session["localPlayerCellId"]
    mine, locked = my_champion(session)
    return {"mine": mine, "mine_locked": locked, "role": role, "allies": allies, "enemies": enemies, "bans": bans, "cands": cands, "top": top, "mode": mode,
            "lane_opp": lane_opp, "ban_ideas": ideas, "meta_bans": threats, "meta_spare": spare, "ban_near": near,
            "meta_old": time.strftime("%d/%m", time.localtime(md["ts"])) if md and md.get("stale") and md.get("ts") else "",
            "turn": my_turn(session), "ally_stats": als, "enemy_stats": ens,   # ally_stats: sin ti, que es lo que mira la recomendación
            "team_stats": comp_stats(allies + ([mine] if mine and locked else []), champs),   # tu equipo entero, para las barras
            "pct_scale": 0.8 * (w["mastery"] + w["winrate"]) if mode["kind"] == "aram" else 0.6 * sum(w.values()),
            "enemy_cells": [{"cell": p["cellId"], "champ": p["championId"] or 0, "puuid": p.get("puuid", ""), "name": p.get("gameName", "")}
                            for p in session["theirTeam"]],
            "ally_cells": [{"cell": p["cellId"], "champ": pick_state(session, p)[0], "hover": not pick_state(session, p)[1] and bool(pick_state(session, p)[0]),
                            "role": norm_role(p.get("assignedPosition")), "puuid": p.get("puuid", "")}
                           for p in session["myTeam"] if p["cellId"] != me_cell],
            "meta_info": ({"patch": metamod.public_patch(md["patch"]), "current": metamod.public_patch(md.get("current", md["patch"])),
                           "stale": md.get("current", md["patch"]) != md["patch"], "tier": md["tier"], "tier_name": metamod.TIER_NAMES.get(md["tier"], md["tier"]),
                           "avg": md["avg"].get(metamod.LANES.get(role, ""), 50)} if md else None),
            "mates": {p.get("puuid"): P["mates"].get(p.get("puuid")) for p in session["myTeam"] if P["mates"].get(p.get("puuid"))},
            "party": [], "profile": P["profile"], "weights": dict(w),
            "rank": P["rank"], "record": P["record"], "form": P["form"], "games": P["games"]}


def advise_aram(session, champs, P, conf, mode):
    """ARAM: no hay roles ni bans. Se compara tu campeón con los del banquillo según tus resultados en ARAM."""
    me_cell = session["localPlayerCellId"]
    me = next((p for p in session["myTeam"] if p["cellId"] == me_cell), {})
    mine = me.get("championId") or me.get("championPickIntent", 0)
    bench = [b["championId"] for b in session.get("benchChampions", []) if b.get("championId")]
    allies = [c for c, ok in (pick_state(session, p) for p in session["myTeam"] if p["cellId"] != me_cell) if c and ok]   # solo los confirmados
    enemies = [p["championId"] for p in session["theirTeam"] if p["championId"]]
    ens, als = comp_stats(enemies, champs, True), comp_stats(allies, champs)
    w, prior = eff_weights(conf), getp(conf, "winrate_prior")
    mmax = max(P["mastery"].values(), default=1)
    cands = []
    for cid in dict.fromkeys(([mine] if mine else []) + bench):
        if cid not in champs:
            continue
        g, wins = P["aram"].get(cid, [0, 0])
        m = P["mastery"].get(cid, 0)
        mu = player_mean(P)
        parts = {"mastery": w["mastery"] * min(m / max(mmax, 1), 1.0) ** 0.5,   # raíz, como en la Grieta (antes lineal: 100 k frente a un main de 1,5 M valía 0,07 y no 0,26)
                 "winrate": w["winrate"] * ((wins + prior * mu) / (g + prior) - 0.5) * 2 if g + prior else 0.0}
        why = ([f"maestría {m // 1000}k"] if m else []) + ([f"{wins}/{g} victorias en ARAM"] if g else ["sin partidas tuyas en ARAM"])
        if cid == mine:
            why.insert(0, "tu campeón actual")
        cands.append({"cid": cid, "score": sum(parts.values()), "why": why, "off_role": False, "meta": None, "parts": parts,
                      "syn": {"score": 0.0, "items": [], "why": []}, "mastery": m, "games": g, "wins": wins,
                      "tags": champs[cid]["tags"], "lane": None, "vs": [], "build": build_tips(champs[cid], ens, als)})
    cands.sort(key=lambda c: -c["score"])
    return _result(session, champs, P, conf, mode, "", allies, enemies, 0, [], set(allies) | set(enemies), cands, ens, als)


def advise(session, champs, P, conf, mode=None):
    """Recomendaciones para la selección actual. Si algo falla en un modo raro, se devuelve un resultado sencillo en vez de fallar."""
    mode = mode or {"id": 0, "group": "", "kind": "sr"}
    session = sanitize_session(session)
    if session["localPlayerCellId"] < 0 and mode["kind"] != "other":   # espectador: no hay casilla propia, no se recomienda nada
        mode = {**mode, "kind": "other"}
    try:
        return _advise(session, champs, P, conf, mode)
    except Exception as e:
        try:
            nucleo.write_json(nucleo.ruta("error_advise.json"), {"error": f"{type(e).__name__}: {e}", "mode": mode})
        except Exception:
            pass
        if mode["kind"] == "other":
            raise
        mode = {**mode, "kind": "other"}
        return _advise(session, champs, P, conf, mode)


def _advise(session, champs, P, conf, mode):
    if mode["kind"] == "aram":
        return advise_aram(session, champs, P, conf, mode)
    me_cell = session["localPlayerCellId"]
    me = next((p for p in session["myTeam"] if p["cellId"] == me_cell), {})
    role = norm_role(me.get("assignedPosition"))
    states = [(p, *pick_state(session, p)) for p in session["myTeam"] if p["cellId"] != me_cell]
    allies = [c for _p, c, ok in states if c and ok]   # solo los ya bloqueados: uno que solo está marcado puede cambiar y no debe mover las recomendaciones
    ally_roles = {c: norm_role(p.get("assignedPosition")) for p, c, ok in states if c and ok and p.get("assignedPosition")}
    hovered = {c for _p, c, ok in states if c and not ok}   # no cuentan como elegidos, pero no se sugiere banearlos y se avisa si salen recomendados
    enemies = [p["championId"] for p in session["theirTeam"] if p["championId"]]
    lane_opp = next((p["championId"] for p in session["theirTeam"]
                     if p["championId"] and role and norm_role(p.get("assignedPosition")) == role), 0)
    guessed = 0
    if not lane_opp and role and mode["kind"] == "sr":   # en las colas normales el rival no trae posición: se propone el que casi seguro va a tu línea
        guessed = lane_opp = likely_opponent(enemies, role)
    auto_opp = lane_opp   # el que se deduce solo, por la posición asignada o por la línea en la que suele jugarse
    forced = conf.get("_opp") or 0   # rival elegido a mano en la ventana (clave con «_»: no se guarda en config.json)
    if forced and forced in enemies:
        lane_opp = forced   # las puntuaciones («contra tu rival», afinidad, orden) se calculan contra ese
    bans = [b for b in session["bans"]["myTeamBans"] + session["bans"]["theirTeamBans"] if b]
    taken = set(allies) | set(enemies) | set(bans)
    if mode["kind"] == "other":  # Arena, Swiftplay...: no tiene sentido recomendar nada
        return _result(session, champs, P, conf, mode, "", allies, enemies, 0, bans, taken, [],
                       comp_stats(enemies, champs, True), comp_stats(allies, champs))
    pool = [c for c in champs if c not in taken and (not P["owned"] or c in P["owned"])]
    mmax = max(P["mastery"].values(), default=1)
    enemy_cells = {p["cellId"] for p in session["theirTeam"]}
    pend = sum(1 for grp in session.get("actions", []) for a in grp
               if a.get("type") == "pick" and not a.get("completed") and a.get("actorCellId") in enemy_cells)
    w = eff_weights(conf)
    use_meta = conf.get("meta_enabled", True) and META["data"]
    strong, weak = getp(conf, "meta_strong"), getp(conf, "meta_weak")
    lane_key = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}.get(role)
    ens, als = comp_stats(enemies, champs, True), comp_stats(allies, champs)
    ranked = []
    for cid in pool:
        sc, why, parts = score(cid, champs, role, allies, enemies, lane_opp, pend, P, conf, mmax)
        off = is_off_role(champs, cid, role, P, conf)
        syn = synergy.synergy_for(champs, cid, allies, P["pairs"], lean, role, getp(conf, "pair_games"), ally_roles)
        m = metamod.get(META["data"], role, cid) if use_meta else None
        parts["meta"] = 0.0
        if m:
            n_m = m.get("games") or 0
            wr_adj = meta_adjust(m["wr"], n_m)   # con pocas partidas se acerca a lo esperable para esa muestra (ver meta_adjust)
            parts["meta"] = w.get("meta", 0) * (1 + 0.3 * pocos_datos(allies, enemies, champs)) * max(-1.0, min(1.0, (wr_adj - 50) / 4))
            if parts["meta"] > 0:
                parts["meta"] *= bonus_scale(familiarity(P, cid, mmax))   # el meta suma menos si no conoces el campeón (restar por débil no cambia)
            if wr_adj >= strong:
                why.append(f"meta fuerte ({m['wr']:.1f} %)".replace(".", ","))
            elif wr_adj <= weak:
                why.append("meta débil")
        if lane_key:
            fl = trends.short_flag(TRENDS["data"], lane_key, cid)
            if fl:
                why.append(fl)
        if cid in hovered:
            why.insert(0, "un aliado lo está marcando")
        parts["synergy"] = w.get("synergy", 0) * syn["score"]
        why = why + syn["why"]
        parts["off_role"] = -8.0 if off else 0.0
        if off and "fuera de tu rol" not in why:
            why.append("fuera de tu rol")
        ranked.append((sum(parts.values()), cid, why, off, m, syn, parts))
    ranked.sort(key=lambda x: -x[0])
    inrole = [x for x in ranked if not x[3]]  # los de tu rol (todos: los filtros de la pantalla trabajan sobre ellos y la pantalla recorta al final), y los mejores fuera de rol por si quitas ese filtro
    cands = []
    for sc, cid, why, off, m, syn, parts in sorted(inrole + [x for x in ranked if x[3]][:40], key=lambda x: -x[0]):
        g, wv = champ_record(P, cid, role)
        cands.append({"cid": cid, "score": sc, "why": why, "off_role": off, "meta": m, "syn": syn, "parts": parts,
                      "mastery": P["mastery"].get(cid, 0), "games": g, "wins": wv, "tags": champs[cid]["tags"],
                      "lane": (lane_opp, *P["matchups"].get((cid, lane_opp), [0, 0])) if lane_opp else None,
                      "vs": [(e, *P["matchups"][(cid, e)]) for e in enemies if (cid, e) in P["matchups"]],
                      "build": build_tips(champs[cid], ens, als)})
    res = _result(session, champs, P, conf, mode, role, allies, enemies, lane_opp, bans, taken | hovered | ({my_champion(session)[0]} - {0}), cands, ens, als)
    res["situaciones"] = situaciones(cands, allies, champs, enemies=enemies)   # alternativas según lo que le falta al equipo (vacío si no le falta nada)
    res["lane_opp_auto"] = auto_opp   # la ventana lo necesita para ofrecer «Auto» aunque estés viendo otro rival
    res["lane_opp_guess"] = bool(guessed)   # es una suposición: la pantalla lo dice
    return res


def timer_left(session, got_at):
    """Segundos que quedan en la fase, contados desde que recibimos el dato."""
    t = session.get("timer", {})
    left = t.get("adjustedTimeLeftInPhase", 0) / 1000 - (time.time() - got_at)
    return max(0, int(left)), bool(t.get("isInfinite"))


def why_kind(w):
    """Clasifica un motivo para colorearlo: good (verde), bad (rojo), info (azul)."""
    m = re.search(r"(\d+)/(\d+)", w)
    if m and ("victorias" in w or w.startswith("contra ")):
        return "good" if int(m.group(1)) * 2 >= int(m.group(2)) else "bad"
    if w in ("fuera de tu rol", "meta débil"):
        return "bad"
    return "info" if w.startswith("maestría") else "good"


def champ_vs(P):
    """Contra qué rivales has jugado cada campeón: {campeón: [(rival, partidas, victorias)]} (los más jugados primero)."""
    out = {}
    for (c, o), (g, w) in P["matchups"].items():
        out.setdefault(c, []).append((o, g, w))
    return {c: sorted(v, key=lambda x: -x[1])[:8] for c, v in out.items()}


def vs_enemy(P):
    """Con qué campeones tuyos has jugado contra cada rival: {rival: [(tu campeón, partidas, victorias)]}."""
    out = {}
    for (c, o), (g, w) in P["matchups"].items():
        out.setdefault(o, []).append((c, g, w))
    return {o: sorted(v, key=lambda x: -x[1])[:5] for o, v in out.items()}


def player_info(P):
    pool = sorted(((cid, g, w) for cid, (g, w) in P["season"].items() if g >= 5), key=lambda x: -x[1])[:6]
    modes = [{"name": n, "games": P["modes"][n][0], "wins": P["modes"][n][1], "last": P["modes"][n][2][-10:]}
             for n in MODE_ORDER if P["modes"].get(n)]
    return {"rank": P["rank"], "record": P["record"], "form": P["form"], "games": P["games"], "pool": pool,
            "profile": P["profile"], "modes": modes, "owned": sorted(P["owned"]), "ladder": P.get("ladder"), "region": "",
            "opp": {k: list(v) for k, v in P["opp"].items()}, "champ_vs": champ_vs(P), "vs_enemy": vs_enemy(P), "mastery_top": sorted(P["mastery"].items(), key=lambda x: -x[1])[:8], "mastery_all": dict(P["mastery"]), "season": {k: list(v) for k, v in P["season"].items()}, "stats": {k: list(v) for k, v in P["stats"].items()}}
