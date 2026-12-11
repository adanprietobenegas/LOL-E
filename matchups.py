"""Enfrentamientos globales: los mejores picks contra un campeón rival, sin tener en cuenta tu repertorio.

Fuente: la página pública de «counters» de Lolalytics. Una descarga por rival y línea (≈1,3 MB, 0,2 s), guardada un día.
Si la web cambia o falla, la pestaña lo dice y el resto de la aplicación sigue igual.
"""
import html as _html
import nucleo
import safeio
import json, os, re, time, urllib.error, urllib.request
import math

LANES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}
LANE_NAMES = {"top": "Superior", "jungle": "Jungla", "middle": "Central", "bottom": "Tirador", "support": "Apoyo"}
SLUG_FIX = {"monkeyking": "wukong"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; LOL-E)", "Accept-Language": "en"}
ROW = re.compile(r"\|([^|]{2,26})\|(\d{1,2}(?:\.\d+)?)%\|VS\|Δ\|1\| ?(-?\d+(?:\.\d+)?)\| • \|Δ\|2\| ?(-?\d+(?:\.\d+)?)\|"
                 r"(\d{1,2}(?:\.\d+)?)%\|VS\|([\d,]+) Games")
TTL = 24 * 3600
STALE_MAX = 14 * 24 * 3600   # lo guardado ya no se enseña como respaldo pasadas dos semanas


def norm(s):
    """Nombre comparable: sin entidades HTML («Cho&#39;Gath»), sin signos, y «&» como «y» («Nunu &amp; Willump» = «Nunu y Willump» de Data Dragon)."""
    return re.sub(r"[^a-z0-9]", "", _html.unescape(s).lower().replace("&", "y").replace(" and ", " y "))


def slug(champ):
    s = champ["icon"].lower()
    return SLUG_FIX.get(s, s)


MIN_REF = 500   # partidas sumadas de los enfrentamientos: con menos (parche recién salido) se mira el anterior


def url_for(champ, lane, tier=None, parche=""):
    return f"https://lolalytics.com/lol/{slug(champ)}/counters/?lane={lane}" + (f"&tier={tier}" if tier else "") + (f"&patch={parche}" if parche else "")


def vs_url(mine, enemy, lane, vslane=None):
    return f"https://lolalytics.com/lol/{slug(mine)}/vs/{slug(enemy)}/build/?lane={lane}&vslane={vslane or lane}"


def parse(html):
    """Filas (nombre, % de victorias del rival contra él, diferencia, partidas) a partir del HTML de la página."""
    i = html.index("WR vs")
    seg = re.sub(r"<img[^>]*>|<!--.*?-->", "", html[i:], flags=re.S)
    txt = re.sub(r"\|+", "|", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", seg)))
    rows, seen = [], set()
    for name, wr, d1, d2, avg, games in ROW.findall(txt):
        if name in seen:
            continue
        seen.add(name)
        rows.append({"name": _html.unescape(name), "wr": float(wr), "d1": float(d1), "d2": float(d2), "avg": float(avg), "games": int(games.replace(",", ""))})
    return rows


def plausible(rows):
    """¿Los valores tienen sentido? La media de victorias de los rivales (ponderada por partidas) ronda el 50 %: si se sale de 44-56 la web ha cambiado de columna o de escala y los contrapicks saldrían al revés sin avisar. Con pocas filas no se juzga."""
    if len(rows) < 10:
        return True
    games = sum(r["games"] for r in rows)
    return not games or 44 <= sum(r["wr"] * r["games"] for r in rows) / games <= 56


def load(cache_dir, champ, lane, force=False):
    """Filas de la página del rival `champ` en la línea `lane` (nombre de línea de Lolalytics)."""
    path = os.path.join(cache_dir, "matchups", f"{slug(champ)}_{lane}.json")
    try:
        saved = json.load(open(path, encoding="utf-8"))
        ttl = 3 * 3600 if saved.get("patch", nucleo.parche_juego()) != nucleo.parche_juego() else TTL   # cambió el parche: se vuelve a mirar antes
        if not force and time.time() - saved["ts"] < ttl:
            for r_ in saved["rows"]:   # las cachés viejas guardaron «Cho&#39;Gath»
                r_["name"] = _html.unescape(r_["name"])
            return saved["rows"]
    except Exception:
        pass
    rows = []
    failed = None
    changed = False
    actual = nucleo.parche_juego()
    parches = [nucleo.parche_pedido()] + ([nucleo.parche_anterior(actual)] if nucleo.parche_anterior(actual) else [])   # el tuyo y, de referencia, el anterior
    total = lambda rs: sum(x["games"] for x in rs)
    mejor, parche_de = [], ""
    for parche in parches:
        for tier in (None, "all"):  # primero el rango por defecto; si no hay datos, todos los rangos (campeones o líneas poco jugados)
            try:
                req = urllib.request.Request(url_for(champ, lane, tier, parche), headers=UA)
                with urllib.request.urlopen(req, timeout=30) as r:
                    html = r.read().decode("utf8", "replace")
                try:
                    got = parse(html)
                except ValueError:
                    got = []
                if got and not plausible(got):
                    got = []
                    changed = True
                if not got and len(html) > 5000:   # una página entera sin la tabla: lo más probable es que Lolalytics haya cambiado su formato, no que no haya datos
                    changed = True
            except ValueError:
                got = []
            except urllib.error.HTTPError as e:
                got = []
                if e.code != 404:   # 429 o 5xx: la fuente falla, no es «no hay datos»
                    failed = e
            except (urllib.error.URLError, OSError) as e:   # sin red
                got, failed = [], e
            if got:
                for r_ in got:
                    r_["tier"] = tier or "default"
                if total(got) > total(mejor):
                    mejor, parche_de = got, parche
                if total(got) >= MIN_REF:
                    break   # con pocas partidas en el rango por defecto (campeón raro en esa línea) se prueba también «todos los rangos» y se queda la que más tiene
        if total(mejor) >= MIN_REF or failed is not None:
            break
    rows = mejor
    if not rows and failed is not None:
        try:   # la fuente no responde: lo guardado, aunque haya caducado, vale más que nada (hasta dos semanas: más viejo ya es de otro parche)
            viejo = json.load(open(path, encoding="utf-8"))
            if time.time() - viejo["ts"] > STALE_MAX:
                raise ValueError("demasiado viejo")
            return [{**r_, "stale": True} for r_ in viejo["rows"]]
        except Exception:
            raise RuntimeError(f"Lolalytics no responde ahora ({type(failed).__name__}). Se reintenta solo.")
    if not rows and changed:
        raise RuntimeError("Lolalytics ha cambiado el formato de su página de cruces y LOL-E ya no sabe leerla. Envía el informe de diagnóstico (Ajustes) para que se arregle.")
    if not rows:  # un campeón nuevo puede tener pocos enfrentamientos con datos: con alguno basta
        raise RuntimeError("Lolalytics no tiene todavía enfrentamientos de este campeón en esa línea. Prueba otra línea.")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    safeio.write(path, {"ts": time.time(), "patch": parche_de or actual, "rows": rows})   # el parche de verdad de los datos: si son del anterior, se vuelve a mirar antes
    return rows


def extremes(champs, rows, n=5, min_games=100):
    """De la página de `champ` (filas de `load`): los n rivales contra los que peor le va (los que lo ganan) y los n contra los que mejor.
    Devuelve ([{cid, wr, games}] peores primero, [{cid, wr, games}] mejores primero); `wr` es la tasa de victorias de `champ` contra ese rival."""
    ids = {norm(c["name"]): cid for cid, c in champs.items()}
    out = [{"cid": ids[norm(r["name"])], "wr": r["wr"], "games": r["games"]} for r in rows
           if norm(r["name"]) in ids and r.get("games", 0) >= min_games]
    out.sort(key=lambda x: x["wr"])
    worst = [x for x in out if x["wr"] < 50][:n]
    best = [x for x in reversed(out) if x["wr"] > 50][:n]
    return worst, best


_PEOR = {}   # ruta -> (fecha del archivo, filas) para `peor_cruce`


def peor_cruce(champs, cid, role, cache_dir, min_games=500):
    """El rival contra el que peor le va a `cid` en esa línea según lo YA guardado ({cid, wr, games}), o None si no hay datos guardados. No pide nada a internet."""
    lane = LANES.get(role)
    if not lane or cid not in champs:
        return None
    try:
        ruta = os.path.join(cache_dir, "matchups", f"{slug(champs[cid])}_{lane}.json")
        mt = os.path.getmtime(ruta)
        hit = _PEOR.get(ruta)
        if hit and hit[0] == mt:   # el archivo no ha cambiado: sin volver a leerlo ni a recorrerlo (cada recálculo de la selección pedía hasta 15)
            rows = hit[1]
        else:
            with open(ruta, encoding="utf-8") as f:
                rows = json.load(f)["rows"]
            _PEOR[ruta] = (mt, rows)
        worst, _ = extremes(champs, rows, n=1, min_games=min_games)
    except Exception:
        return None
    return worst[0] if worst else None


PRIOR = 100   # partidas «imaginarias» al 50 % que se suman al ordenar: con 100 partidas un 57 % cuenta como 53,5 %; con 3.000, como 56,8 %


def prudente(wr, games):
    """Porcentaje de victorias acercado al 50 % según las partidas que lo respaldan: sirve solo para ORDENAR (un 70 % con 20 partidas no debe ganar a un 56 % con 3.000)."""
    return (wr * games + 50.0 * PRIOR) / (games + PRIOR) if games and games > 0 else 50.0


def _filas(champs, rows, min_games):
    """Filas de la página del rival X vistas desde cada campeón Y de la tabla. En la página, `wr` es lo que X gana contra Y (comprobado el 10/12/2026 contra la web: la
    fila de Ezreal en la de Caitlyn decía 51,19 % y la página directa daba a Caitlyn 51,76 %; la media de la fila, 52,03 %, es lo que gana de media quien se enfrenta a
    Ezreal, que tiene 47,97 %). Por eso Y gana `100 - wr`, `delta` (= −Δ1) es lo que Y rinde contra X por encima de su media, y `cruce` (= −Δ2) lo mismo sin la fuerza de X."""
    ids = {norm(c["name"]): cid for cid, c in champs.items()}
    out = []
    for r in rows:
        cid = ids.get(norm(r.get("name", "")))
        if cid and (r.get("games") or 0) >= min_games and "wr" in r and "d1" in r:
            out.append({"cid": cid, "wr": round(100 - r["wr"], 2), "delta": round(-r["d1"], 2), "cruce": round(-r.get("d2", r["d1"]), 2),
                        "games": r["games"], "tier": r.get("tier", "default")})
    return out


def best_against(champs, enemy_cid, lane, cache_dir, force=False, min_games=100):
    """Campeones ordenados por su tasa de victorias contra `enemy_cid`. Devuelve [{cid, wr, delta, games}]."""
    out = _filas(champs, load(cache_dir, champs[enemy_cid], lane, force), min_games)
    out.sort(key=lambda x: -prudente(x["wr"], x["games"]))   # se enseña el porcentaje medido, pero el orden no se deja llevar por una muestra pequeña
    return out


MAX_EDAD_CRUCES = 7 * 24 * 3600   # para puntuar vale lo guardado hasta una semana (aunque haya caducado para mostrarlo): es una orientación


def guardado(cache_dir, champ, lane):
    """Las filas ya descargadas de un rival en una línea, o None. Solo lee el disco (la puntuación no espera a la red)."""
    try:
        saved = json.load(open(os.path.join(cache_dir, "matchups", f"{slug(champ)}_{lane}.json"), encoding="utf-8"))
        if time.time() - saved["ts"] < MAX_EDAD_CRUCES and saved.get("rows"):
            return saved["rows"]
    except Exception:
        pass
    return None


def tabla_guardada(champs, enemy_cid, lane, cache_dir, min_games=100):
    """{campeón: {wr, delta, games}}: cómo le va a cada campeón contra `enemy_cid` en esa línea (Lolalytics, lo ya descargado), o None si aún no se ha bajado."""
    rows = guardado(cache_dir, champs[enemy_cid], lane) if enemy_cid in champs else None
    return {x["cid"]: x for x in _filas(champs, rows, min_games)} if rows else None


def margen(games):
    """Medio ancho (en puntos de porcentaje) del intervalo del 95 % de una victoria con `games` partidas: 1,96·√(0,25/partidas)·100.
    Con 100 partidas es ±9,8; con 400, ±4,9; con 1.000, ±3,1. Sin partidas no se sabe nada (100)."""
    return 196 * math.sqrt(0.25 / games) if games and games > 0 else 100.0


def veredicto(wr, games):
    """«favorable» o «desfavorable» solo si el intervalo del 95 % NO incluye el 50 %; si lo incluye es «dudoso» (puede ser ruido)."""
    m = margen(games)
    return "favorable" if wr - m > 50 else "desfavorable" if wr + m < 50 else "dudoso"


def tono(wr, games):
    """Color de una victoria por cruce: verde/rojo solo si el veredicto es claro; gris si puede ser ruido."""
    return {"favorable": "good", "desfavorable": "bad"}.get(veredicto(wr, games), "dim")


def tono_ventaja(delta, games):
    """Color de la ventaja «sobre su media»: verde/rojo solo si supera el margen de error de esa muestra."""
    return "dim" if abs(delta) <= margen(games) else ("good" if delta > 0 else "bad")

