"""Analizar en segundo plano las últimas partidas de la Grieta que aún no tienen análisis, para que el objetivo y los patrones no dependan de haber
jugado con LOL-E abierto. Solo LEE el cliente (detalle y línea de tiempo de tus partidas), una partida cada pocos segundos y únicamente fuera de
cola, selección y partida: en cuanto entras en una, se para y sigue otro rato."""
import json
import os
import threading
import urllib.error

import analysis
import history
import patrones

LIMIT = 20       # las más recientes: de más atrás el cliente apenas guarda líneas de tiempo y el patrón mira lo reciente
PAUSE = 4.0      # segundos entre partidas

_idle = threading.Event()   # puesto = fuera de cola, selección y partida
_lock = threading.Lock()
_running = False
_gone = set()               # partidas sin línea de tiempo en el cliente: no se vuelven a pedir hasta reconectar
_fails = {}                 # fallos de red por partida: a la segunda se aparta, para que no tape a las anteriores


def reset():
    """Al reconectar con el cliente: lo que antes falló puede funcionar ahora."""
    _gone.clear()
    _fails.clear()


def set_idle(on):
    (_idle.set if on else _idle.clear)()


def pending(cache_dir, limit=LIMIT):
    """Ids (texto) de las `limit` últimas partidas de la Grieta sin remake que no tienen análisis guardado, de la más reciente a la más antigua."""
    games = history.load_all(history.hpath(cache_dir), history.gpath(cache_dir))
    recent = [g for g in games if g.get("q") in patrones.QUEUES and not g.get("rm") and g.get("t")][:limit]
    return [str(g["id"]) for g in recent
            if str(g["id"]) not in _gone and not os.path.exists(os.path.join(cache_dir, "analysis", f"{g['id']}.json"))]


def stale(cache_dir, limit=LIMIT, puuid=None):
    """Ids de las `limit` últimas partidas de la Grieta cuyo análisis guardado no trae el punto exacto de tus muertes (se hizo con una versión anterior) y que no se han
    intentado ya: se rehacen en segundo plano para que el mapa de «Dónde mueres» se llene sin esperar a partidas nuevas."""
    games = history.load_all(history.hpath(cache_dir), history.gpath(cache_dir))
    recent = [g for g in games if g.get("q") in patrones.QUEUES and not g.get("rm") and g.get("t")][:limit]
    out = []
    for g in recent:
        gid = str(g["id"])
        path = os.path.join(cache_dir, "analysis", f"{gid}.json")
        if gid in _gone or not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                a = json.load(f)
        except Exception:
            continue
        if not isinstance(a, dict) or (puuid and a.get("owner") not in (None, puuid)):
            continue   # de otra de tus cuentas: no se toca
        if isinstance(a, dict) and a.get("sure") and int(a.get("pos_tried") or 0) < analysis.POS_TRIES and not analysis.has_death_points(a):
            out.append(gid)
    return out


def run(lcu, puuid, cache_dir, say=lambda t: None, wait=None):
    """Analiza lo pendiente mientras se pueda (primero las partidas sin análisis, después las que se rehacen). Devuelve cuántas partidas quedaron analizadas."""
    wait = wait or _idle_wait
    new = pending(cache_dir)
    todo = new + [g for g in stale(cache_dir, puuid=puuid) if g not in new]
    done = 0
    for gid in todo:
        if not _idle.is_set():
            break
        try:
            result = analysis.load(lcu, int(gid), puuid, cache_dir, refresh=gid not in new)
        except (urllib.error.URLError, ConnectionError, OSError):
            _fails[gid] = _fails.get(gid, 0) + 1
            if _fails[gid] >= 2:
                _gone.add(gid)
            break   # el cliente se ha cerrado o va muy justo: otro rato
        except Exception as e:
            result = None
            say(f"Análisis en segundo plano: la partida {gid} no se pudo analizar ({type(e).__name__})")
        if result is None:
            _gone.add(gid)
        elif gid in new or analysis.has_death_points(result):   # una partida rehecha solo cuenta si de verdad ha cambiado
            done += 1
        if not wait(PAUSE):
            break
    if done:
        patrones.reset(cache_dir)   # el patrón se recalcula ya con lo nuevo
        say(f"Análisis en segundo plano: {done} {'partida' if done == 1 else 'partidas'} (quedan {len(pending(cache_dir)) + len(stale(cache_dir, puuid=puuid))})")
    return done


def _idle_wait(seconds):
    """Espera entre partidas; False si en ese rato se ha dejado de estar en reposo."""
    end = threading.Event()
    end.wait(seconds)
    return _idle.is_set()


def start(lcu, puuid, cache_dir, say=lambda t: None, finished=lambda n: None):
    """Lanza `run` en un hilo (solo uno a la vez). Devuelve True si lo ha lanzado."""
    global _running
    with _lock:
        if _running or not puuid or not _idle.is_set():
            return False
        _running = True

    def go():
        global _running
        try:
            n = run(lcu, puuid, cache_dir, say)
            if n:
                finished(n)
        except Exception as e:
            say(f"Análisis en segundo plano: fallo ({type(e).__name__} {e})")
        finally:
            _running = False
    threading.Thread(target=go, daemon=True).start()
    return True
