"""Objetos del juego (Data Dragon, oficial de Riot): nombre, coste, descripción corta e icono, en español."""
import html, json, os, re, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; LOL-E)"}
SCHEMA = 6   # 6: añade «s» (stats) y «p» (pasivas y activas resumidas) para un único globo en todas las pantallas; 5: añade «sr» (se vende en la Grieta); 4: añade «from» (la receta de cada objeto, con repetición)


def load(cache_dir, version):
    """{id: {n: nombre, g: coste total, d: descripción corta, i: archivo de icono}}. Se guarda por parche."""
    path = os.path.join(cache_dir, "items.json")
    try:
        saved = json.load(open(path, encoding="utf-8"))
        if saved.get("version") == version and saved.get("items") and saved.get("schema") == SCHEMA:
            return {int(k): v for k, v in saved["items"].items()}
    except Exception:
        saved = None
    try:
        req = urllib.request.Request(f"https://ddragon.leagueoflegends.com/cdn/{version}/data/es_ES/item.json", headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf8"))["data"]
    except Exception:
        # sin red: lo guardado de este mismo parche sirve aunque sea de un esquema anterior (sin recetas: «Puedes comprar» no opinará)
        if isinstance(saved, dict) and saved.get("version") == version and saved.get("items"):
            return {int(k): v for k, v in saved["items"].items()}
        raise
    items = {int(k): {"n": v.get("name", ""), "g": (v.get("gold") or {}).get("total", 0), "d": v.get("plaintext", ""),
                      "i": (v.get("image") or {}).get("full", f"{k}.png"), "t": v.get("tags") or [], "into": [int(x) for x in v.get("into", [])],
                      "from": [int(x) for x in v.get("from", [])], "depth": v.get("depth"),
                      "s": summary(v.get("description", ""))[0], "p": summary(v.get("description", ""))[1],
                      "sr": bool((v.get("maps") or {}).get("11", True)) and (v.get("gold") or {}).get("purchasable", True) and v.get("inStore", True), "x": _effects(v.get("description", ""))}
             for k, v in data.items()}
    os.makedirs(cache_dir, exist_ok=True)
    json.dump({"version": version, "schema": SCHEMA, "items": items}, open(path, "w", encoding="utf-8"))
    return items


def _clean(t):
    """Texto plano de un trozo de la descripción oficial (que viene con etiquetas de colores y saltos de línea)."""
    t = re.sub(r"<br\s*/?>|</li>|<li>", " ", t or "")
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def _first(t, limit=150):
    """La primera frase (o lo que quepa) de un texto, sin cortar a mitad de palabra."""
    t = _clean(t)
    cut = re.search(r"(?<=[.!?])\s(?=[A-ZÁÉÍÓÚÑ¡¿])", t)
    if cut and cut.start() <= limit:
        return t[:cut.start()]
    if len(t) <= limit:
        return t
    return t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def summary(desc):
    """(stats, efectos) de un objeto sacados de su descripción oficial: ['40 de daño de ataque', '550 de vida'] y [('Tiranía', 'Obtienes …')…].
    Es lo que enseña el globo de cualquier objeto en cualquier pantalla (antes unos llevaban una frase, otros nada y otros el texto entero)."""
    m = re.search(r"<stats>(.*?)</stats>", desc or "", re.S)
    stats = [x for x in (_clean(p) for p in re.split(r"<br\s*/?>", m.group(1))) if x] if m else []
    rest = (desc or "")[m.end():] if m else (desc or "")
    efectos = []
    for g in re.finditer(r"<(passive|active)>(.*?)</\1>(.*?)(?=<(?:passive|active)>|</mainText>|$)", rest, re.S):
        name, body = _clean(g.group(2)).rstrip(":"), _first(g.group(3))
        if name or body:
            efectos.append((name, body))
    if not efectos:
        solo = _first(re.sub(r"<(rules|flavorText)>.*?</\1>", "", rest, flags=re.S))
        if solo:
            efectos.append(("", solo))
    return stats, efectos[:4]


def _effects(desc):
    """Efectos útiles para elegir objetos según la situación, sacados de la descripción oficial: antiheal, tenacidad, vidamax…"""
    d = desc.lower()
    out = []
    if "heridas graves" in d:
        out.append("antiheal")
    if "tenacidad" in d:
        out.append("tenacidad")
    if "penetración de armadura" in d or "penetración de armadura".replace("ó", "o") in d:
        out.append("penarm")
    if "penetración mágica" in d:
        out.append("penmag")
    if "vida máxima" in d and "daño" in d and "objetivo" in d:
        out.append("vidamax")
    return out


def icon_url(version, iid):
    return f"https://ddragon.leagueoflegends.com/cdn/{version}/img/item/{iid}.png"
