"""El plan de partida: campeón, línea, rival y equipos que enseña la pestaña «Partida», y en qué momento está.

Es un diccionario (lo leen las pantallas) y su estado va de "select" (en la selección) a "game" (jugando) y "done" (terminada,
«Última partida»). Aquí están todas las reglas de cuándo se crea, cambia, se guarda y se olvida; la ventana solo decide qué repintar.
Sin Tk: se prueba sola (tests/test_plan.py).
"""
import os

import modos
import nucleo

ARCHIVO = "last_plan.json"
EN_JUEGO = ("InProgress", "GameStart", "Reconnect")
EN_COLA = ("Matchmaking", "ReadyCheck", "ChampSelect")
_SIN_SELECCION = ("Lobby", "Matchmaking", "ReadyCheck", "None", None)
_FIN = ("PreEndOfGame", "EndOfGame", "WaitingForStats", "Lobby", "None", None)


# ---------- disco: se conserva el último plan para poder verlo al volver a abrir ----------

def guardar(plan):
    try:
        nucleo.write_json(nucleo.ruta(ARCHIVO), plan)
    except Exception:
        pass


def borrar():
    try:
        os.remove(nucleo.ruta(ARCHIVO))
    except OSError:
        pass


def cargar(champs):
    """El plan guardado al abrir la app (ya terminado), o None."""
    plan = nucleo.read_json(nucleo.ruta(ARCHIVO), None)
    if not plan or plan.get("cid") not in champs:
        return None
    plan["state"], plan["locked"] = "done", True
    return plan


# ---------- qué plan es ----------

def es_grieta(plan):
    """Solo en la Grieta hay líneas, rivales y rival directo (los planes antiguos no guardaban el modo: eran de la Grieta)."""
    return plan.get("kind") in (None, "sr")


def desde_seleccion(r):
    """El plan que sale de la selección con tu campeón marcado o bloqueado. En ARAM, Arena, etc. solo el campeón (no hay build de línea)."""
    mode = r["mode"]
    sr = mode["kind"] == "sr"
    return {"cid": r["mine"], "role": (r.get("role") or "") if sr else "", "opp": (r.get("lane_opp") or 0) if sr else 0,
            "opp_auto": (r.get("lane_opp_auto") or 0) if sr else 0, "opp_guess": bool(sr and r.get("lane_opp_guess")),
            "enemies": list(r["enemies"]) if sr else [], "allies": list(r["allies"]) if sr else [], "locked": bool(r.get("mine_locked")),
            "state": "select", "kind": mode["kind"], "group": mode.get("group", ""), "mayhem": mode.get("id") in modos.MAYHEM_QUEUES,
            "qid": mode.get("id")}


def al_leer_seleccion(actual, r, champs):
    """El plan tras una lectura de la selección; guarda o borra el archivo si cambia."""
    en_seleccion = (actual or {}).get("state") == "select"
    if not r.get("mine") or r["mine"] not in champs:
        if en_seleccion:
            return actual
        borrar()   # selección nueva sin campeón marcado: el plan de la partida anterior ya no vale (antes se quedaba y salía su build)
        return None
    plan = desde_seleccion(r)
    if plan != {**(actual or {}), "state": "select"}:
        guardar(plan)
        return plan
    return actual if en_seleccion else plan


def desde_jugadores(yo, mode, gm=""):
    """Plan hecho con la pantalla de carga: LOL-E se abrió (o el cliente volvió) con la partida en marcha. `mode` es el de la selección
    de esta partida, si se vio (Arena y ARAM no son la Grieta); si no, `gm` es el modo del marcador en vivo (CLASSIC, ARAM, KIWI, CHERRY)."""
    if not mode.get("kind") and gm:
        mode = {**mode, "kind": "aram" if gm in ("ARAM", "KIWI") else "other" if gm == "CHERRY" else "sr", "mayhem_gm": gm == "KIWI"}
    return {"cid": yo["cid"], "role": yo["role"], "opp": 0, "opp_auto": 0, "enemies": [], "allies": [], "locked": True, "state": "game",
            "kind": mode.get("kind") or "sr", "group": mode.get("group", ""), "mayhem": mode.get("id") in modos.MAYHEM_QUEUES or bool(mode.get("mayhem_gm")),
            "qid": mode.get("id") or 0}


# ---------- cómo se afina ----------

def con_jugadores(plan, ros, elegido):
    """Con los diez jugadores ya no se adivina: rivales reales, tu línea y tu rival directo. `elegido` es el rival puesto a mano
    (0 = ninguno); devuelve el que sigue valiendo. Solo en la Grieta."""
    enemies = [x["cid"] for x in ros if x["team"] == "enemy" and x["cid"]]
    yo = next((x for x in ros if x["me"]), None)
    if not plan.get("role") and yo and yo["role"]:
        plan["role"] = yo["role"]
    plan["enemies"] = enemies
    plan["allies"] = [x["cid"] for x in ros if x["team"] == "ally" and not x["me"] and x["cid"]]
    opp = next((x["cid"] for x in ros if x["team"] == "enemy" and x["role"] and x["role"] == plan.get("role") and x["cid"]), 0)
    if opp:
        plan["opp_auto"], plan["opp_guess"] = opp, False
    if elegido and elegido not in enemies:
        elegido = 0
    plan["opp"] = elegido or plan.get("opp_auto") or plan.get("opp") or 0
    return elegido


def admite_rival_real(plan):
    return bool(plan) and es_grieta(plan) and plan.get("state") != "done"


def con_rival_real(plan, real):
    """Manda el rival que la partida en vivo dice que tienes en línea. Devuelve el que había."""
    antes = plan.get("opp") or 0
    plan["opp_auto"] = plan["opp"] = real
    plan["opp_guess"] = False
    if real not in (plan.get("enemies") or []):
        plan["enemies"] = list(plan.get("enemies") or []) + [real]
    return antes


def con_rival_elegido(plan, elegido):
    """Rival puesto (o soltado, con 0) a mano fuera de la selección."""
    plan["opp"] = elegido or plan.get("opp_auto") or 0


# ---------- en qué momento está ----------

def en_marcha(plan):
    """Es de ESTA selección o partida: una cola nueva no lo borra."""
    return bool(plan) and plan.get("state") in ("select", "game")


def seleccion_abandonada(plan, flow):
    """Esquive o cola cancelada: no hubo partida, así que tampoco «Última partida»."""
    return bool(plan) and plan.get("state") == "select" and flow in _SIN_SELECCION


def cerrar_si_hay_otra_cola(plan, flow):
    """Ya se está en otra cola: la partida anterior acabó aunque no se vieran las fases de fin (cliente cerrado o reiniciado)."""
    if plan and plan.get("state") == "game" and flow in ("Matchmaking", "ReadyCheck"):
        plan["state"] = "done"


def avanzar(plan, flow):
    """Aplica la fase del cliente al plan: "empieza", "termina" o None si no cambia nada."""
    if flow in EN_JUEGO:
        if plan["state"] != "game":
            plan["state"] = "game"
            return "empieza"
    elif flow in _FIN and plan["state"] == "game":
        plan["state"] = "done"
        return "termina"
    return None


def cerrar_seleccion(plan):
    """El cliente se cerró a mitad de selección: se deja de mostrar como si siguiera."""
    if plan and plan.get("state") == "select":
        plan["state"] = "done"
