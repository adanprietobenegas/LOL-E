"""Enfrentamientos globales: los mejores picks contra un campeón rival, sin tener en cuenta tu repertorio.

Fuente: la página pública de «counters» de Lolalytics. Una descarga por rival y línea (≈1,3 MB, 0,2 s), guardada un día.
Si la web cambia o falla, la pestaña lo dice y el resto de la aplicación sigue igual.
"""
import html as _html
import nucleo
import safeio
import json, os, re, time, urllib.error, urllib.request

LANES = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}
LANE_NAMES = {"top": "Superior", "jungle": "Jungla", "middle": "Central", "bottom": "Tirador", "support": "Apoyo"}
SLUG_FIX = {"monkeyking": "wukong"}
UA = {"User-Agent": "Mozilla/5.0 (compatible; LOL-E)", "Accept-Language": "en"}
ROW = re.compile(r"\|([^|]{2,26})\|(\d{1,2}(?:\.\d+)?)%\|VS\|Δ\|1\| ?(-?\d+(?:\.\d+)?)\| • \|Δ\|2\| ?(-?\d+(?:\.\d+)?)\|"
                 r"(\d{1,2}(?:\.\d+)?)%\|VS\|([\d,]+) Games")
TTL = 24 * 3600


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
    actual = nucleo.parche_juego()
    parches = [nucleo.parche_pedido()] + ([nucleo.parche_anterior(actual)] if nucleo.parche_anterior(actual) else [])   # el tuyo y, de referencia, el anterior
    total = lambda rs: sum(x["games"] for x in rs)
    mejor = []
    for parche in parches:
        for tier in (None, "all"):  # primero el rango por defecto; si no hay datos, todos los rangos (campeones o líneas poco jugados)
            try:
                req = urllib.request.Request(url_for(champ, lane, tier, parche), headers=UA)
                with urllib.request.urlopen(req, timeout=30) as r:
                    got = parse(r.read().decode("utf8", "replace"))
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
                    mejor = got
                break
        if total(mejor) >= MIN_REF or failed is not None:
            break
    rows = mejor
    if not rows and failed is not None:
        try:   # la fuente no responde: lo guardado, aunque haya caducado, vale más que nada
            return json.load(open(path, encoding="utf-8"))["rows"]
        except Exception:
            raise RuntimeError(f"Lolalytics no responde ahora ({type(failed).__name__}). Se reintenta solo.")
    if not rows:  # un campeón nuevo puede tener pocos enfrentamientos con datos: con alguno basta
        raise RuntimeError("Lolalytics no tiene todavía enfrentamientos de este campeón en esa línea. Prueba otra línea.")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    safeio.write(path, {"ts": time.time(), "patch": actual, "rows": rows})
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


def best_against(champs, enemy_cid, lane, cache_dir, force=False, min_games=100):
    """Campeones ordenados por su tasa de victorias contra `enemy_cid`. Devuelve [{cid, wr, delta, games}]."""
    rows = load(cache_dir, champs[enemy_cid], lane, force)
    ids = {norm(c["name"]): cid for cid, c in champs.items()}
    out = []
    for r in rows:
        cid = ids.get(norm(r["name"]))
        if cid and r["games"] >= min_games:
            out.append({"cid": cid, "wr": round(100 - r["wr"], 2), "delta": round(-r["d1"], 2), "games": r["games"],
                        "tier": r.get("tier", "default")})
    out.sort(key=lambda x: -x["wr"])
    return out
