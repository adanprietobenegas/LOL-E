"""Lo básico que usa casi todo LOL-E y que no depende de ningún otro módulo de la app: rutas (`CACHE`, `DATA_DIR`), ajustes (`load_conf`, `save_conf`),
lectura y escritura de JSON, registros (`diag`, `log_exc`) y el nombre de un campeón. Sin Tk ni red.

Está aparte de `lol_advisor` para que los módulos de datos y de pantalla no tengan que importar el programa principal (eso creaba un ciclo de 48 módulos).
Se leen siempre como `nucleo.CACHE`, `nucleo.DD_VERSION`…, nunca con `from nucleo import CACHE`: las pruebas y `load_champions` los cambian en marcha."""
import contextlib
import json
import os
import re
import sys
import threading
import time
import urllib.error

import params
import safeio
from version import APP_VERSION

FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
# instalado: los datos de cada usuario van a su perfil; en desarrollo, junto al script
# LOLE_DATA_DIR (pruebas, herramientas, CI) aparta los datos de la app de los reales del usuario
DATA_DIR = os.environ.get("LOLE_DATA_DIR") or (os.path.join(os.environ.get("LOCALAPPDATA", HERE), "LOL-E") if FROZEN else HERE)
CACHE = os.path.join(DATA_DIR, "cache")
CONF_FILE = os.path.join(DATA_DIR, "config.json")


def ruta(*partes):
    """Ruta dentro de la carpeta de caché (siempre la vigente, aunque una prueba la haya cambiado)."""
    return os.path.join(CACHE, *partes)


@contextlib.contextmanager
def datos_en(carpeta):
    """Mientras dure el bloque, los datos de la app (ajustes y caché) viven en `carpeta`; al salir se restauran. Para pruebas y herramientas."""
    global DATA_DIR, CACHE, CONF_FILE
    antes = (DATA_DIR, CACHE, CONF_FILE)
    DATA_DIR, CACHE, CONF_FILE = carpeta, os.path.join(carpeta, "cache"), os.path.join(carpeta, "config.json")
    try:
        yield carpeta
    finally:
        DATA_DIR, CACHE, CONF_FILE = antes


# estilos de recomendacion: cuanto pesa cada factor
PRESETS = {
    "equilibrado": {"mastery": 3.0, "winrate": 4.5, "role": 3.0, "comp": 2.5, "counter": 3.0, "synergy": 1.8, "meta": 2.2},
    "comodo": {"mastery": 4.5, "winrate": 5.5, "role": 3.0, "comp": 1.2, "counter": 1.5, "synergy": 0.8, "meta": 1.0},
    "adaptativo": {"mastery": 2.0, "winrate": 3.5, "role": 3.0, "comp": 4.0, "counter": 4.5, "synergy": 2.6, "meta": 2.6},
}


PRESET_INFO = {
    "equilibrado": ("Equilibrado", "Mezcla lo que dominas con lo que necesita tu equipo."),
    "comodo": ("Cómodo", "Prioriza tus campeones con más maestría y victorias."),
    "adaptativo": ("Adaptativo", "Prioriza lo que necesita la composición y los enfrentamientos."),
    "personalizado": ("Personalizado", "Tus propios pesos, ajustados en «Datos»."),
}


DEFAULT_CONF = {
    "lol_path": "",          # carpeta de LoL si no esta en la ruta normal
    "top_n": 5,
    "ban_n": 3,
    "poll_seconds": 1.0,
    "tema_oferta": "no",     # oferta del tema nuevo: «pendiente» (aspecto de fábrica al actualizar), «respondida» o «no» (ver ui_aspecto)
    "tema_oferta_vista": 0,  # veces que se ha enseñado la oferta
    "aspecto_visto": False,  # ¿ya se abrió el botón ◐ de la cabecera? (hasta entonces va en color de acento)
    "tour_pending": False,   # instalación nueva: la tarjeta del recorrido guiado sigue hasta que el usuario conteste
    "stats_asked": 0,       # veces que se ha enseñado la ventana de permiso (stats.should_ask)
    "stats_ask_t": 0,       # cuándo fue la última (segundos)
    "stats_optin": None,     # cuenta anónima de instalaciones (stats.py): None = aún no se ha preguntado, True/False = lo que dijo el usuario
    "stats_id": "",          # número aleatorio de esta instalación (solo existe si dijo que sí)
    "stats_last": 0,         # cuándo fue el último aviso
    "admin_token": "",       # solo para quien mantiene LOL-E: clave del panel de uso (se escribe a mano en config.json)
    "beep": True,            # aviso sonoro cuando es tu turno
    "sound": "Doble tono",
    "volume": 0.7,           # 0 a 1
    "phase_sounds": {},      # sonido de cada fase de la selección: {fase: {"sound": ..., "file": ...}}
    "preset": "equilibrado",
    "folds": {},             # qué secciones plegables están abiertas
    "notes_seen": "",        # última versión cuyas novedades ya se mostraron al abrir
    "auto_itemset": False,   # enviar sola la build al cliente (conjunto de objetos) al elegir campeón
    "auto_runes": False,     # enviar solas las runas al bloquear campeón (si no, solo con el botón)
    "win_geo": "",           # tamaño y posición de la ventana la última vez (para abrirla en el mismo monitor)
    "rec_view": "carrusel",  # carrusel | lista | listas
    "list_n": 20,            # cuántos campeones por lista en la vista «Listas»
    "meta_enabled": True,    # meta del parche (Lolalytics)
    "matchups_enabled": True,  # enfrentamientos globales (Lolalytics)
    "custom_weights": {},    # pesos propios (estilo «personalizado»)
    "params": {},            # umbrales propios (ver params.py)
    "auto_update": True,     # buscar actualizaciones al abrir y cada pocas horas (si hay update_url)
    "color_theme": "Predeterminado",   # tema de color (ver temas.py)
    "style": "Plano",                  # estilo de las tarjetas: Plano, Brutal o Cristal
    "auto_install": True,   # instalar solas las versiones nuevas (sin pulsar nada), nunca durante una cola, selección o partida
    "update_url": "https://github.com/adanprietobenegas/LOL-E/releases/latest/download/latest.json",        # direccion del archivo latest.json
    "tab": "asesor",
    "start_tab": "ultima",   # ultima | asesor | enfrentamiento | repertorio | historial | datos
    "animations": True,
    "uso_local": True,       # cuenta en este PC el tiempo en cada pantalla (uso.json); nunca se envía
    "pistas": True,          # pista pequeña la primera vez que aparece cada elemento con tus datos (pistas_vistas guarda cuáles)
    "objective_alert": True,   # suena un aviso a 30 s de que salga el Barón, el dragón, el Heraldo o las larvas (con los avisos sonoros activados)
    "buy_alert": True,       # suena un aviso suave al poder pagar el siguiente objeto de tu build (con los avisos sonoros activados)
    "done_alert": True,      # suena un aviso al completar un objeto (con los avisos sonoros activados)
    "alert_baron": True, "alert_drake": True, "alert_grubs": True, "alert_herald": True,   # cada objetivo se silencia por separado (sustituyen a objective_alert, que solo queda para migrar)
    "live_enabled": True,    # durante la partida: marcador, objetos y estado de los 10 jugadores (API local del juego)
    "filters": {"orden": "Afinidad", "clase": "Todas", "mi_rol": True, "mios": False, "meta": False},
    # lo que la propia app apunta (no son ajustes del usuario); declarados para que se vea qué guarda config.json
    "parche_visto": "",      # último parche cuyas novedades se enseñaron (vacío: aún ninguno)
    "pistas_vistas": [],     # pistas que ya se han mostrado
    "recent_rivals": [],     # últimos rivales mirados en «Enfrentamiento»
    "ajustes_abiertos": {},  # secciones desplegadas en Ajustes (vacío: las de fábrica)
    "rand_opts": {},         # opciones del campeón aleatorio
    "prior15": False,        # migración antigua (la sustituye conf_v); se conserva para no repetirla en ajustes ya migrados
    "conf_v": 0,             # versión de la forma de config.json (ver CONF_MIGRATIONS)
    "flash_key": None,       # tecla de Destello que se detectó al enviar hechizos
    "opgg_enabled": True,    # actualiza tus stats de temporada y matchups desde op.gg
    "opgg_auto": True,       # toma tu Riot ID y region del cliente de LoL
    "topmost_mode": "seleccion",
    "tour_offered": False,   # ya se ofreció el recorrido guiado al instalar (o se descartó)
    "rail_mode": "auto",   # barra lateral: «auto» (nombres si la ventana es ancha), «nombres» o «iconos»
    "opgg_region": "",
    "opgg_name": "",
    "opgg_tag": "",
    "opgg_update_hours": 24,  # se actualiza si han pasado estas horas...
    "opgg_update_games": 5,   # ...o si has jugado estas partidas nuevas (lo que ocurra antes)
    "theme": "dark",         # dark | light | system
    "accent": "Dorado",
    "scale": 1.0,
    "topmost": True,
    "compact": False,
    "show_teams": True,
    "show_bans": True,
}


def _conf_prior15(saved):
    """0 -> 1: el valor de fábrica del prior de winrate era 4 y quedaba guardado; el nuevo (15, calibrado) solo llega si no lo cambiaste tú a otro."""
    p = saved.get("params")
    if not saved.get("prior15") and isinstance(p, dict) and p.get("winrate_prior") == 4:
        saved["params"] = {k: v for k, v in p.items() if k != "winrate_prior"}
    saved["prior15"] = True


# CONF_MIGRATIONS[n] lleva un config.json de la versión n a la n+1 (reciben lo guardado, antes de mezclarlo con los valores de fábrica)
def _conf_tema_nuevo(saved):
    """Solo a quien tiene a la vez el tema, el acento y el estilo de fábrica se le ofrece el tema nuevo; quien ya había elegido algo lo conserva y no se le pregunta."""
    if not saved:
        return
    intacto = saved.get("color_theme", "Predeterminado") == "Predeterminado" and saved.get("accent", "Dorado") == "Dorado" and saved.get("style", "Plano") == "Plano"
    saved["tema_oferta"] = "pendiente" if intacto else "no"


def _conf_avisos_por_objetivo(saved):
    """Quien tenía apagado el aviso de objetivos (los cuatro juntos) los conserva apagados, ahora uno a uno."""
    if saved.get("objective_alert") is False:
        for k in ("alert_baron", "alert_drake", "alert_grubs", "alert_herald"):
            saved[k] = False


CONF_MIGRATIONS = {0: _conf_prior15, 1: _conf_tema_nuevo, 2: _conf_avisos_por_objetivo}
CONF_VERSION = 3
TEMA_PRINCIPAL = "Escarcha"   # el tema de color de una instalación nueva (y el que se ofrece al actualizar); los demás se eligen con el botón ◐


def migrate_conf(saved):
    """Aplica a lo leído de config.json las migraciones pendientes. Un archivo de una versión más nueva no se toca."""
    v = saved.get("conf_v") if isinstance(saved.get("conf_v"), int) else 0
    for n in range(v, CONF_VERSION):
        CONF_MIGRATIONS[n](saved)
    if v < CONF_VERSION:
        saved["conf_v"] = CONF_VERSION
    return saved


def load_conf():
    conf = dict(DEFAULT_CONF)
    saved, _st = safeio.read(CONF_FILE)   # dañado: se aparta como config.json.corrupt-FECHA y se arranca con los valores de fábrica sin pisarlo
    for _ in range(4):
        if _st != "unreadable":
            break
        time.sleep(0.25)   # un antivirus o OneDrive lo tienen bloqueado un instante: se reintenta antes de arrancar con los valores de fábrica
        saved, _st = safeio.read(CONF_FILE)
    conf["_conf_ro"] = _st == "unreadable"   # si sigue bloqueado, no se guarda encima hasta poder leerlo (los ajustes del usuario no se pierden)
    conf.update(migrate_conf(dict(saved)))
    if _st in ("missing", "unreadable"):
        conf["tema_oferta"] = "no"   # sin ajustes guardados (instalación nueva o archivo ilegible) no hay nada que ofrecer
    if not str(conf.get("update_url") or "").strip():
        # Las primeras versiones guardaban esta dirección vacía (aún no había dónde actualizarse) y ese vacío tapaba para
        # siempre la dirección de fábrica: la app no volvía a buscar versiones. Para no actualizarse está el interruptor.
        conf["update_url"] = DEFAULT_CONF["update_url"]
    dic = lambda v: v if isinstance(v, dict) else {}   # un config.json editado a mano con una lista o un número no debe impedir abrir la app
    conf["filters"] = {**DEFAULT_CONF["filters"], **dic(conf.get("filters"))}
    conf["params"] = {**params.DEFAULT_PARAMS, **dic(conf.get("params"))}
    base = PRESETS["equilibrado"]
    conf["weights"] = {**base, **(conf.get("custom_weights") or {})} if conf["preset"] == "personalizado" \
        else dict(PRESETS.get(conf["preset"], base))
    if not os.path.exists(CONF_FILE):
        if _st == "missing":
            conf["tour_pending"] = True   # instalación nueva: la oferta del recorrido se queda hasta que la conteste
            conf["notes_seen"] = APP_VERSION   # y no se le enseñan las novedades de una versión que nunca tuvo (saltaban encima de la oferta del recorrido)
            conf["color_theme"], conf["accent"] = TEMA_PRINCIPAL, "Tema"   # y arranca con el tema principal nuevo
        save_conf(conf)
    return conf


def save_conf(conf):
    if conf.get("_conf_ro"):
        saved, st = safeio.read(CONF_FILE)
        if st == "unreadable":
            return   # el archivo de ajustes sigue bloqueado: guardar ahora pisaría los ajustes del usuario con los de fábrica
        conf.update({k: v for k, v in saved.items() if k not in conf or conf[k] == DEFAULT_CONF.get(k)})
        conf["_conf_ro"] = False
    os.makedirs(DATA_DIR, exist_ok=True)
    data = {k: v for k, v in conf.items() if k != "weights" and not k.startswith("_")}
    safeio.write(CONF_FILE, data, indent=2, daily_backup=True)


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, data):
    """Escribe en un archivo temporal y lo cambia de sitio al terminar: un corte de luz no deja el archivo a medias."""
    safeio.write(path, data)


DD_VERSION = ""  # versión de Data Dragon de los datos e iconos que se usan (la de tu juego, si el cliente la ha dicho)

# ---------- El parche: el que juegas no siempre es el último publicado ----------
# Riot publica los datos de un parche antes de que llegue a todos los servidores. Numeración interna («16.23»), la de Data Dragon y Lolalytics.
PARCHE_CLIENTE = ""   # el del juego instalado, según el cliente; vacío si aún no se sabe
VERSIONES_DD = []     # versiones publicadas por Riot, de la más nueva a la más antigua


def corto(v):
    """«16.23.8418428+branch…» -> «16.23»; vacío si no se entiende."""
    m = re.match(r"\s*(\d+)\.(\d+)", str(v or ""))
    return f"{int(m.group(1))}.{int(m.group(2))}" if m else ""


def orden(v):
    """Para comparar parches como números (16.9 va antes que 16.10); () si no se entiende."""
    return tuple(int(x) for x in corto(v).split(".")) if corto(v) else ()


def publico(v):
    """«16.23» (numeración del juego) -> «26.23» (la de las notas y las webs); vacío si no se entiende."""
    o = orden(v)
    return f"{o[0] + 10}.{o[1]}" if o else ""


def parche_juego():
    """El parche que se está jugando: el del cliente y, si aún no se sabe, el de los datos."""
    return PARCHE_CLIENTE or corto(DD_VERSION)


def parche_publicado():
    return corto(VERSIONES_DD[0]) if VERSIONES_DD else corto(DD_VERSION)


def juego_atrasado():
    """¿Hay un parche publicado que tu juego aún no tiene?"""
    return bool(PARCHE_CLIENTE) and orden(PARCHE_CLIENTE) < orden(parche_publicado())


def parche_anterior(v):
    """El parche de antes de `v` (27.1 -> 26.24, que no se saca restando); vacío si no se sabe."""
    o = orden(v)
    if not o:
        return ""
    for x in VERSIONES_DD:
        if orden(x) and orden(x) < o:
            return corto(x)
    return f"{o[0]}.{o[1] - 1}" if o[1] > 1 else ""


def parche_pedido():
    """El parche que hay que pedir expresamente a las webs: el tuyo si vas por detrás del publicado; vacío = el que ellas den por defecto."""
    return PARCHE_CLIENTE if juego_atrasado() else ""


# ---------- Registro de diagnóstico ----------
_DIAG = {"queues": set(), "last": ""}
_LOG_LOCK = threading.RLock()


def diag(msg):
    """Una línea con fecha en cache/diag.log: qué fue pasando (conexión, cuenta, fases, lecturas). Sin nombres de jugador;
    las cuentas, solo por los 8 primeros caracteres de su identificador. Se parte al llegar a ~400 KB (queda diag.log.1)."""
    try:
        with _LOG_LOCK:   # varios hilos anotan a la vez: sin candado, la rotación se pisaba y se perdían líneas
            if msg == _DIAG["last"]:
                return
            _DIAG["last"] = msg
            os.makedirs(CACHE, exist_ok=True)
            path = os.path.join(CACHE, "diag.log")
            if os.path.exists(path) and os.path.getsize(path) > 400_000:
                os.replace(path, path + ".1")
            with open(path, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  " + str(msg) + chr(10))
    except OSError:
        pass


_NATIVO = {"f": None}


def empezar_sesion():
    """Al arrancar la app: deja rastro de las caídas que Python no puede capturar (fallo.nativo.log) y avisa en el registro si la vez anterior no se cerró
    normalmente (apagón, instalación de una versión nueva o fallo)."""
    try:
        import faulthandler
        os.makedirs(CACHE, exist_ok=True)
        marca = ruta("ejecutando.lock")
        if os.path.exists(marca):
            with open(marca, encoding="utf-8", errors="replace") as f:
                diag(f"La vez anterior ({f.read().strip() or '?'}) LOL-E no se cerró normalmente (apagado, actualización o fallo)")
        with open(marca, "w", encoding="utf-8") as f:
            f.write(f"{APP_VERSION}, {time.strftime('%Y-%m-%d %H:%M:%S')}")
        nativo = ruta("fallo_nativo.log")
        if os.path.exists(nativo) and os.path.getsize(nativo) > 200_000:
            os.replace(nativo, nativo + ".1")
        _NATIVO["f"] = open(nativo, "a", encoding="utf-8")
        faulthandler.enable(file=_NATIVO["f"], all_threads=True)
    except Exception:
        pass   # el diagnóstico nunca impide arrancar


def terminar_sesion():
    """Cierre normal: quita la marca."""
    try:
        os.remove(ruta("ejecutando.lock"))
    except OSError:
        pass


def soft_fail(where):
    """Para llamar dentro de un `except`: una lectura opcional ha fallado y la app sigue, pero deja rastro (antes eran
    `except: pass`). Si el cliente no respondió, una línea en el registro de diagnóstico; si es un fallo del programa, la
    traza completa en el registro de errores."""
    e = sys.exc_info()[1]
    if isinstance(e, (urllib.error.URLError, ConnectionError, OSError)):
        diag(f"{where}: el cliente no respondió ({type(e).__name__})")
    else:
        log_exc(where)


def name(cid, champs):
    return champs[cid]["name"] if cid in champs else "-"


_LOGGED = {}


def log_error(text):
    """Añade una línea al registro de errores (cache/error.log). Se recorta solo cuando pasa de ~400 KB."""
    try:
        with _LOG_LOCK:
            os.makedirs(CACHE, exist_ok=True)
            path = os.path.join(CACHE, "error.log")
            if os.path.exists(path) and os.path.getsize(path) > 400_000:
                with open(path, encoding="utf-8", errors="replace") as f:
                    tail = f.read()[-100_000:]
                with open(path, "w", encoding="utf-8") as f:
                    f.write(tail)
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  v{APP_VERSION}  {text}\n")
    except Exception:
        pass


def log_exc(where, exc_info=None):
    """Registra una excepción con su traza; el mismo fallo no se repite más de una vez por minuto."""
    import traceback
    try:
        t, v, tb = exc_info or sys.exc_info()
        body = "".join(traceback.format_exception(t, v, tb, limit=8)).strip()
        key = f"{where}|{type(v).__name__}|{v}"
        if time.time() - _LOGGED.get(key, 0) < 60:
            return
        _LOGGED[key] = time.time()
        log_error(f"{where}\n{body}")
    except Exception:
        pass


_SAID = set()


def diag_once(msg):
    """Como diag(), pero cada frase una sola vez por ejecución: para lo que se llama en cada repintado."""
    if msg not in _SAID:
        _SAID.add(msg)
        diag(msg)


# Claves con las que el cliente de LoL (y su API en vivo) identifican a una persona. Lo que se guarda solo para depurar
# no las necesita: se vacían antes de escribir (ver scrub).
IDENTITY_KEYS = {"puuid", "gameName", "tagLine", "summonerName", "summonerInternalName", "summonerId", "accountId",
                 "obfuscatedPuuid", "obfuscatedSummonerId", "riotId", "riotIdGameName", "riotIdTagLine", "displayName"}


def scrub(obj):
    """Copia de `obj` (diccionarios y listas anidados) con vacíos los valores de las claves que identifican a alguien."""
    if isinstance(obj, dict):
        return {k: ("" if k in IDENTITY_KEYS else scrub(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v) for v in obj]
    return obj
