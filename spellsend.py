"""Poner en la selección los hechizos de invocador de la build que enseña LOL-E, solo cuando el jugador pulsa el botón.

El cliente expone `PATCH /lol-champ-select/v1/session/my-selection` con `spell1Id` (tecla D) y `spell2Id` (tecla F). Reglas:
- Destello se queda en la tecla en la que lo llevas; si ahora no lo llevas, en la última en la que se le vio y, si no, en la F.
- Sin Destello, un hechizo que ya llevas no cambia de tecla.
- Solo se tocan tus dos hechizos, solo en la selección y nunca solos.
"""
import threading
import urllib.error

import itemset
import lol_advisor as core
import cliente_lcu
import nucleo

SESSION = "/lol-champ-select/v1/session"
FLASH = 4
D, F = 0, 1


def arrange(wanted, current, flash_key=F):
    """(hechizo de la D, hechizo de la F) o None si no son dos distintos. `current`: los que llevas ahora, en ese orden."""
    ids = [int(s) for s in wanted or [] if s]
    if len(ids) != 2 or ids[0] == ids[1]:
        return None
    current = list(current or [0, 0])[:2]
    if FLASH in ids:
        key = current.index(FLASH) if FLASH in current else flash_key if flash_key in (D, F) else F
        other = ids[1] if ids[0] == FLASH else ids[0]
        return (FLASH, other) if key == D else (other, FLASH)
    a, b = ids
    if (len(current) == 2) and (current[F] == a or current[D] == b):
        a, b = b, a
    return a, b


def _mine(session):
    cell = (session or {}).get("localPlayerCellId")
    return next((p for p in (session or {}).get("myTeam") or [] if p.get("cellId") == cell), None)


def apply(lcu, wanted, conf, names=None):
    """Escribe los dos hechizos y comprueba que han quedado. Devuelve (ok, mensaje)."""
    me = _mine(lcu.get(SESSION))
    if me is None:
        return False, "Solo se pueden poner durante la selección de campeón."
    current = [me.get("spell1Id"), me.get("spell2Id")]
    if FLASH in current:
        conf["flash_key"] = current.index(FLASH)
    pair = arrange(wanted, current, conf.get("flash_key", F))
    if pair is None:
        return False, "Faltan datos de los hechizos: ponlos a mano."
    itemset._call(lcu, "PATCH", SESSION + "/my-selection", {"spell1Id": pair[0], "spell2Id": pair[1]})
    back = _mine(lcu.get(SESSION)) or {}
    if (back.get("spell1Id"), back.get("spell2Id")) != pair:
        return False, "El cliente no ha cambiado los hechizos: ponlos a mano."
    names = names or {}
    return True, f"Hechizos puestos: {names.get(pair[0], pair[0])} en la D y {names.get(pair[1], pair[1])} en la F."


_lock = threading.Lock()


def send(conf, wanted, names=None):
    """Devuelve (ok, mensaje). Bloquea: llamar desde un hilo."""
    if getattr(core, "DEMO_MODE", False):   # la demostración usa datos inventados: nunca escribe en tu cliente
        return False, "En la demostración no se envía nada a tu cliente."
    try:
        found = cliente_lcu.find_client(conf)
        if not found:
            return False, "El cliente de League no está abierto."
        before = conf.get("flash_key")
        with _lock:
            out = apply(cliente_lcu.LCU(*found), wanted, conf, names)
        if conf.get("flash_key") != before:
            try:
                nucleo.save_conf(dict(conf))   # copia: la ventana puede estar cambiando `conf` mientras se recorre
            except Exception:
                nucleo.log_exc("Guardar la tecla de Destello")   # los hechizos ya están puestos: no se dice que falló

        return out
    except urllib.error.HTTPError as e:
        return False, f"El cliente rechazó los hechizos (error {e.code}): ponlos a mano."
    except Exception as e:
        return False, f"No se pudieron enviar ({type(e).__name__})."


def send_async(conf, wanted, names, result):
    """Como send(), en un hilo; deja el resultado en `result` ({"state": "sending"|"done", "ok": bool, "msg": str})."""
    result.update(state="sending", ok=False, msg="")

    def go():
        ok, msg = send(conf, wanted, names)
        nucleo.diag("Hechizos: " + ("enviados" if ok else f"no enviados. {msg}"))
        result.update(state="done", ok=ok, msg=msg)
    threading.Thread(target=go, daemon=True).start()
