"""Modo observador (solo para desarrollo): LOL-E apunta en `observacion/*.jsonl` (carpeta del proyecto, fuera del repositorio) qué le dice el motor a la
ventana y por dónde navega quien la usa: fases, avisos de estado, pantallas visitadas y cuánto tiempo, repintados lentos. Sirve para revisar el
comportamiento real en cola, selección y partida y sacar ideas (`herramientas/observar.py informe`).
Apagado de serie: solo se activa con la variable de entorno LOLE_OBSERVAR=1. Nunca anota nombres, identificadores de cuenta ni texto libre del jugador:
de cada evento solo el tipo, su forma (cuántos datos trae) y, de las fases y las pantallas, su nombre."""
import json
import os
import threading
import time

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "observacion")
_LOCK = threading.Lock()
_ESTADO = {"archivo": None}


def activo():
    return os.environ.get("LOLE_OBSERVAR") == "1"


def _archivo():
    if _ESTADO["archivo"] is None:
        os.makedirs(CARPETA, exist_ok=True)
        _ESTADO["archivo"] = os.path.join(CARPETA, time.strftime("sesion_%Y%m%d_%H%M%S") + ".jsonl")
    return _ESTADO["archivo"]


def anotar(tipo, **datos):
    """Una línea JSON por suceso, con la hora. No hace nada si el modo observador está apagado; nunca rompe la app."""
    if not activo():
        return
    try:
        with _LOCK, open(_archivo(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 2), "tipo": tipo, **datos}, ensure_ascii=False) + "\n")
    except (OSError, TypeError, ValueError):
        pass


def forma(x):
    """Qué trae un dato sin enseñarlo: tipo y tamaño."""
    if isinstance(x, dict):
        return f"dict({len(x)})"
    if isinstance(x, (list, tuple, set)):
        return f"{type(x).__name__}({len(x)})"
    return type(x).__name__


def evento(ev):
    """Un evento del motor a la ventana (`("phase", flow)`, `("status", texto)`, ...). Solo el nombre y la forma; de «phase» el nombre de la fase."""
    kind = ev[0]
    if kind == "phase":
        anotar("fase", fase=str(ev[1]))
    elif kind == "status":
        anotar("estado", texto=str(ev[1])[:140] if ev[1] and not _lleva_nombre(str(ev[1])) else ("" if not ev[1] else "(texto con datos)"))
    else:
        anotar("evento", nombre=str(kind), forma=[forma(a) for a in ev[1:]])


def _lleva_nombre(texto):
    """Los avisos de estado del motor son frases fijas; si alguno llevase un nombre propio (algo con «#» de etiqueta de Riot) no se guarda."""
    return "#" in texto


def pantalla(nombre):
    anotar("pantalla", nombre=str(nombre))


def repintado(kind, segundos):
    """Lo que tarda la ventana en aplicar un evento: solo si se nota (más de 0,15 s)."""
    if segundos > 0.15:
        anotar("repintado", evento=str(kind), seg=round(segundos, 2))


_ULTIMA = {"seleccion": None}


def seleccion(r):
    """Qué recomendó LOL-E y qué hay marcado o bloqueado: identificadores de campeón y la línea, nada más. Una línea por cambio."""
    try:
        datos = {"top": [int(x[1]) for x in (r.get("top") or [])], "mine": int(r.get("mine") or 0), "bloqueado": bool(r.get("mine_locked")),
                 "linea": str(r.get("role") or ""), "cola": int((r.get("mode") or {}).get("id") or 0),
                 "bans_sugeridos": [int(x[3]) for x in (r.get("ban_ideas") or [])]}
    except (TypeError, ValueError, IndexError, KeyError):
        return
    if datos != _ULTIMA["seleccion"]:
        _ULTIMA["seleccion"] = datos
        anotar("seleccion", **datos)


def clic(pagina, ancho, alto, x, y, clase, texto=""):
    """Un clic: en qué pantalla, en qué zona de la ventana (en %) y qué clase de control. El texto solo si es el de una pestaña."""
    if ancho and alto:
        anotar("clic", pagina=str(pagina), zona=[round(100 * x / ancho), round(100 * y / alto)], control=str(clase), texto=str(texto))


def aviso(nombre, segundos):
    """Un aviso sonoro de la partida: cuál y a qué minuto de juego."""
    anotar("aviso_sonoro", nombre=str(nombre), minuto=round(int(segundos) / 60, 1))


_ULTIMA["compra"] = None
_ULTIMA["partida"] = 0.0


def compra(val):
    """Lo que enseña «Siguiente objeto»: id del objeto, si lo puedes pagar, los de «Después» y las alternativas «O también» (ids y su %/partidas). Solo si cambia."""
    try:
        _texto, iid, paga, despues, aparcados, alts = (list(val) + [None] * 6)[:6]
        datos = {"objeto": int(iid or 0), "pagable": bool(paga), "despues": [int(x[0] if isinstance(x, (list, tuple)) else x) for x in (despues or [])],
                 "aparcados": [int(x[0] if isinstance(x, (list, tuple)) else x) for x in (aparcados or [])],
                 "alternativas": [[int(a[0]), round(float(a[1]), 1), int(a[2])] for a in (alts or [])]}
    except (TypeError, ValueError, IndexError):
        return
    if datos != _ULTIMA["compra"]:
        _ULTIMA["compra"] = datos
        anotar("compra", **datos)


def partida(snap):
    """Pulso de la partida cada 30 s: minuto, tu oro, modo y marcador de los dos equipos (solo números) y los objetos que llevas (ids)."""
    if not activo() or not isinstance(snap, dict) or time.time() - _ULTIMA["partida"] < 30:
        return
    _ULTIMA["partida"] = time.time()
    try:
        yo = next((p for p in snap.get("players") or [] if p.get("me")), {})
        anotar("partida", min=round(float(snap.get("t") or 0) / 60, 1), modo=str(snap.get("mode") or ""), oro=int(snap.get("gold") or 0),
               nivel=int(yo.get("level") or 0), k=int(yo.get("k") or 0), d=int(yo.get("d") or 0), a=int(yo.get("a") or 0), cs=int(yo.get("cs") or 0),
               objetos=[int(i) for i in yo.get("items") or []],
               equipos={k: {c: int(v) for c, v in (t or {}).items()} for k, t in (snap.get("teams") or {}).items()})
    except (TypeError, ValueError):
        pass


_CLAVES_FIN = ("point", "lp", "delta", "mitig", "penal", "leaver", "afk", "reward", "loss", "win", "surrender")


def _hojas(obj, ruta="", out=None, nivel=0):
    """Claves de un JSON (hasta 4 niveles) y, de las que suenan a PL/castigo/abandono, su valor si es un número o un sí/no. Nunca textos."""
    out = {} if out is None else out
    if nivel > 4 or len(out) > 300:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            _hojas(v, f"{ruta}.{k}" if ruta else str(k), out, nivel + 1)
    elif isinstance(obj, list):
        out[ruta + "[]"] = f"lista({len(obj)})"
        for v in obj[:3]:
            _hojas(v, ruta + "[]", out, nivel + 1)
    else:
        sonado = any(c in ruta.lower() for c in _CLAVES_FIN)
        out[ruta] = obj if (sonado and isinstance(obj, (bool, int, float))) else type(obj).__name__
    return out


def sonda_fin(lcu):
    """Solo lectura, en hilo y solo con el modo observador: qué trae el cliente al acabar la partida (pantalla de fin) para saber si dice que la pérdida de PL
    se ha mitigado, quién abandonó, etc. Anota las claves y los valores numéricos de las que suenan a PL o castigo, nunca nombres."""
    if not activo():
        return

    def go():
        for ruta in ("/lol-end-of-game/v1/eog-stats-block", "/lol-end-of-game/v1/gameclient-eog-stats-block"):
            try:
                datos = lcu.get(ruta)
            except Exception:
                datos = None
            anotar("fin_partida", ruta=ruta, hojas=_hojas(datos) if datos is not None else None)
    threading.Thread(target=go, daemon=True).start()
