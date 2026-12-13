"""LOL-E: asesor de selección de campeón. Sin claves ni cuentas: solo necesita el cliente de LoL abierto."""
import json, os, re, shutil, ssl, subprocess, threading, time
import urllib.parse, urllib.request, urllib.error

import history
import matchups
import danio
import nucleo
import asesor
import cliente_lcu
import meta as metamod
import params
import players
import safeio
import sounds
import trends
from sounds import SOUNDS, PHASES, NONE, FILE, phase_cfg, play_file, synth_wav, play_alert, play_phase, beep  # noqa: F401  (los usa la ventana)

from version import APP_NAME, APP_VERSION   # la versión se cambia en version.py
sounds.CACHE_DIR = nucleo.CACHE

TIERS_ES = {"IRON": "Hierro", "BRONZE": "Bronce", "SILVER": "Plata", "GOLD": "Oro", "PLATINUM": "Platino",
            "EMERALD": "Esmeralda", "DIAMOND": "Diamante", "MASTER": "Maestro", "GRANDMASTER": "Gran Maestro",
            "CHALLENGER": "Aspirante"}


def install_certs():
    """Todas las peticiones de LOL-E a internet verifican con el almacén de Windows MÁS los certificados raíz de `certifi`.
    Windows rellena sus raíces bajo demanda y Python no puede forzarlo: en un PC al que aún no le había llegado la de un servidor
    (visto con op.gg) la petición fallaba con CERTIFICATE_VERIFY_FAILED sin que el usuario pudiera hacer nada. Si `certifi` no
    está, no pasa nada: sigue valiendo el almacén de Windows. Devuelve True si se aplicó. (El cliente de LoL tiene su propio
    contexto, CTX, sin verificar y solo para 127.0.0.1; esto no lo toca.)"""
    try:
        import certifi
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cafile=certifi.where())
        ssl._create_default_https_context = lambda *a, **k: ctx
        return True
    except Exception as e:
        nucleo.diag(f"Certificados raíz adicionales no disponibles ({type(e).__name__}): se usa solo el almacén de Windows")
        return False


# ---------- Datos de campeones (Data Dragon + Meraki, cacheados) ----------
def http_json(url, timeout=15):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def load_meraki():
    """Posiciones reales y tipo de dano por campeon. Descarga 13MB, guarda solo lo util y refresca cada 7 dias."""
    path = nucleo.ruta("meraki.json")
    saved = nucleo.read_json(path, None)
    if saved and time.time() - saved["ts"] < 7 * 86400:
        return saved["data"]
    if saved and saved.get("data"):   # caducado pero válido: la ventana no espera a 13 MB; se refresca en segundo plano para el próximo arranque
        threading.Thread(target=_fetch_meraki, args=(path,), daemon=True).start()
        return saved["data"]
    return _fetch_meraki(path)


def _fetch_meraki(path):
    try:
        raw = http_json("https://cdn.merakianalytics.com/riot/lol/resources/latest/en-US/champions.json", 120)
        data = {str(c["id"]): {"pos": c.get("positions", []), "dmg": c.get("adaptiveType", ""),
                               "attr": c.get("attributeRatings") or {}} for c in raw.values()}
        nucleo.write_json(path, {"ts": time.time(), "data": data})
        return data
    except Exception:
        saved = nucleo.read_json(path, None)
        return saved["data"] if saved else {}


class Campeones(dict):
    """Los campeones por su id. Uno que aún no se conoce (recién salido, sin datos publicados todavía) se lee como «Campeón nuevo», sin romper la pantalla
    que lo use; `cid in champs` sigue diciendo que no está."""

    def __missing__(self, cid):
        return {"name": "Campeón nuevo", "icon": "", "tags": [], "info": {"attack": 0, "magic": 0, "defense": 0, "difficulty": 0}}


def _versiones(lista):
    return [v for v in lista or [] if nucleo.corto(v)][:60]   # (la lista de Riot acaba en entradas antiguas «lolpatch_7.20»)


def faltan_datos_del_parche():
    """¿Tu juego va por un parche del que Riot aún no había publicado datos (o LOL-E no los ha visto)?"""
    p = nucleo.PARCHE_CLIENTE
    return bool(p) and not any(nucleo.corto(v) == p for v in nucleo.VERSIONES_DD)


def ajustar_parche(version_cliente, champs):
    """Pone los datos del juego al día con el parche instalado (lo dice el cliente). True si algo cambió y hay que releer objetos, runas y pantallas.
    Dos casos: Riot ha publicado un parche que tu servidor aún no tiene (se usa el tuyo, no el último) y LOL-E llevaba abierto desde antes de que el
    juego se actualizara (campeones y objetos nuevos sin reiniciar)."""
    parche = nucleo.corto(version_cliente)
    if not parche:
        return False
    antes = (nucleo.PARCHE_CLIENTE, nucleo.DD_VERSION)
    nuevos = False
    nucleo.PARCHE_CLIENTE = parche
    if faltan_datos_del_parche():
        try:
            frescos = load_champions()
            nuevos = bool(set(frescos) - set(champs))
            champs.update(frescos)   # en sitio: este diccionario lo comparten el motor y la ventana
        except (Exception, SystemExit):
            nucleo.soft_fail("Actualizar los datos del parche nuevo")
    propia = next((v for v in nucleo.VERSIONES_DD if nucleo.corto(v) == parche), None)
    if propia or nucleo.VERSIONES_DD:
        nucleo.DD_VERSION = propia or nucleo.VERSIONES_DD[0]
    return nuevos or (nucleo.PARCHE_CLIENTE, nucleo.DD_VERSION) != antes


def error_legible(e):
    """El motivo de un fallo de descarga para el usuario: sin conexión dice eso, no «<urlopen error [Errno 11001] getaddrinfo failed>»."""
    if isinstance(e, (urllib.error.URLError, TimeoutError, ConnectionError)) or (isinstance(e, OSError) and not str(e).strip().startswith(("Lolalytics", "No hay"))):
        return "no hay conexión con la fuente del meta (se reintentará)"
    return str(e)


def load_champions():
    os.makedirs(nucleo.CACHE, exist_ok=True)
    path = nucleo.ruta("champions.json")
    saved = nucleo.read_json(path, None)
    champs = None
    try:
        lista = http_json("https://ddragon.leagueoflegends.com/api/versions.json", 4 if saved else 15)   # con datos guardados no se hace esperar
        ver = lista[0]
        nucleo.DD_VERSION = ver
        nucleo.VERSIONES_DD = _versiones(lista)
        if saved and saved["version"] == ver and "icon" in next(iter(saved["champs"].values())):
            champs = {int(k): v for k, v in saved["champs"].items()}
        else:
            try:
                data = http_json(f"https://ddragon.leagueoflegends.com/cdn/{ver}/data/en_US/champion.json")["data"]
            except Exception:   # Riot publica la versión antes que sus ficheros: con la recién salida sin subir, vale la anterior
                if len(lista) < 2:
                    raise
                ver = lista[1]
                nucleo.DD_VERSION = ver
                data = http_json(f"https://ddragon.leagueoflegends.com/cdn/{ver}/data/en_US/champion.json")["data"]
            champs = {int(c["key"]): {"name": c["name"], "icon": c["id"], "tags": c["tags"], "info": c["info"]}
                      for c in data.values()}
            nucleo.write_json(path, {"version": ver, "versions": nucleo.VERSIONES_DD, "champs": champs})
    except Exception as e:
        if saved:  # sin internet: usar cache vieja
            nucleo.DD_VERSION = saved["version"]
            nucleo.VERSIONES_DD = _versiones(saved.get("versions") or [saved["version"]])
            champs = {int(k): v for k, v in saved["champs"].items()}
        else:
            raise SystemExit(f"No he podido descargar los datos de los campeones: {error_legible(e)}")
    meraki = load_meraki()
    for cid, c in champs.items():
        c.update(meraki.get(str(cid), {}))
    danio.aplicar(champs)   # el daño medido manda sobre la estadística adaptativa de Meraki
    return Campeones(champs)


def find_opponent(me, detail):
    """Campeon rival en tu misma linea, a partir del detalle de la partida."""
    if not detail:
        return 0
    parts = detail.get("participants", [])
    mias = history.team_roles([q for q in parts if q.get("teamId") == me.get("teamId")])
    mine = mias.get(me.get("participantId")) or history.role_of(me)
    if not mine:
        return 0
    rival = [q for q in parts if q.get("teamId") != me.get("teamId")]
    rr = history.team_roles(rival)
    cand = [q for q in rival if rr.get(q.get("participantId")) == mine]
    return cand[0]["championId"] if len(cand) == 1 else 0   # con dos candidatos no se adivina cuál es


def load_season_seed(champs):
    """Resultados de tu temporada (sacados de op.gg) por campeon: mas muestra que lo que guarda el cliente."""
    key = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    ids = {key(c["name"]): cid for cid, c in champs.items()}
    out = {}
    for n, v in nucleo.read_json(os.path.join(nucleo.DATA_DIR, "season_seed.json"), {}).items():
        if key(n) in ids and isinstance(v, list):
            out[ids[key(n)]] = [v[0] + v[1], v[0]]  # [partidas, victorias]
    return out


def opgg_path(conf):
    who = re.sub(r"\W+", "_", f"{conf.get('opgg_region')}_{conf.get('opgg_name')}_{conf.get('opgg_tag')}")
    return nucleo.ruta(f"opgg_{who}.json")


def detect_account(lcu, conf):
    """Lee del cliente tu Riot ID y tu region, para que op.gg funcione sin configurar nada."""
    if not conf.get("opgg_auto", True):
        return
    try:
        acct = lcu.get("/lol-summoner/v1/current-summoner") or {}
        reg = lcu.get("/riotclient/region-locale") or {}
        if acct.get("gameName") and acct.get("tagLine"):
            conf["opgg_name"], conf["opgg_tag"] = acct["gameName"], acct["tagLine"]
        if reg.get("webRegion") or reg.get("region"):
            conf["opgg_region"] = (reg.get("webRegion") or reg["region"]).lower()
    except Exception:
        nucleo.soft_fail("Detectar tu cuenta para op.gg")


def load_season(champs, conf=None):
    """Stats de temporada y matchups: cache de op.gg si existe, si no el volcado manual season_seed.json."""
    saved = nucleo.read_json(opgg_path(conf), None) if conf and conf.get("opgg_name") else None
    if saved:
        prev = saved.get("prev") or {}   # temporada anterior, de referencia mientras la nueva tiene pocas partidas
        sumar = lambda a, b: {k: [x + y for x, y in zip(a.get(k, [0, 0]), b.get(k, [0, 0]))] for k in {*a, *b}}
        return {"champs": {int(k): v for k, v in sumar(saved["champs"], prev.get("champs", {})).items()},
                "matchups": {tuple(map(int, k.split(":"))): v for k, v in sumar(saved["matchups"], prev.get("matchups", {})).items()}, "ladder": saved.get("ladder")}
    return {"champs": load_season_seed(champs), "matchups": {}}


def refresh_owned(lcu, P):
    """Pone al día maestrías y campeones en propiedad (dos lecturas rápidas) sin releer el historial."""
    try:
        for m in lcu.get("/lol-champion-mastery/v1/local-player/champion-mastery") or []:
            P["mastery"][m["championId"]] = m["championPoints"]
        owned = {c["id"] for c in lcu.get("/lol-champions/v1/owned-champions-minimal") or []}
        if owned:
            try:   # la rotación gratuita no sale como «en propiedad», pero sí es elegible: se suma lo que el cliente dice que puedes elegir
                owned |= {int(x) for x in lcu.get("/lol-champ-select/v1/pickable-champion-ids") or [] if isinstance(x, int)}
            except Exception:
                pass
            P["owned"] = owned
    except (urllib.error.URLError, ConnectionError, OSError):
        raise
    except Exception:
        nucleo.soft_fail("Actualizar maestrías y campeones")


def fetch_opgg(conf, suffix="/champions"):
    """Descarga la pagina de campeones (`suffix` vacío: el perfil principal, que trae las fotos diarias de tu rango). Va por PowerShell porque Python rechaza la cadena de certificados de op.gg
    y no quiero desactivar la verificacion SSL."""
    who = urllib.parse.quote(f"{conf['opgg_name']}-{conf['opgg_tag']}")
    url = f"https://op.gg/lol/summoners/{conf['opgg_region']}/{who}{suffix}"
    out = nucleo.ruta("opgg.html")
    os.makedirs(nucleo.CACHE, exist_ok=True)
    ps = ("Invoke-WebRequest -UseBasicParsing -TimeoutSec 40 -Headers @{'User-Agent'='Mozilla/5.0';"
          f"'Accept-Language'='en'}} -Uri '{url}' -OutFile '{cliente_lcu.ps_quote(out)}'").replace("}}", "}")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps], check=True, timeout=90,
                   capture_output=True, **{k: v for k, v in cliente_lcu.quiet().items() if k != "stdin"})
    with open(out, encoding="utf-8", errors="replace") as f:
        return f.read()


def parse_lp_histories(html):
    """Fotos diarias de tu rango del perfil de op.gg (`lpHistories`: solo las últimas jornadas): [{created_at, tier_info: {lp, tier, label}}] o []."""
    text = html.replace('\\"', '"')
    i = text.find('"lpHistories":[')
    if i < 0:
        return []
    try:
        d, _ = json.JSONDecoder().raw_decode(text, i + len('"lpHistories":'))
    except ValueError:
        return []
    return d if isinstance(d, list) else []


def snaps_path(conf):
    """Fotos diarias de rango de ESTE perfil de op.gg (antes un solo archivo mezclaba las de varios perfiles). La primera vez hereda las del archivo único anterior."""
    who = re.sub(r"\W+", "_", f"{conf.get('opgg_region')}_{conf.get('opgg_name')}_{conf.get('opgg_tag')}")
    p, old = nucleo.ruta(f"opgg_lp_{who}.json"), nucleo.ruta("opgg_lp.json")
    if not os.path.exists(p) and os.path.exists(old) and conf.get("opgg_name"):
        try:
            shutil.copy2(old, p)
        except OSError:
            pass
    return p


def save_lp_snapshots(conf):
    """Lee el perfil de op.gg y suma sus fotos diarias de rango a `opgg_lp.json`: la historia crece sola. Devuelve las nuevas (0 si no hay)."""
    import lpseries
    snaps = lpseries.parse_snapshots(parse_lp_histories(fetch_opgg(conf, "")))
    return lpseries.save_snapshots(snaps_path(conf), snaps) if snaps else 0


def parse_ladder(html):
    """Puesto en la clasificación clasificatoria de tu servidor: {rank, top} (op.gg: «Ladder Rank 1,136,003 (30.9% of top)»)."""
    m = re.search(r'Ladder Rank <span[^>]*>([\d,]+)</span> \(([\d.]+)% of top\)', html)
    if not m:
        return None
    return {"rank": int(m.group(1).replace(",", "")), "top": float(m.group(2))}


def parse_opgg(html):
    """Saca de los datos embebidos en la pagina: [partidas, victorias] por campeon y por (campeon, rival)."""
    text = html.replace('\\"', '"')
    dec = json.JSONDecoder()
    champs, matchups = {}, {}
    for m in re.finditer(r'\{"id":(\d+),"play":\d+,"win":\d+,"lose":\d+,', text):
        cid = int(m.group(1))
        try:
            obj, _ = dec.raw_decode(text, m.start())
        except ValueError:
            continue
        if "match_up_stats" not in obj:
            continue
        if str(cid) in champs:  # un campeon repetido = empieza otro conjunto de datos (otro modo/temporada): parar
            break
        champs[str(cid)] = [obj["play"], obj["win"]]
        for mu in obj["match_up_stats"]:
            matchups[f"{cid}:{mu['id']}"] = [mu["play"], mu["win"]]
    return champs, matchups


_opgg_last_try = 0.0


OPGG_MSG = ""  # ultimo resultado, para mostrarlo en pantalla


def rank_snapshot(lcu):
    """{solo, flex, prem} con tu rango ahora mismo, o None si el cliente no lo da. Es lo que se compara al acabar la partida para saber los PL ganados o perdidos."""
    try:
        qm = (lcu.get("/lol-ranked/v1/current-ranked-stats") or {}).get("queueMap") or {}
        out = {"solo": players.rank_info(qm.get("RANKED_SOLO_5x5")), "flex": players.rank_info(qm.get("RANKED_FLEX_SR")),
               "prem": players.rank_info(qm.get("RANKED_PREMADE_5x5"))}
        return out if any(out.values()) else None
    except (urllib.error.URLError, ConnectionError, OSError):
        return None
    except Exception:
        nucleo.soft_fail("Leer tu rango antes de la partida")
        return None


def rotulos_de_rango(P):
    """Las dos líneas de tu rango en la pantalla de inicio, a partir de tu perfil."""
    solo = (P.get("profile") or {}).get("solo")
    if solo:
        P["rank"] = f"{solo['tier']}{' ' + solo['div'] if solo['div'] else ''} · {solo['lp']} PL"
        P["record"] = f"{solo['w']}V · {solo['l']}D" + (f" · {solo['wr']:.0%}" if solo["w"] + solo["l"] else "")


def refrescar_rango(lcu, P):
    """Pone al día tu rango sin releer lo demás."""
    ahora = rank_snapshot(lcu)
    if ahora:
        P.setdefault("profile", {}).update(ahora)
        rotulos_de_rango(P)


def temporada_anterior(guardado, nuevos):
    """La temporada que hay que conservar de referencia, o None. Dentro de una temporada las partidas solo suman: si de golpe hay menos de la mitad que las
    guardadas, ha empezado otra (y sin esto se perdería todo lo de la anterior). Se suelta cuando la nueva llega a la mitad de aquella."""
    total = lambda d: sum(v[0] for v in d.values())
    prev = guardado.get("prev")
    if not prev and nuevos and total(nuevos) < total(guardado.get("champs", {})) * 0.5:
        prev = {"champs": guardado["champs"], "matchups": guardado.get("matchups", {})}
    return prev if prev and total(nuevos) < total(prev["champs"]) * 0.5 else None


def maybe_update_opgg(conf, champs, P, force=False):
    """Devuelve datos de temporada nuevos si tocaba actualizar (por horas o por partidas nuevas)."""
    global _opgg_last_try, OPGG_MSG
    if not conf["opgg_name"] or not (conf["opgg_enabled"] or force):
        return None
    if not force and time.time() - _opgg_last_try < 3600:
        return None
    path = opgg_path(conf)
    meta = nucleo.read_json(path, {})
    age_h = (time.time() - meta.get("ts", 0)) / 3600
    new_games = P["games"] - meta.get("games", P["games"])
    if not force and meta and age_h < conf["opgg_update_hours"] and new_games < conf["opgg_update_games"]:
        return None
    _opgg_last_try = time.time()
    try:
        try:
            html = fetch_opgg(conf)
        except Exception:  # un corte momentáneo: se reintenta una vez antes de rendirse
            time.sleep(4)
            html = fetch_opgg(conf)
        c, m = parse_opgg(html)
        prev = temporada_anterior(meta, c)
        if not c or (len(c) < 5 and not prev):
            raise ValueError("la pagina no trajo datos (perfil no encontrado o web cambiada)")
        # si la página ya no trae el puesto (formato cambiado), se conserva el último conocido en vez de borrarlo
        nucleo.write_json(path, {"ts": time.time(), "games": P["games"], "champs": c, "matchups": m, "ladder": parse_ladder(html) or meta.get("ladder"), "prev": prev})
        try:
            n = save_lp_snapshots(conf)
            if n:
                nucleo.diag(f"Fotos diarias de tu rango de op.gg: {n} nuevas guardadas")
        except Exception:
            nucleo.soft_fail("Fotos diarias de tu rango de op.gg")
        OPGG_MSG = f"op.gg actualizado: {len(c)} campeones y {len(m)} enfrentamientos" + (" (temporada nueva: de referencia, también la anterior)" if prev else "")
        return load_season(champs, conf)
    except Exception as e:
        OPGG_MSG = "op.gg no disponible ahora; sigo con los datos guardados."
        nucleo.log_error(f"op.gg: {str(e)[:400]}")
        return None


players.on_fail = nucleo.soft_fail

# ---------- Versión de los datos guardados (en migraciones.py) ----------
from migraciones import MIGRATIONS, SCHEMA, _roles_1, _scrub_3, check_schema   # noqa: E402,F401


def note_queue(q):
    """Una cola que LOL-E no conoce cae en «Otros»: se apunta una vez para poder añadirla (la 1740 pasó desapercibida)."""
    if q and q != history.PRACTICE_Q and q not in nucleo._DIAG["queues"] and asesor.queue_group(q) == "Otros":   # la herramienta de práctica no cuenta
        nucleo._DIAG["queues"].add(q)
        nucleo.diag(f"Cola desconocida: {q} (se agrupa en «Otros»)")


def ally_champs(me, detail):
    """Campeones y puuids de tus compañeros en una partida, a partir del detalle."""
    if not detail:
        return [], []
    ids = {i["participantId"]: (i.get("player") or {}).get("puuid", "") for i in detail.get("participantIdentities", [])}
    mates = [p for p in detail.get("participants", [])
             if p.get("teamId") == me.get("teamId") and p.get("participantId") != me.get("participantId")]
    return [p["championId"] for p in mates], [ids.get(p["participantId"], "") for p in mates if ids.get(p["participantId"])]


def _refresh_old_games(lcu, puuid, gc, limit=60):
    """Recalcula con la regla de líneas actual las partidas de Grieta guardadas que el cliente YA NO lista (a veces solo entrega las
    últimas 20, aunque se le pidan 200): su detalle sí se puede pedir por identificador. Las más recientes primero y, como mucho,
    `limit` por lectura; el resto, en la siguiente. Una partida que ya no existe o en la que no se te reconoce se marca como
    revisada y se deja como está. Devuelve True si cambió algo de `gc`."""
    pend = sorted((k for k, e in gc.items() if isinstance(e, dict) and e.get("q") in asesor.SR_QUEUES and e.get("rv") != history.ROLE_V),
                  key=lambda k: -(gc[k].get("t") or 0))
    if not pend or not puuid:
        return False
    hechas, cambian, recs = 0, 0, []
    for gid in pend[:limit]:
        try:
            detail = lcu.get(f"/lol-match-history/v1/games/{gid}")
        except (urllib.error.URLError, ConnectionError, OSError):
            break                                   # el cliente se ha cerrado: se sigue en la próxima lectura
        except Exception:
            nucleo.log_exc("Releer una partida antigua")
            continue
        e = gc[gid]
        me = history.my_part(detail, puuid) if isinstance(detail, dict) else None
        if me is None:
            gc[gid] = {**e, "rv": history.ROLE_V}
        else:
            role = history.role_of(me)
            allies, mates = ally_champs(me, detail)
            cambian += role != e.get("r")
            gc[gid] = {**e, "r": role, "o": find_opponent(me, detail), "a": allies, "p": mates, "rv": history.ROLE_V}
            rec = history.from_game(detail, puuid)
            if rec:
                recs.append(rec)
        hechas += 1
    if recs:
        history.save(history.hpath(nucleo.CACHE), recs)
    nucleo.diag(f"Partidas antiguas recalculadas con su detalle: {hechas} de {len(pend)} pendientes, {cambian} con otra línea")
    return hechas > 0


def load_player_data(lcu, season=None):
    """Maestría, historial, enfrentamientos, parejas de campeones, modos y perfil. Todo desde el cliente, sin claves."""
    P = {"mastery": {}, "stats": {}, "rstats": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}, "modes": {}, "mates": {}, "aram": {}, "owned": set(),
         "season": (season or {}).get("champs", {}), "ladder": (season or {}).get("ladder"), "form": [], "games": 0, "rank": "", "record": "", "profile": {}}
    try:
        for m in lcu.get("/lol-champion-mastery/v1/local-player/champion-mastery") or []:
            P["mastery"][m["championId"]] = m["championPoints"]
    except Exception:
        nucleo.soft_fail("Leer tus maestrías")
    try:
        P["owned"] = {c["id"] for c in lcu.get("/lol-champions/v1/owned-champions-minimal") or []}
        if not P["owned"]:   # recién abierto, el cliente contesta vacío un rato (visto en una prueba real): se reintenta
            nucleo.diag("Campeones en propiedad: el cliente aún no los da; hasta que lleguen se cuentan todos como tuyos")
    except Exception:
        nucleo.soft_fail("Leer tus campeones")
    # El cliente solo devuelve las ultimas partidas: las guardamos en disco para acumular historial.
    gc = None  # gameId -> {c: campeon, w: victoria, r: rol, o: rival de linea, q: cola, t: fecha, a: aliados}
    dirty = False
    try:  # tu puuid: con él se localiza tu jugador en cada partida (nunca «el primero de la lista»)
        P["puuid"] = (lcu.get("/lol-summoner/v1/current-summoner") or {}).get("puuid", "")
    except Exception:
        P["puuid"] = ""
    P["hist_ok"] = False   # si el cliente no entregó las partidas se reintenta (antes un fallo aquí pasaba en silencio)
    try:
        if not P["puuid"]:
            # sin saber qué cuenta es no se guarda nada: las partidas irían al archivo de la última cuenta vista (se reintenta)
            raise ConnectionError("cuenta aún desconocida")
        games = lcu.get("/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=200", timeout=40)
        glist = games["games"]["games"]
        how = history.set_account(nucleo.CACHE, P["puuid"], [g.get("gameId") for g in glist])   # cada cuenta, su archivo
        if how:
            nucleo.diag(f"Cuenta {P['puuid'][:8]}: " + ("hereda el historial anterior" if how == "migrated" else "historial propio nuevo"))
        gc, _gst = safeio.read(history.gpath(nucleo.CACHE))   # dañado: se aparta, no se pisa
        if _gst == "unreadable":
            raise OSError("el archivo de partidas está bloqueado ahora; se reintenta")
        try:
            recs = [history.from_game(g, P["puuid"]) for g in glist]
            history.save(history.hpath(nucleo.CACHE), [r for r in recs if r])
            nucleo.diag(f"Historial: el cliente entregó {len(glist)} partidas, {sum(1 for r in recs if r)} reconocidas como tuyas")
        except Exception:
            nucleo.log_exc("Guardar el historial")
        P["hist_ok"] = True
        for g in glist:
            gid, q = str(g["gameId"]), g.get("queueId")
            e = gc.get(gid)
            # las partidas de Grieta guardadas con otra versión de la regla de líneas se recalculan una vez (el cliente aún
            # las entrega mientras estén entre sus últimas 200); fuera de esa ventana se quedan como las dejó la migración
            stale = q in asesor.SR_QUEUES and isinstance(e, dict) and e.get("rv") != history.ROLE_V
            if isinstance(e, dict) and ("p" in e or q not in asesor.SR_QUEUES) and not stale:
                continue
            me = history.my_part(g, P["puuid"])
            if me is None:
                continue
            role = history.role_of(me)
            opp, allies, mates = 0, [], []
            if q in asesor.SR_QUEUES:  # el detalle (rival de linea y aliados) solo importa en la Grieta
                try:
                    detail = lcu.get(f"/lol-match-history/v1/games/{gid}")
                    opp = find_opponent(me, detail)
                    allies, mates = ally_champs(me, detail)
                except (urllib.error.URLError, ConnectionError, OSError):
                    raise   # el cliente se cerró: se guarda lo ya leído y se termina
                except Exception:
                    continue
            if stale and role != e.get("r"):
                nucleo.diag(f"Partida {gid}: la línea pasa de «{e.get('r') or '?'}» a «{role or '?'}» (regla de líneas v{history.ROLE_V})")
            gc[gid] = {"c": me["championId"], "w": bool(me["stats"]["win"]), "r": role, "o": opp, "q": q,
                       "t": g.get("gameCreation", 0), "a": allies, "p": mates, "rv": history.ROLE_V}
            dirty = True
        if _refresh_old_games(lcu, P["puuid"], gc):
            dirty = True
    except (urllib.error.URLError, ConnectionError, OSError) as e:
        P["hist_ok"] = False   # también si se cortó a mitad de los detalles: se vuelve a pedir
        nucleo.diag(f"Historial sin leer: {type(e).__name__} {e}")   # cliente cerrado o aún arrancando: se reintenta
    except Exception:
        nucleo.log_exc("Leer las partidas del cliente")
    if gc is None:   # no se llegó a leer el cliente: se enseña lo guardado de la cuenta (la de ahora o la última vista)
        history.set_account(nucleo.CACHE, P["puuid"])
        gc = nucleo.read_json(history.gpath(nucleo.CACHE), {})
    if dirty:
        safeio.write(history.gpath(nucleo.CACHE), gc, daily_backup=True)   # con copia diaria: estas partidas ya no se pueden volver a pedir al cliente
    hist = sorted((v for v in gc.values() if isinstance(v, dict)), key=lambda v: v["t"])
    sr = []
    for e in hist:
        note_queue(e["q"])
        if e.get("rm") or e["q"] == history.PRACTICE_Q:
            continue   # partida anulada (rendición temprana) o herramienta de práctica: no cuentan como derrota en ninguna estadística
        grp = asesor.queue_group(e["q"])
        m = P["modes"].setdefault(grp, [0, 0, []])
        m[0] += 1; m[1] += e["w"]; m[2].append(e["w"])
        if grp == "ARAM":
            ar = P["aram"].setdefault(e["c"], [0, 0]); ar[0] += 1; ar[1] += e["w"]
        if e["q"] not in asesor.SR_QUEUES:
            continue
        sr.append(e)
        champ, win, role, opp = e["c"], e["w"], e["r"], e["o"]
        for d, k in ((P["stats"], champ), (P["rstats"], (champ, role))):
            s_ = d.setdefault(k, [0, 0]); s_[0] += 1; s_[1] += win
        for al in e.get("a", []):
            pr = P["pairs"].setdefault((champ, al), [0, 0]); pr[0] += 1; pr[1] += win
        for pu in e.get("p", []):  # con quien has jugado (companeros de equipo)
            mt = P["mates"].setdefault(pu, [0, 0]); mt[0] += 1; mt[1] += win
        if opp:
            m_ = P["matchups"].setdefault((champ, opp), [0, 0]); m_[0] += 1; m_[1] += win
            o = P["opp"].setdefault(opp, [0, 0]); o[0] += 1; o[1] += not win  # partidas y derrotas contra este rival
            orr = P["oppr"].setdefault((asesor.norm_role(role), opp), [0, 0])   # lo mismo, por la línea en que lo jugaste
            orr[0] += 1; orr[1] += not win
    # temporada (op.gg): nos quedamos con lo que tenga mas partidas, el local o el de op.gg
    agg = {}
    for (c, o), (g, w) in (season or {}).get("matchups", {}).items():
        if g > P["matchups"].get((c, o), [0, 0])[0]:
            P["matchups"][(c, o)] = [g, w]
        a = agg.setdefault(o, [0, 0]); a[0] += g; a[1] += g - w
    for o, a in agg.items():
        if a[0] > P["opp"].get(o, [0, 0])[0]:
            P["opp"][o] = a
    P["form"] = [e["w"] for e in sr[-5:]]
    P["games"] = len(sr)
    try:
        P["profile"] = players.load_profile(lcu)
        rotulos_de_rango(P)
    except Exception:
        nucleo.soft_fail("Leer tu perfil y tu rango")
    return P


# (Bayes empírico: la dispersión real entre campeones es de 2,5 a 5 puntos, no de 1,3 como suponía el valor anterior de 1.500, que contraía unas cinco veces de más)


# ---------- el meta del parche (el bucle que lee el cliente está en `motor.py`) ----------
def start_meta(conf, P, ui, force=False):
    """Carga el meta del parche en un hilo aparte: si tarda o falla, la aplicación sigue igual."""
    if not conf.get("meta_enabled", True) or P is None:
        return

    def go():
        try:
            tier = metamod.tier_for(((P.get("profile") or {}).get("solo") or {}).get("key"))
            actual = nucleo.parche_juego() or ".".join(str(nucleo.DD_VERSION or "").split(".")[:2])   # sin el del cliente, el del catálogo de datos; nunca uno fijo y viejo
            if actual.count(".") != 1 or not all(x.isdigit() for x in actual.split(".")):   # tampoco ese: el del último meta guardado (se marca como no actualizado)
                actual = str((nucleo.read_json(nucleo.ruta("meta.json"), None) or {}).get("patch") or "")
                if not actual:
                    raise RuntimeError("no se conoce el parche actual (sin conexión)")
            asesor.META["data"] = metamod.load(nucleo.CACHE, actual, tier, force, nucleo.parche_anterior(actual) or None)
            asesor.META["dirty"] = True
            d = asesor.META["data"]
            stale = d.get("current", d["patch"]) != d["patch"]
            ui.status(f"Meta del parche {metamod.public_patch(d['patch'])} cargado ({metamod.TIER_NAMES.get(d['tier'], d['tier'])})"
                      + (f"; el {metamod.public_patch(d['current'])} aún no tiene datos" if stale else "")
                      + (f"; {d['refilled']} campeones aún con cifras del {metamod.public_patch(d['ref'])}" if d.get("ref") else "")
                      + ("; no se pudo actualizar, son los últimos guardados" if d.get("stale") else ""))
            try:
                asesor.TRENDS["data"] = trends.load(nucleo.CACHE, d["patch"], force, (conf.get("opgg_region") or "").lower(),
                                                   nucleo.parche_anterior(d["patch"]) or None)
                asesor.META["dirty"] = True
            except Exception:
                nucleo.soft_fail("Cargar las tendencias del parche")
        except Exception as e:
            asesor.META["error"] = error_legible(e)
            ui.status(f"Sin datos de meta: {asesor.META['error']}")
    threading.Thread(target=go, daemon=True).start()


def prune_cache(days=21):
    """Borra de la caché lo que lleva semanas sin usarse (builds y enfrentamientos de parches viejos)."""
    for sub, dias in (("builds", days), ("matchups", days), ("live_samples", 14), ("sounds", days)):   # las muestras en vivo, solo dos semanas; los sonidos escalados del usuario se rehacen solos
        limit = time.time() - dias * 86400
        d = nucleo.ruta(sub)
        try:
            for f in os.listdir(d):
                p = os.path.join(d, f)
                if os.path.isfile(p) and os.path.getmtime(p) < limit:
                    os.remove(p)
        except OSError:
            pass


def health_lines(games=None):
    """Estado de los datos para el informe de diagnóstico: esquema, partidas con la línea sin recalcular, PL guardados, edad del meta y builds en
    caché. Solo cifras: ningún nombre ni identificador."""
    out = []
    try:
        sv = nucleo.read_json(nucleo.ruta("schema.json"), None)
        out.append(f"Esquema de datos: {sv.get('v') if isinstance(sv, dict) else 'sin escribir'} (esta app usa el {SCHEMA})")
    except Exception:
        pass
    try:
        if games is None:
            games = history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
        sr = [g for g in games if g.get("q") in (400, 420, 430, 440, 490)]
        old = [g for g in sr if g.get("rv") != history.ROLE_V]
        sin = [g for g in sr if not g.get("r")]
        out.append(f"Partidas de la Grieta: {len(sr)} (con la línea de una regla antigua: {len(old)}; sin línea: {len(sin)})")
    except Exception:
        pass
    try:
        lp = nucleo.read_json(nucleo.ruta("lp.json"), {})
        out.append(f"Variaciones de PL guardadas: {len(lp) if isinstance(lp, dict) else '?'}")
    except Exception:
        pass
    try:
        ts = (nucleo.read_json(nucleo.ruta("meta.json"), {}) or {}).get("ts")
        if ts:
            out.append(f"Meta guardado hace {int((time.time() - ts) // 3600)} h")
        bd = nucleo.ruta("builds")
        if os.path.isdir(bd):
            fs = [os.path.join(bd, f) for f in os.listdir(bd) if f.endswith(".json")]
            if fs:
                out.append(f"Builds en caché: {len(fs)} (la más antigua, de hace {int((time.time() - min(os.path.getmtime(f) for f in fs)) // 86400)} días)")
    except Exception:
        pass
    return out


def anonimizar(texto, home=None):
    """Quita el nombre de usuario de Windows de las rutas del informe: sin distinguir mayúsculas ni barras, y de cualquier carpeta de usuarios, no solo la de este equipo."""
    import re
    home = home or os.path.expanduser("~")
    if home:
        texto = re.sub(re.escape(home).replace(r"\\", r"[\\/]+"), "~", texto, flags=re.I)
    return re.sub(r"(?i)\b[a-z]:[\\/]+users[\\/]+[^\\/\"'\r\n]+", "~", texto)


def diagnostics(extra=None):
    """Informe corto para pedir ayuda: versión, sistema, estado de los datos y últimos errores. Sin nombres ni partidas."""
    import platform
    home = os.path.expanduser("~")
    md = asesor.META.get("data") or {}
    try:
        all_games = history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))
        n_games = len(all_games)
    except Exception:
        all_games, n_games = None, "?"
    try:
        size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(nucleo.CACHE) for f in fs) / 1e6
    except Exception:
        size = 0
    lines = [f"{APP_NAME} {APP_VERSION} ({'instalada' if nucleo.FROZEN else 'desde el código'})",
             f"Windows: {platform.platform()}  ·  Python {platform.python_version()}",
             f"Datos: parche de datos {nucleo.DD_VERSION or '?'}, meta {md.get('patch', 'sin cargar')} ({md.get('tier', '-')}), "
             f"{n_games} partidas guardadas, caché {size:.1f} MB"]
    lines += health_lines(all_games)
    if extra:
        lines += extra
    try:
        with open(nucleo.ruta("error.log"), encoding="utf-8", errors="replace") as f:
            tail = f.read().splitlines()[-25:]
        lines += ["", "Últimos errores:"] + [anonimizar(x, home) for x in tail]
    except OSError:
        lines += ["", "Sin errores registrados."]
    try:
        with open(nucleo.ruta("diag.log"), encoding="utf-8", errors="replace") as f:
            lines += ["", "Últimos pasos:"] + [anonimizar(x, home) for x in f.read().splitlines()[-30:]]
    except OSError:
        pass
    try:
        with open(nucleo.ruta("fallo_nativo.log"), encoding="utf-8", errors="replace") as f:
            nativo = f.read().splitlines()[-15:]
        if nativo:
            lines += ["", "Caídas nativas:"] + [anonimizar(x, home) for x in nativo]
    except OSError:
        pass
    return "\n".join(lines)
