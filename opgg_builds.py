"""Builds de op.gg como segunda opinión: objetos iniciales, botas, builds de objetos principales y orden de habilidades.

Cada web calcula con su muestra y sus filtros de rango, así que las builds no siempre coinciden con las de Lolalytics: mostrar las dos
ayuda a ver en qué hay acuerdo. La página se descarga con PowerShell (oculto) porque Python rechaza a veces la cadena de certificados
de op.gg. Se guarda un día. Si la web cambia, la función devuelve None y la aplicación sigue con Lolalytics.
"""
import json, os, re, subprocess, threading, time
import safeio

import lol_advisor as core
import cliente_lcu
import nucleo
import matchups

TTL = 24 * 3600
LANE = {"top": "top", "jungle": "jungle", "middle": "mid", "bottom": "adc", "support": "support"}
_state = {}
_lock = threading.Lock()


def url(champ, lane):
    return f"https://op.gg/lol/champions/{matchups.slug(champ)}/build/{LANE.get(lane, lane)}"


def _text(html):
    seg = re.sub(r'<img[^>]*?/item/(\d+)\.png[^>]*>', r'[I\1]', html)
    return re.sub(r"\|+", "|", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", seg)))


ROW = re.compile(r"((?:\[I\d+\]\|?)+)(\d{1,3}(?:\.\d+)?)%\|([\d,]+)(?:\| \|Games\||\s+games\|)(\d{1,3}(?:\.\d+)?)%")   # formato antiguo («| |Games|») y el de ahora («9,831 games|»)


def _rows(txt):
    out = []
    for items, pr, games, wr in ROW.findall(txt):
        out.append({"items": [int(x) for x in re.findall(r"\[I(\d+)\]", items)], "pr": float(pr), "games": int(games.replace(",", "")), "wr": float(wr)})
    return out


def parse(html):
    """{starters, boots, core, skills} o None. Cada fila: {items, pr (uso), games, wr (victorias)}."""
    t = _text(html)
    i0, i1, i2 = t.find("Starter items"), t.find("Boots Table"), t.find("Builds Table")
    if min(i0, i1, i2) < 0 or not (i0 < i1 < i2):
        return None
    starters, boots = _rows(t[i0:i1]), _rows(t[i1:i2])
    nxt = t.find("Table|", i2 + 12)
    core_rows = _rows(t[i2:nxt if nxt > i2 else i2 + 4000])
    out = {"starters": starters[:3], "boots": [{**b, "id": b["items"][0]} for b in boots[:3] if b["items"]], "core": core_rows[:4], "v": 1}
    s0 = t.find("Skill order")
    if s0 >= 0:
        m = re.search(r"((?:\|[QWER]){14,18})", t[s0:s0 + 400])
        if m:
            seq = re.findall(r"[QWER]", m.group(1))
            out["skill_seq"] = seq[:18]
            cnt = {k: seq[:15].count(k) for k in "QWE"}
            out["skills"] = sorted(cnt, key=lambda k: (-cnt[k], seq.index(k) if k in seq else 99))
    return out if out["core"] and out["boots"] else None


def _fetch(champ, lane):
    tmp = nucleo.ruta(f"opgg_build_{os.getpid()}_{threading.get_ident()}.tmp")   # uno por petición: dos descargas a la vez no se pisan
    os.makedirs(nucleo.CACHE, exist_ok=True)
    ps = ("Invoke-WebRequest -UseBasicParsing -TimeoutSec 40 -Headers @{'User-Agent'='Mozilla/5.0';'Accept-Language'='en'} "
          f"-Uri '{url(champ, lane)}' -OutFile '{cliente_lcu.ps_quote(tmp)}'")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps], check=True, timeout=90,
                   capture_output=True, **{k: v for k, v in cliente_lcu.quiet().items() if k != "stdin"})
    try:
        with open(tmp, encoding="utf-8", errors="replace") as f:
            return f.read()
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


KEEP = 3 * 24 * 3600   # la foto de comparación se renueva cuando tiene más de tres días


def with_trend(data, saved):
    """Añade `prev` ({ts, core: [{items, pr}]}): lo que usaba la gente cuando se guardó por primera vez hace al menos medio día, para ver qué build sube.
    Mientras esa foto tenga menos de tres días se conserva; después se parte de la última."""
    if not saved:
        return data
    prev = saved["data"].get("prev")
    if prev and time.time() - prev["ts"] < KEEP:
        return {**data, "prev": prev}
    if time.time() - saved["ts"] >= 12 * 3600:
        return {**data, "prev": {"ts": saved["ts"], "core": [{"items": r["items"], "pr": r["pr"]} for r in saved["data"].get("core", [])]}}
    return {**data, **({"prev": prev} if prev else {})}


def rising(data, items, min_gain=1.5):
    """Puntos de uso que ha ganado la build `items` desde la foto de comparación (>= `min_gain`), o None. Una build que no estaba antes cuenta desde 0."""
    prev = (data or {}).get("prev")
    if not prev:
        return None
    was = {frozenset(r["items"]): r["pr"] for r in prev["core"]}
    now = next((r["pr"] for r in data["core"] if frozenset(r["items"]) == frozenset(items)), None)
    if now is None:
        return None
    gain = now - was.get(frozenset(items), 0.0)
    return round(gain, 1) if gain >= min_gain else None


def load(cache_dir, champ, lane, force=False):
    path = os.path.join(cache_dir, "builds", f"opgg_{matchups.slug(champ)}_{lane}.json")
    old = saved = None
    try:
        saved = json.load(open(path, encoding="utf-8"))
        old = saved["data"]
        if not force and time.time() - saved["ts"] < TTL:
            return old
    except Exception:
        pass
    try:
        data = parse(_fetch(champ, lane))
    except Exception:
        if old:   # sin red o la fuente falla: mejor lo último guardado (marcado) que nada
            return {**old, "stale": True}
        raise
    if not data:
        if old:
            return {**old, "stale": True}
        raise RuntimeError("op.gg no tiene todavía esta build.")
    try:
        data = with_trend(data, saved)
    except Exception:   # sin foto previa válida: se sigue sin tendencia
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    safeio.write(path, {"ts": time.time(), "data": data})
    return data


RETRY_ERR = 300   # segundos antes de volver a intentar una descarga fallida
_failed = {}
_at = {}   # cuándo se resolvió cada petición
REFRESH = 6 * 3600   # con LOL-E abierto días, o un parche nuevo a mitad, la build vuelve a pedirse pasadas unas horas (y a los 5 min si lo último fue una copia desfasada)


def request(cache_dir, champ, lane):
    key = ("opgg", matchups.slug(champ), lane)
    with _lock:
        st = _state.get(key)
        viejo = st and st[0] == "ok" and time.time() - _at.get(key, time.time()) > (RETRY_ERR if (st[1] or {}).get("stale") else REFRESH)
        if st and not viejo and not (st[0] == "error" and time.time() - _failed.get(key, 0) > RETRY_ERR):
            return key
        _state[key] = ("loading",)

    def go():
        try:
            _state[key] = ("ok", load(cache_dir, champ, lane))
            _at[key] = time.time()
        except Exception as e:
            _state[key] = ("error", str(e) if isinstance(e, RuntimeError) else f"No se pudo leer op.gg ({type(e).__name__}).")
            _failed[key] = time.time()
    threading.Thread(target=go, daemon=True).start()
    return key


def peek(key):
    return _state.get(key, ("loading",))
