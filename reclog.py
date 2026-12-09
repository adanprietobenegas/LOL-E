"""Registro local de tus elecciones frente a lo que recomendó LOL-E, y si acertó.

Al bloquear campeón en la Grieta se apunta qué había en lo más alto de las recomendaciones (campeón y puntos), qué elegiste y en qué puesto estaba. Al
terminar la partida, el resultado se toma del historial. Con el tiempo responde a una pregunta que ningún dato externo puede responder: ¿te va mejor cuando
sigues la recomendación? Todo queda en tu ordenador (`rec_log.json`), sin nombres ni cuentas, y no se envía a ningún sitio.
"""
import os
import threading
import time

import safeio

_LOCK = threading.Lock()   # el bucle de selección escribe y la ventana del historial resuelve: no se pisan
MAX = 400                 # entradas que se guardan (las más recientes)
MIN_RESUELTAS = 10        # con menos partidas con resultado no se saca ninguna conclusión
VENTANA_ANTES = 5 * 60 * 1000       # la partida puede figurar creada unos minutos antes de que quedara registrada la elección
VENTANA_DESPUES = 45 * 60 * 1000    # y como mucho unos 45 minutos después (la partida empieza al terminar la selección)


def path(cache):
    return os.path.join(cache, "rec_log.json")


def load2(cache):
    """(registro, estado de la lectura): con «unreadable» (antivirus o OneDrive lo bloquean un instante) NO se debe guardar encima."""
    d, st = safeio.read(path(cache), [], kind=list)
    return (d if isinstance(d, list) else []), st


def load(cache):
    return load2(cache)[0]


def entry(r, now_ms):
    """La entrada de una selección con campeón bloqueado, o None si no procede (otro modo, sin línea, sin recomendaciones)."""
    if not r or (r.get("mode") or {}).get("kind") != "sr" or not r.get("mine_locked") or not r.get("mine") or not r.get("role"):
        return None
    cands = [c for c in r.get("cands") or [] if not c.get("off_role")]
    if not cands:
        return None
    cid = r["mine"]
    rank = next((i + 1 for i, c in enumerate(cands) if c["cid"] == cid), None)
    mine = next((c for c in r.get("cands") or [] if c["cid"] == cid), None)
    return {"t": now_ms, "q": (r.get("mode") or {}).get("id") or 0, "role": r["role"], "cid": cid,
            "top": [[c["cid"], round(float(c["score"]), 2)] for c in cands[:5]], "rank": rank, "n": len(cands),
            "topparts": {str(c["cid"]): {k: round(float(v), 2) for k, v in (c.get("parts") or {}).items()} for c in cands[:5]},   # el desglose de las cinco primeras: para calibrar hace falta saber qué otras opciones había
            "parts": {k: round(float(v), 2) for k, v in (mine or {}).get("parts", {}).items()} if mine else {}}


def add(cache, r, now_ms=None):
    """Apunta la selección. Una misma elección repetida en pocos minutos (el cliente refresca) no se duplica."""
    now_ms = now_ms or int(time.time() * 1000)
    e = entry(r, now_ms)
    if e is None:
        return False
    with _LOCK:
        return _add(cache, e, now_ms)


def _add(cache, e, now_ms):
    data, st = load2(cache)
    if st == "unreadable":
        return False   # no se pisa el registro con una sola entrada porque ahora no se pudiera leer
    if data and data[-1].get("cid") == e["cid"] and now_ms - data[-1].get("t", 0) < 10 * 60 * 1000 and "w" not in data[-1]:
        data[-1] = {**data[-1], **{k: e[k] for k in ("top", "rank", "n", "parts", "topparts")}}   # la última, con lo más reciente que se vio
    else:
        data.append(e)
    safeio.write(path(cache), data[-MAX:])
    return True


def resolve_and_save(cache, games):
    """Carga el registro, rellena los resultados que ya estén en el historial, lo guarda si cambió algo y lo devuelve."""
    with _LOCK:
        data, st = load2(cache)
        if st == "unreadable":
            return data
        if data and resolve(data, games):
            safeio.write(path(cache), data)
        return data


def resolve(data, games):
    """Rellena `w` (victoria) en las entradas cuya partida ya está en el historial. Devuelve cuántas se resolvieron nuevas."""
    n = 0
    usadas = {e.get("gid") for e in data if e.get("gid")}
    for e in data:
        if "w" in e:
            continue
        cand = [g for g in games if g.get("c") == e["cid"] and g.get("id") not in usadas and not g.get("rm")
                and e["t"] - VENTANA_ANTES <= (g.get("t") or 0) <= e["t"] + VENTANA_DESPUES]
        if cand:
            g = min(cand, key=lambda g: g["t"])
            e["w"], e["gid"] = bool(g.get("w")), g.get("id")
            usadas.add(g.get("id"))
            n += 1
    return n


def groups(data):
    """{grupo: (partidas, victorias)} con las elecciones ya resueltas: «primera» (seguiste la 1.ª), «top3» (2.ª o 3.ª) y «otra» (fuera del top 3 o sin puesto)."""
    out = {"primera": [0, 0], "top3": [0, 0], "otra": [0, 0]}
    for e in data:
        if "w" not in e:
            continue
        k = "primera" if e.get("rank") == 1 else "top3" if e.get("rank") in (2, 3) else "otra"
        out[k][0] += 1
        out[k][1] += 1 if e["w"] else 0
    return {k: tuple(v) for k, v in out.items()}


def pct(g, w):
    return round(100 * w / g) if g else 0


def sentence(data):
    """Una frase sobre si seguir la recomendación te sale mejor. None si aún no hay muestra o no se puede afirmar nada con honestidad."""
    gr = groups(data)
    total = sum(g for g, _w in gr.values())
    if total < MIN_RESUELTAS:
        return None
    seguidas = (gr["primera"][0] + gr["top3"][0], gr["primera"][1] + gr["top3"][1])
    otras = gr["otra"]
    if seguidas[0] < 4 or otras[0] < 4:
        return f"Recomendaciones de LOL-E: {total} selecciones con resultado; en {seguidas[0]} elegiste una de las tres primeras ({pct(*seguidas)} % de victorias)."
    a, b = pct(*seguidas), pct(*otras)
    base = f"Cuando eliges una de las tres primeras recomendaciones ganas el {a} % ({seguidas[1]} de {seguidas[0]}); con otras, el {b} % ({otras[1]} de {otras[0]})."
    if abs(a - b) < 10:
        return base + " Por ahora no se nota diferencia."
    return base + (" Seguirlas te sale mejor." if a > b else " Tus propias elecciones te salen mejor: LOL-E aún no te conoce del todo.")
