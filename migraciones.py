"""Versión de los datos guardados en `cache/` (esquema) y cómo pasar de una a otra. Antes de tocar nada se guarda una copia del historial y los ajustes."""
import os
import shutil
import time

import history
import nucleo
from version import APP_VERSION


def _scrub_3(cache):
    """Esquema 2 -> 3: la última selección (last_session.json) y las muestras de la partida en vivo guardaban los nombres e
    identificadores de tus compañeros y rivales. Solo sirven para depurar: se limpian los que ya hay."""
    files = [os.path.join(cache, "last_session.json")] + [os.path.join(cache, "live_samples", f)
                                                          for f in (os.listdir(os.path.join(cache, "live_samples")) if os.path.isdir(os.path.join(cache, "live_samples")) else [])]
    n = 0
    for p in files:
        d = nucleo.read_json(p, None) if p.endswith(".json") else None
        if d is not None:
            nucleo.write_json(p, nucleo.scrub(d))
            n += 1
    nucleo.diag(f"Migración de privacidad: {n} archivos de depuración sin nombres ni identificadores")


def _roles_1(cache):
    """Esquema 1 -> 2: las partidas guardadas como «JUNGLE» con la regla antigua (la etiqueta cruda del cliente) no son de fiar:
    solo 5 de 16 lo eran en los datos reales. Se dejan sin línea ni rival, y las que el cliente aún entrega (sus últimas 200)
    se recalculan solas al conectar. Las más antiguas se quedan sin línea: mejor ninguna que una equivocada."""
    n = 0
    for f in os.listdir(cache):
        if not (f.startswith(("history", "games")) and f.endswith(".json")):
            continue
        path = os.path.join(cache, f)
        data = nucleo.read_json(path, None)
        if not isinstance(data, dict):
            continue
        changed = False
        for e in data.values():
            if isinstance(e, dict) and e.get("r") == "JUNGLE" and e.get("rv") != history.ROLE_V:
                e["r"] = ""
                if "o" in e:
                    e["o"] = 0
                changed, n = True, n + 1
        if changed:
            nucleo.write_json(path, data)
    nucleo.diag(f"Migración de líneas: {n} partidas marcadas como jungla sin comprobar quedan sin línea hasta recalcularse")


SCHEMA = 3   # sube cuando cambie la forma de algún archivo de cache/; MIGRATIONS[n] lleva los datos de la versión n a la n+1
MIGRATIONS = {1: _roles_1, 2: _scrub_3}
COPIAS = 2   # cuántas copias previas a una migración se conservan


def copia_previa(v):
    """Antes de migrar: copia tu historial, tus partidas y tus ajustes a `cache/copia_esquema_<v>_<fecha>/`. Devuelve la carpeta o None si no había nada que copiar."""
    cache = nucleo.CACHE
    try:
        origen = [os.path.join(cache, f) for f in os.listdir(cache) if f.startswith(("history", "games")) and f.endswith(".json")]
    except OSError:
        return None
    if not origen:
        return None
    if os.path.exists(nucleo.CONF_FILE):
        origen.append(nucleo.CONF_FILE)
    previas = sorted(d for d in os.listdir(cache) if d.startswith(f"copia_esquema_{v}_"))
    if previas:   # ya hay copia de ESTE esquema (la migración falló y se reintenta): la original se conserva, no se rota por copias de datos a medio migrar
        return os.path.join(cache, previas[0])
    destino = os.path.join(cache, f"copia_esquema_{v}_{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(destino, exist_ok=True)
    for p in origen:
        shutil.copy2(p, destino)
    viejas = sorted((d for d in os.listdir(cache) if d.startswith("copia_esquema_")), key=lambda d: d.rsplit("_", 1)[-1])
    for d in viejas[:-COPIAS]:
        shutil.rmtree(os.path.join(cache, d), ignore_errors=True)
    nucleo.diag(f"Copia previa a la migración: {len(origen)} archivos en {os.path.basename(destino)}")
    return destino


def check_schema():
    """cache/schema.json dice con qué versión de datos se escribió la carpeta. Si es anterior, se copia lo valioso y se aplican las migraciones
    pendientes, una a una; si es posterior (se instaló una versión más antigua encima), se avisa en el registro y no se toca."""
    path = nucleo.ruta("schema.json")
    cur = nucleo.read_json(path, None)
    v = cur.get("v") if isinstance(cur, dict) and isinstance(cur.get("v"), int) else 0
    if v > SCHEMA:
        nucleo.diag(f"Datos de una versión más nueva (esquema {v}, esta app usa el {SCHEMA}): no se modifican")
        return v
    try:
        if v < SCHEMA:
            copia_previa(v)   # si falla la copia, no se migra (se reintenta al próximo arranque)
        for n in range(max(v, 1), SCHEMA):
            MIGRATIONS[n](nucleo.CACHE)
            nucleo.diag(f"Datos migrados del esquema {n} al {n + 1}")
        if v != SCHEMA:
            nucleo.write_json(path, {"v": SCHEMA, "app": APP_VERSION, "t": int(time.time())})
    except Exception:
        nucleo.log_exc("Migrar los datos guardados")
    return SCHEMA
