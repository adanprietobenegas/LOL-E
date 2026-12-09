"""Guías de campeón y de cruces escritas a mano: lo que las estadísticas no dicen (el porqué de cada decisión y qué hacer en cada tramo de nivel).

Cada campeón con guía tiene un archivo `assets/guias/<id de Data Dragon>.json` (p. ej. `Urgot.json`). Formato (versión 1):

    {"v": 1, "champ": "Urgot", "patch": "26.24", "estado": "borrador" | "validada", "autor": "quién la escribió o la validó",
     "valoracion": {"dificultad": 1-10, "viabilidad": 1-10, "linea": 1-10, "peleas": 1-10, "nota": "…"},   (OPCIONAL: es opinión de quien firma la ficha)
     "pros": ["…"], "contras": ["…"],
     "habilidades": {"orden": "…", "porque": "…", "notas": {"P": ["…"], "Q": [...], "W": [...], "E": [...], "R": [...]}},
     "runas": {"base": {"principal": [4 ids], "secundaria": [2 ids], "fragmentos": [3 ids], "texto": "…"},
               "variantes": [{"cuando": "…", "cambia": "…", "porque": "…", "quita": [ids], "pone": [ids]}]},
     "objetos": {"inicio": [{"id": 1055, "porque": "…"}], "nucleo": [...], "situacionales": [...]},
     "fases": [{"niveles": "1-3", "texto": "…"}],
     "trucos": [{"nombre": "…", "texto": "…"}],
     "cruces": {"<id del rival>": {"dureza": "dura" | "pareja" | "favorable", "resumen": "…", "consejos": ["…"],
                                  "plan": [{"niveles": "1-3", "texto": "…"}]}}}

Reglas (como en `claves.py` y los consejos según línea y campeón):
- NUNCA se inventa: un campeón o un cruce sin ficha devuelve None y la pantalla no enseña nada (no «sin datos» inventados).
- Una ficha «borrador» se enseña marcada como tal hasta que quien conoce el campeón la valide.
- Los objetos van por id de Data Dragon (el nombre y el icono salen del catálogo del parche, en español).
- Las puntuaciones («valoracion») y la dureza de un cruce («dureza») son OPINIÓN, y cambian con el rango, el rival y el parche: solo se escriben si quien valida la ficha las firma con su rango; si no, se omiten.
  Lo medido (victorias por cruce, con su muestra) sale de las estadísticas en vivo y lo oficial (alcances, enfriamientos) de «Tu duelo contra X»; la ficha no lo repite.
- Los textos son propios: una guía ajena (p. ej. la de Mobafire que se tomó de referencia del formato) no se copia ni se traduce.
- Caducan con los parches: el archivo guarda el parche en el que se escribió y `stale()` avisa cuando el actual es posterior.
"""
import json
import os
import sys

import claves

VERSION_FORMATO = 1
ESTADOS = ("borrador", "validada")
DUREZAS = {"dura": "Cruce difícil", "pareja": "Cruce igualado", "favorable": "Cruce favorable"}
VALORACIONES = ("dificultad", "viabilidad", "linea", "peleas")
HABILIDADES = ("P", "Q", "W", "E", "R")
GRUPOS_OBJETOS = ("inicio", "nucleo", "situacionales")
_cache = {}


def _carpeta():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "guias")


def for_champ(key):
    """La ficha del campeón (id de Data Dragon, p. ej. «Urgot») o None si no hay o el archivo está roto."""
    key = (key or "").strip()
    if not key or not key.isalnum():   # el id va a una ruta: solo letras y números
        return None
    if key not in _cache:
        try:
            with open(os.path.join(_carpeta(), key + ".json"), encoding="utf-8") as f:
                ficha = json.load(f)
        except (OSError, ValueError):
            ficha = None
        _cache[key] = ficha if isinstance(ficha, dict) and not problemas(ficha) else None
    return _cache[key]


def cruce(key, rival):
    """La ficha de «key contra rival» (ids de Data Dragon) o None."""
    ficha = for_champ(key)
    return (ficha.get("cruces") or {}).get(rival or "") if ficha else None


def campeones():
    """Los ids de los campeones que tienen ficha válida, en orden alfabético."""
    try:
        nombres = sorted(n[:-5] for n in os.listdir(_carpeta()) if n.endswith(".json"))
    except OSError:
        return []
    return [n for n in nombres if for_champ(n)]


def es_borrador(ficha):
    return not ficha or ficha.get("estado") != "validada"


def stale(ficha, dd_version):
    """El parche actual si es posterior al de la ficha (puede haber cambiado); cadena vacía si no."""
    cur, ver = claves.patch_of(dd_version), (ficha or {}).get("patch", "")
    n = lambda v: tuple(int(x) for x in v.split("."))
    try:
        return cur if cur and ver and n(cur) > n(ver) else ""
    except ValueError:
        return ""


def _texto(x):
    return isinstance(x, str) and bool(x.strip())


def _ids(lista, n=None):
    return (isinstance(lista, list) and (n is None or len(lista) == n)
            and all(isinstance(x, int) and not isinstance(x, bool) for x in lista))


def _niveles(lista, donde, out):
    if not isinstance(lista, list) or not lista:
        out.append(f"{donde}: falta el plan por niveles")
        return
    for i, f in enumerate(lista):
        if not (isinstance(f, dict) and _texto(f.get("niveles")) and _texto(f.get("texto"))):
            out.append(f"{donde}[{i}]: cada tramo necesita «niveles» y «texto»")


def problemas(f):
    """Lista de problemas del formato de una ficha (vacía si está bien). Las pruebas la exigen vacía en todos los archivos del repositorio."""
    out = []
    if not isinstance(f, dict):
        return ["la ficha no es un objeto"]
    if f.get("v") != VERSION_FORMATO:
        out.append(f"versión de formato {f.get('v')!r}, se esperaba {VERSION_FORMATO}")
    if not _texto(f.get("champ")):
        out.append("falta «champ»")
    if not (_texto(f.get("patch")) and all(p.isdigit() for p in f["patch"].split(".")) and len(f["patch"].split(".")) == 2):
        out.append("«patch» debe ser como «26.24»")
    if f.get("estado") not in ESTADOS:
        out.append(f"«estado» debe ser uno de {ESTADOS}")
    if not _texto(f.get("autor")):
        out.append("falta «autor»")
    val = f.get("valoracion")
    if val is not None and not isinstance(val, dict):
        out.append("«valoracion» debe ser un objeto (o no ponerse)")
    elif val is not None:
        for k in VALORACIONES:
            if not (isinstance(val.get(k), int) and not isinstance(val.get(k), bool) and 1 <= val[k] <= 10):
                out.append(f"valoracion.{k} debe ser un entero de 1 a 10")
        if not _texto(val.get("nota")):
            out.append("valoracion.nota: explica la valoración en una frase")
    for k in ("pros", "contras"):
        if not (isinstance(f.get(k), list) and f[k] and all(_texto(x) for x in f[k])):
            out.append(f"«{k}» debe ser una lista de textos")
    hab = f.get("habilidades")
    if not isinstance(hab, dict) or not (_texto(hab.get("orden")) and _texto(hab.get("porque"))):
        out.append("habilidades: faltan «orden» y «porque»")
    else:
        for k, lista in (hab.get("notas") or {}).items():
            if k not in HABILIDADES or not (isinstance(lista, list) and lista and all(_texto(x) for x in lista)):
                out.append(f"habilidades.notas.{k}: clave o textos no válidos")
    runas = f.get("runas")
    base = runas.get("base") if isinstance(runas, dict) else None
    if not (isinstance(base, dict) and _texto(base.get("texto"))):
        out.append("runas.base: falta el texto")
    else:
        for k, n in (("principal", 4), ("secundaria", 2), ("fragmentos", 3)):
            if not _ids(base.get(k), n):
                out.append(f"runas.base.{k}: deben ser {n} ids numéricos")
    for i, v in enumerate((runas or {}).get("variantes") or [] if isinstance(runas, dict) else []):
        if not (isinstance(v, dict) and all(_texto(v.get(c)) for c in ("cuando", "cambia", "porque"))):
            out.append(f"runas.variantes[{i}]: necesita «cuando», «cambia» y «porque»")
        elif not (_ids(v.get("quita")) and _ids(v.get("pone")) and len(v["quita"]) == len(v["pone"])):
            out.append(f"runas.variantes[{i}]: «quita» y «pone» son listas de ids de la misma longitud (pueden ir vacías)")
    obj = f.get("objetos")
    if not isinstance(obj, dict):
        out.append("falta «objetos»")
    else:
        for g in GRUPOS_OBJETOS:
            lista = obj.get(g)
            if not (isinstance(lista, list) and lista):
                out.append(f"objetos.{g}: lista vacía o ausente")
                continue
            for i, o in enumerate(lista):
                if not (isinstance(o, dict) and isinstance(o.get("id"), int) and _texto(o.get("porque"))):
                    out.append(f"objetos.{g}[{i}]: necesita «id» (número) y «porque»")
    _niveles(f.get("fases"), "fases", out)
    for i, t in enumerate(f.get("trucos") or []):
        if not (isinstance(t, dict) and _texto(t.get("nombre")) and _texto(t.get("texto"))):
            out.append(f"trucos[{i}]: necesita «nombre» y «texto»")
    for rival, c in (f.get("cruces") or {}).items():
        d = f"cruces.{rival}"
        if not (isinstance(rival, str) and rival.isalnum()):
            out.append(f"{d}: el id del rival debe ser el de Data Dragon")
        if not isinstance(c, dict):
            out.append(f"{d}: no es un objeto")
            continue
        if c.get("dureza") not in DUREZAS:
            out.append(f"{d}.dureza debe ser una de {tuple(DUREZAS)}")
        if not _texto(c.get("resumen")):
            out.append(f"{d}: falta «resumen»")
        if not (isinstance(c.get("consejos"), list) and 3 <= len(c["consejos"]) <= 5 and all(_texto(x) for x in c["consejos"])):
            out.append(f"{d}.consejos: de 3 a 5 textos")
        _niveles(c.get("plan"), f"{d}.plan", out)
    return out
