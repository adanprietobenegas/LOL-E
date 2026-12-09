"""«Dónde mueres»: tus muertes de la Grieta sobre el mapa, con las partidas que LOL-E ya analizó.

Solo son cuentas (se prueban sin ventana). Cada muerte trae su punto exacto cuando el análisis lo guardó (`x`, `y` en la lista `kills`; el cliente lo da en todas
las muertes); en los análisis antiguos se toma la posición del fotograma de minuto más cercano (error de hasta 30 s, unas 10 000 unidades si te mueves rápido), y se dice cuántas son exactas.
Para comparar partidas de los dos bandos todo se pasa a la vista del equipo azul: tu base abajo a la izquierda y la rival arriba a la derecha. Se refleja sobre
la diagonal del río (no se gira 180°), así cada línea se queda en su sitio: la superior del equipo rojo sigue siendo la superior.
Es orientativo: las zonas son geometría del mapa (`patrones.zone`), no los límites exactos del juego."""
from collections import Counter

import analysis
import patrones

MAP = patrones.MAP
MIN_DEATHS = 12          # con menos muertes localizadas no se dice nada de zonas
MIN_PHASE = 6            # y para hablar de una fase de la partida, al menos estas
MIN_GAMES = 4            # y repartidas en al menos estas partidas: con una sola, un mal día manda en todo
FEW = 20                 # con menos muertes que estas se dan cuentas («3 de 6») y no porcentajes
NO_WARN_ROLES = ("JUNGLE", "SUPPORT")   # el jungla muere en la jungla rival y el apoyo en el río poniendo visión: para ellos el aviso no vale
PHASES = (("temprana", "Antes del 15", 0, 15), ("media", "15 a 25", 15, 25), ("tardía", "Después del 25", 25, 999))
ZONE_ES = {"río": "el río", "línea": "las líneas", "base": "las bases", "jungla propia": "tu jungla", "jungla rival": "la jungla rival"}


def phase_of(t):
    """«temprana», «media» o «tardía» según el minuto de la muerte."""
    for key, _label, lo, hi in PHASES:
        if lo <= t < hi:
            return key
    return "tardía"


def spots(a):
    """Tus muertes en una partida: [{x, y, t, zone, phase, exact}] con (x, y) ya en la vista del equipo azul. Vacío si la partida no es de la Grieta."""
    out = []
    try:
        if a.get("queue") not in patrones.QUEUES or str(a.get("me")) not in a.get("players", {}):
            return out
        team = a.get("team")
        fallback = analysis.me(a).get("pos") or []
        mins = a.get("minutes") or []
        role = analysis.me(a).get("role", "")
        for k in a.get("kills") or []:
            if k.get("victim") != a["me"]:
                continue
            t = k.get("t", 0)
            if k.get("x") is not None and k.get("y") is not None:
                x, y, exact = k["x"], k["y"], True
            else:
                if not fallback or not mins:
                    continue
                i = min(range(len(mins)), key=lambda j: abs(mins[j] - t))
                if i >= len(fallback) or not fallback[i] or fallback[i][0] is None or abs(mins[i] - t) > 0.6:
                    continue
                x, y, exact = fallback[i][0], fallback[i][1], False
            zone = patrones.zone(x, y, team)
            if team == 200:   # el equipo rojo juega desde la esquina contraria: se refleja el mapa sobre la diagonal del río para verlo desde el lado azul sin cambiar de línea
                x, y = MAP - y, MAP - x
            out.append({"x": x, "y": y, "t": t, "zone": zone, "phase": phase_of(t), "exact": exact, "role": role})
    except Exception:
        return out
    return out


def collect(analyses):
    """Todas las muertes de esas partidas."""
    out = []
    for n, a in enumerate(analyses):
        for d in spots(a):
            d["game"] = n
            out.append(d)
    return out


def summary(deaths, phase=None):
    """{total, exact, zones: {zona: n}, phases: {fase: n}} de las muertes (de una fase si se pide), o None si hay menos de 12."""
    pool = [d for d in deaths if phase in (None, "todas") or d["phase"] == phase]
    if len(pool) < (MIN_DEATHS if phase in (None, "todas") else MIN_PHASE) or len({d.get("game") for d in pool}) < MIN_GAMES:
        return None
    return {"total": len(pool), "exact": sum(1 for d in pool if d["exact"]),
            "zones": dict(Counter(d["zone"] for d in pool)), "phases": dict(Counter(d["phase"] for d in deaths))}


def share(n, total):
    """«3 de 6» con pocas muertes y «50 %» con muchas: un porcentaje de 6 muertes parece más firme de lo que es."""
    return f"{n} de {total}" if total < FEW else f"{round(n / total * 100)} %"


def lines(deaths):
    """Las frases que se pueden decir con esta muestra: [(texto, tono)]. Vacío si no hay muestra; nunca inventa."""
    s = summary(deaths)
    if not s:
        return []
    total, zones, out = s["total"], s["zones"], []
    ranked = sorted(zones.items(), key=lambda kv: -kv[1])
    top, n = ranked[0]
    out.append((f"De tus {total} muertes localizadas, {share(n, total)} fueron en {ZONE_ES.get(top, top)}.", "dim"))
    lane = [d for d in deaths if d.get("role") not in NO_WARN_ROLES]
    if len(lane) >= MIN_DEATHS and len({d.get("game") for d in lane}) >= MIN_GAMES:
        rival = sum(1 for d in lane if d["zone"] in ("jungla rival", "río"))
        if rival / len(lane) >= 0.4:
            out.append((f"{round(rival / len(lane) * 100)} % de tus muertes fueron en el río o en la jungla rival. Si no ibas a por un objetivo, revisa si tenías visión o a tu equipo cerca (orientativo).", "warn"))
    early = summary(deaths, "temprana")
    if early:
        ez = max(early["zones"].items(), key=lambda kv: kv[1])
        if ez[1] / early["total"] >= 0.5:
            out.append((f"Antes del minuto 15, {share(ez[1], early['total'])} de tus muertes fueron en {ZONE_ES.get(ez[0], ez[0])}.", "dim"))
    if s["exact"] < total:
        out.append((f"{s['exact']} de {total} con el punto exacto; el resto, aproximado por el minuto.", "dim"))
    return out
