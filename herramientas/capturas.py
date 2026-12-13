"""Capturas de todas las pantallas SIN el cliente de LoL: usa la carpeta cache/ del proyecto y jugadores inventados.

    python herramientas/capturas.py [ancho] [alto] [carpeta]

Abre la ventana en el monitor secundario (-1366,209), recorre las pantallas y guarda un PNG por pantalla (y por página
de desplazamiento) en herramientas/salida/<carpeta>. No escribe la configuración y deja cache/last_plan.json como estaba.
"""
import copy, glob, json, os, random, re, shutil, sys, time
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "salida")
sys.path.insert(0, D)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _comun
_comun.exigir_sin_partida("una ventana de LOL-E en tu pantalla")
W = int(sys.argv[1]) if len(sys.argv) > 1 else 560
H = int(sys.argv[2]) if len(sys.argv) > 2 else 730
OUT = os.path.join(SP, sys.argv[3] if len(sys.argv) > 3 else f"auditoria_{W}")
os.makedirs(OUT, exist_ok=True)
os.environ["LOLE_GEOMETRY"] = f"{W}x{H}+-1360+212"   # monitor secundario; además evita guardar geometría y abrir las novedades

from PIL import ImageGrab
import lol_advisor as l, meta, players
import asesor
import nucleo
import gui as g
import ui_sections

g.save_conf = nucleo.save_conf = lambda c: None
if os.environ.get("LOLE_VIGILA"):   # si el recorrido pasa de estos segundos, vuelca dónde está cada hilo (un cuelgue deja así su causa)
    import faulthandler
    faulthandler.dump_traceback_later(int(os.environ["LOLE_VIGILA"]), exit=False, file=sys.stderr)
PLAN = os.path.join(nucleo.CACHE, "last_plan.json")
PLAN_BAK = PLAN + ".captura"
if os.path.exists(PLAN):
    shutil.copy2(PLAN, PLAN_BAK)


class SinCliente:
    """Cliente apagado: toda lectura falla como si LoL estuviera cerrado, así los datos salen de cache/."""
    def get(self, *a, **k):
        raise ConnectionError("sin cliente")
    post = put = get


conf = nucleo.load_conf()
conf.update(auto_update=False, auto_install=False, beep=False, animations=False)
conf.update(json.loads(os.environ.get("LOLE_CONF", "{}")))   # p. ej. {"theme": "light", "scale": 1.3, "compact": true, "color_theme": "Papel"}
champs = l.load_champions()
P = l.load_player_data(SinCliente(), l.load_season(champs, conf))
P["profile"] = {"name": "Jugador", "tag": "EUW", "level": 214, "icon": 29, "puuid": "yo",
                "solo": {"key": "GOLD", "tier": "Oro", "div": "II", "lp": 47, "w": 58, "l": 51, "wr": 58 / 109},
                "flex": {"key": "SILVER", "tier": "Plata", "div": "I", "lp": 12, "w": 9, "l": 7, "wr": 9 / 16}, "prem": None, "extra": {"peak": {"key": "GOLD", "tier": "Oro", "div": "I"}, "prev": {"key": "GOLD", "tier": "Oro", "div": "III"}}}
P["rank"], P["record"], P["puuid"] = "Oro II · 47 PL", "58V · 51D · 53%", "yo"
asesor.META["data"] = meta.load(nucleo.CACHE, nucleo.DD_VERSION or "16.21.1", meta.tier_for("GOLD"))
import lpseries, time as _t   # una serie de rango de ejemplo (el cache del proyecto no tiene lp.json): la gráfica sale en el inicio
_pts, _v = [], 1000 + 3 * 100 + 35   # Oro II
_now = int(_t.time() * 1000)
for _i, _d in enumerate([18, -17, 19, 20, -16, -19, 17, 21, -18, 16, 19, -15, 20, 18, -17, 19, 17, -16, 21, 18, -19, 20, 17, 16, -15, 19]):
    _v += _d
    _pts.append({"t": _now - (26 - _i) * 86400000 * 2 // 1 + _i * 1000, "v": _v, "d": _d, "w": _d > 0, "cid": [86, 122, 875, 54][_i % 4],
                 "tier": lpseries.label_of(_v // 100 * 100).replace("Maestro+", "Maestro"), "lp": _v % 100, "src": "game"})
_pts.insert(5, {"t": _pts[4]["t"] + 86400000, "v": _pts[4]["v"] + 5, "d": None, "cid": None, "w": None, "tier": "Oro II", "lp": 70, "src": "day"})
lpseries.series = lambda lp, hist, snaps, queue="solo": _pts if queue == "solo" else []
lpseries.load_all = lambda cache_dir, snaps_file=None: ({"a": 1, "b": 2, "c": 3}, {})
import ui_sections   # «Suben este parche» de ejemplo (el cache del proyecto no tiene estadísticas del parche)
ui_sections.PatchRisers.data = lambda self, ctx: ([{"cid": c, "dwr": d, "wr": w, "wr0": w - d, "lane": "bottom", "games": 5400 - 300 * i}
                                                   for i, (c, d, w) in enumerate(((222, 2.4, 52.8), (51, 1.9, 51.2), (81, 1.6, 50.9), (18, 1.4, 52.1), (67, 1.2, 50.4)))], "")
import learn   # «Qué aprender» de ejemplo (el cache del proyecto no tiene partidas con línea)
learn.advice = lambda *a, **k: [{"role": "TOP", "n": 14, "main": 86, "main_g": 12, "main_wr": .58, "cands": [(122, 53.4), (875, 52.9), (54, 52.1)]}]



def jugador(n, nombre, tier, cids, wr, rol):
    rnd = random.Random(n)
    rec = [{"c": rnd.choice(cids), "w": rnd.random() < wr, "q": 420, "role": rol, "k": rnd.randint(1, 12), "d": rnd.randint(1, 9),
            "a": rnd.randint(2, 15), "cs": rnd.randint(30, 240), "dmg": rnd.randint(6000, 32000), "vis": rnd.randint(10, 60),
            "dur": rnd.randint(1300, 2300), "t": int((time.time() - 86400 * (i + 1)) * 1000)} for i in range(14)]
    w = sum(x["w"] for x in rec)
    return {"puuid": f"fake{n}", "name": nombre, "level": 80 + 37 * n, "icon": 1 + n,
            "solo": {"key": tier[0], "tier": tier[1], "div": tier[2], "lp": 20 + 9 * n, "w": 40 + w, "l": 44 - w + n, "wr": .5},
            "flex": None, "prem": None, "marks": {"peak": tier[1]}, "recent": rec[:10], "wr10": sum(x["w"] for x in rec[:10]) / 10,
            "top": cids[:3], "roles": [rol], "mastery": {c: 9000 * (i + 1) * (n + 1) for i, c in enumerate(cids)},
            "mastery_top": [{"c": c, "pts": 9000 * (i + 1) * (n + 1), "lvl": 5 + i, "last": 0} for i, c in enumerate(cids)],
            "stats": players.recent_stats(rec[:10], rec, rec)}


team = {p["puuid"]: p for p in (
    jugador(0, "Mikasa", ("GOLD", "Oro", "I"), [64, 121, 254], .6, "JUNGLE"),
    jugador(1, "Teemillo", ("PLATINUM", "Platino", "IV"), [103, 134, 61], .5, "MIDDLE"),
    jugador(2, "Zed4Life", ("SILVER", "Plata", "II"), [222, 51, 81], .25, "BOTTOM"),
    jugador(3, "TankeroPro", ("GOLD", "Oro", "III"), [89, 412, 111], .55, "SUPPORT"))}
rivales = {p["puuid"]: p for p in (
    jugador(5, "Yasuo Main", ("GOLD", "Oro", "II"), [157, 777, 92], .5, "TOP"),
    jugador(6, "KhaJungla", ("GOLD", "Oro", "IV"), [23, 121, 64], .45, "JUNGLE"),
    jugador(7, "Syndra77", ("PLATINUM", "Platino", "III"), [134, 103, 99], .7, "MIDDLE"),
    jugador(8, "CaitADC", ("SILVER", "Plata", "I"), [51, 222, 81], .5, "BOTTOM"),
    jugador(9, "Thresh Hooks", ("GOLD", "Oro", "II"), [412, 89, 111], .5, "SUPPORT"))}

ses = {'localPlayerCellId': 0,
       'myTeam': [{'cellId': 0, 'championId': 0, 'assignedPosition': 'top'}, {'cellId': 1, 'championId': 64, 'assignedPosition': 'jungle', 'puuid': 'fake0'},
                  {'cellId': 2, 'championId': 103, 'assignedPosition': 'middle', 'puuid': 'fake1'}, {'cellId': 3, 'championId': 222, 'assignedPosition': 'bottom', 'puuid': 'fake2'},
                  {'cellId': 4, 'championId': 89, 'assignedPosition': 'utility', 'puuid': 'fake3'}],
       'theirTeam': [{'cellId': 5, 'championId': 157, 'assignedPosition': 'top'}, {'cellId': 6, 'championId': 23, 'assignedPosition': 'jungle'}],
       'bans': {'myTeamBans': [238, 60], 'theirTeamBans': [99, 777, 4]},
       'timer': {'phase': 'BAN_PICK', 'adjustedTimeLeftInPhase': 40000, 'totalTimeInPhase': 60000},
       'actions': [[{'actorCellId': 0, 'type': 'pick', 'isInProgress': True, 'completed': False}]]}
if os.environ.get("LOLE_ALIADOS"):   # ids de campeón de tus cuatro aliados (separados por comas), p. ej. para ver «Según tu equipo» con un equipo sin daño mágico
    for _celda, _cid in zip(ses["myTeam"][1:], os.environ["LOLE_ALIADOS"].split(",")):
        _celda["championId"] = int(_cid)
if os.environ.get("LOLE_CRUCE"):   # para ver el «Ojo» de mal cruce: todos los campeones pierden (43,5 %) contra cualquier rival, con partidas de sobra
    import asesor as _asesor
    _asesor.cruce_global = lambda champs, e, role: {c: {"cid": c, "wr": 43.5, "delta": -5.0, "cruce": -4.0, "games": 2400} for c in champs}
aram = {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 103}, {"cellId": 1, "championId": 64}, {"cellId": 2, "championId": 222}],
        "theirTeam": [], "benchChampions": [{"championId": 1}, {"championId": 51}, {"championId": 69}, {"championId": 99}],
        "bans": {"myTeamBans": [], "theirTeamBans": []}, "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": 40000, "totalTimeInPhase": 60000}, "actions": []}
roster = ([{"team": "ally", "cid": 86, "puuid": "yo", "role": "TOP", "spells": [4, 12], "me": True, "icon": 29}]
          + [{"team": "ally", "cid": c, "puuid": f"fake{n}", "role": r, "spells": [4, 14], "me": False, "icon": 1 + n}
             for n, (c, r) in enumerate(((64, "JUNGLE"), (103, "MIDDLE"), (222, "BOTTOM"), (89, "SUPPORT")))]
          + [{"team": "enemy", "cid": c, "puuid": f"fake{n}", "role": r, "spells": [4, 14], "me": False, "icon": 1 + n}
             for n, (c, r) in ((5, (157, "TOP")), (6, (23, "JUNGLE")), (7, (134, "MIDDLE")), (8, (51, "BOTTOM")), (9, (412, "SUPPORT")))])

if os.environ.get("LOLE_PERFIL"):   # «Tu equipo» desplegado y el perfil completo de un aliado abierto
    conf["folds"] = {**(conf.get("folds") or {}), "sel_team": True}
ui = g.GUI(conf, champs)
if os.environ.get("LOLE_PERFIL"):
    ui.kit.open_prof = {"fake0"}
errs = []
ui.root.report_callback_exception = lambda *a: (errs.append(a[1]), print("ERROR en callback:", repr(a[1]), flush=True), os.environ.get("LOLE_TRAZA") and __import__("traceback").print_exception(*a))
_log = nucleo.log_exc
nucleo.log_exc = g.nucleo.log_exc = lambda where, exc_info=None: (print("ERROR registrado:", where, repr(sys.exc_info()[1]), flush=True), errs.append(where))


PARTY = ['fake1']   # los compañeros de grupo de la escena (una escena puede cambiarlo: dúo, trío o equipo entero)


def grupo_de(party, fn):
    """Corre una escena con otro grupo y deja siempre el grupo normal (un fallo en la escena no contagia a las siguientes)."""
    PARTY[:] = party
    try:
        return fn()
    finally:
        PARTY[:] = ["fake1"]


def push(s, mode=None, mine=0):
    s = copy.deepcopy(s)
    if mine:
        s["myTeam"][0]["championId"] = mine
        s["actions"] = [[{"actorCellId": 0, "type": "pick", "isInProgress": False, "completed": True, "championId": mine}]]
    r = asesor.advise(s, champs, P, conf, mode) if mode else asesor.advise(s, champs, P, conf)
    r["party"], r["mates"] = list(PARTY), {"fake0": [5, 3], "fake1": [2, 0]}
    ui.show(s, r)


# Arena (cola 1740): equipos de tres; el cliente mete a los 18 jugadores en «tu equipo»
arena_ses = {"queueId": 1740, "localPlayerCellId": 3, "myTeam": [{"cellId": i, "championId": 0 if i != 3 else 86} for i in range(18)], "theirTeam": [],
             "bans": {"myTeamBans": [], "theirTeamBans": []}, "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": 40000, "totalTimeInPhase": 60000}, "actions": []}


def en_arena():
    """La partida de Arena: el plan hereda el modo (no la Grieta), los 18 jugadores van en lista y no hay torres ni líneas."""
    md = {"id": 1740, "group": "Arena", "kind": "other"}
    ui.ctx["plan"] = {"cid": 86, "role": "", "opp": 0, "opp_auto": 0, "enemies": [], "allies": [], "locked": True, "state": "game", "kind": md["kind"],
                      "group": md["group"], "mayhem": False, "qid": md["id"]}
    ui.game_view.tab, ui.game_view.sig = "Plan", None
    cids = [c for c in list(champs)[:18]]
    ros = [{"team": "ally", "cid": c, "puuid": "yo" if n == 0 else f"fake{n}", "role": "", "spells": [4, 14], "me": n == 0, "icon": 1 + n} for n, c in enumerate(cids)]
    ui.phase("InProgress"); ui.roster(ros)
    ui.set_page("Partida")


def en_partida():
    ui.ctx["plan"] = {"cid": 86, "role": "TOP", "opp": 157, "opp_auto": 157, "enemies": [157, 23, 134, 51, 412], "allies": [64, 103, 222, 89],
                      "locked": True, "state": "game", "kind": "sr", "group": "", "mayhem": False, "qid": 420}
    ui.game_view.tab, ui.game_view.sig = "Plan", None
    ui.phase("InProgress"); ui.roster(roster); ui.roster_players({**team, **rivales})
    ui.set_page("Partida")


def tab_partida(v):
    ui.game_view.set_tab(v)


def vivo2():
    """Una segunda lectura en vivo con cambios (30 s después, tres bajas más tuyas, un objeto menos): la vista debe actualizarse sin repintarse."""
    s = __import__("live").summarize(__import__("cliente_falso").live_sample(), champs)
    s["t"] += 30
    me = next(p for p in s["players"] if p["me"])
    me["k"] += 3
    me["items"] = me["items"][:-1]
    s["teams"][s["me_team"] or "ORDER"]["kills"] += 3
    return s


def vivo_aparcado():
    s = __import__("live").summarize(__import__("cliente_falso").live_sample(), champs)
    s["t"] += 40
    me = next(p for p in s["players"] if p["me"])
    me["items"] = list(me["items"]) + [3076]
    return s


def fin_partida():
    ui.phase("EndOfGame")


def ejemplo_rival():
    """Tres partidas inventadas contra Yasuo (la muestra de la selección) para ver «Tu historial contra X» (no toca la caché: sustituye la lectura)."""
    import rivals
    rivals.record, original = lambda games, opp, role, cid=0: "3 partidas, 1 victoria (con este campeón: 1 de 2)", rivals.record
    rivals.minute10 = lambda *a: (2, -350.0, -8.0)


def resumen_final():
    """El resumen corto de la partida más reciente: se carga un análisis de la Grieta como si fuera de esa partida."""
    import patrones, analysis   # objetivo y puntos de liga de ejemplo (el cache del proyecto no los tiene)
    patrones.result = lambda a_, p_: (True, "Objetivo cumplido: llega al minuto 10 a menos de 10 súbditos de tu rival.")
    analysis.lp_for = lambda *a_: {"d": 20, "tier": "Oro II", "now": 47, "move": ""}
    ui.set_page("Partida")
    ui.game_view.tab = "Análisis"
    fs = [f for f in sorted(glob.glob(os.path.join(nucleo.CACHE, "analysis", "*.json"))) if (nucleo.read_json(f, None) or {}).get("queue") in (400, 420, 440)]
    if not fs:
        return
    ui.game_view.load_games()
    gid = ui.game_view.games[0]["id"]
    ui.game_view.gid, ui.game_view.auto_try = gid, 99
    ui.analysis(gid, nucleo.read_json(fs[-1], None))


def ejemplo_duo():
    """Historial inventado con «Teemillo» (el compañero marcado como grupo en la muestra) para ver sus líneas."""
    import duo
    duo.stats = lambda *a: {"n": 14, "wins": 9, "alone": (31, 66), "combo": (54, 64, 3, 4)}
    duo.detail = lambda *a: {"theirs": [(64, 5, 8), (121, 2, 4)], "mine": [(54, 4, 6), (86, 2, 5), (122, 1, 2)], "mine_role": True,
                             "pairs": [(54, 64, 3, 4), (86, 121, 2, 3)], "with_theirs": None}


def analisis_guardado(grieta=False):
    """Enseña el análisis de la partida guardada más reciente en cache/analysis (no hace falta el cliente); con `grieta`, la más reciente de la Grieta."""
    fs = sorted(glob.glob(os.path.join(nucleo.CACHE, "analysis", "*.json")))
    if grieta:
        fs = [f for f in fs if (nucleo.read_json(f, None) or {}).get("queue") in (400, 420, 440, 490)]
    if not fs:
        return
    data = nucleo.read_json(fs[-1], None)
    gid = os.path.basename(fs[-1])[:-5]
    ui.game_view.load_games()
    gid = next((x["id"] for x in ui.game_view.games if str(x["id"]) == gid), gid)   # mismo tipo que usa la lista de partidas
    ui.game_view.gid, ui.game_view.auto_try = gid, 99
    ui.analysis(gid, data)


def analisis_con_muertes():
    """El análisis de la Grieta más reciente con el punto exacto en cada muerte tuya (el de ejemplo es de antes de guardarlo), mirando la ruta en el mapa."""
    fs = sorted(f for f in glob.glob(os.path.join(nucleo.CACHE, "analysis", "*.json")) if (nucleo.read_json(f, None) or {}).get("queue") in (400, 420, 440, 490))
    if not fs:
        return
    data = nucleo.read_json(fs[-1], None)
    mine = [k for k in data["kills"] if k["victim"] == data["me"]]
    for n, k in enumerate(mine):
        k["x"], k["y"] = 3000 + n * 900, 4200 + (n * 1700) % 7000
    gid = os.path.basename(fs[-1])[:-5]
    ui.game_view.load_games()
    gid = next((x["id"] for x in ui.game_view.games if str(x["id"]) == gid), gid)
    ui.game_view.gid, ui.game_view.auto_try, ui.game_view.chart = gid, 99, "Ruta en el mapa"
    ui.analysis(gid, data)


def abrir_pliegues(v=True):
    conf.setdefault("folds", {}).update({k: v for k in ("dat_src", "dat_formula", "dat_f", "dat_params", "dat_gloss", "hist_filters", "game_roster")})


def pulsar(valor):
    """Pulsa de verdad el botón «valor» del primer selector segmentado visible que lo tenga (pestañas internas sin API propia)."""
    import customtkinter as ctk
    def walk(w):
        for ch in w.winfo_children():
            if isinstance(ch, ctk.CTkSegmentedButton) and valor in getattr(ch, "_buttons_dict", {}) and ch.winfo_ismapped():
                return ch
            r = walk(ch)
            if r is not None:
                return r
    seg = walk(ui.body)
    if seg is None and os.environ.get("LOLE_DEBUG"):
        def dump(w):
            for ch in w.winfo_children():
                if isinstance(ch, ctk.CTkSegmentedButton):
                    print("seg:", list(getattr(ch, "_buttons_dict", {})), ch.winfo_ismapped(), flush=True)
                dump(ch)
        dump(ui.root)
    if seg is None:
        if W >= 960:   # con ventana ancha la build se ve en columnas, sin pestañas «Variantes» / «Situaciones»: no es un fallo
            print("(sin pestañas a este ancho:", valor + ")", flush=True)
            return
        print("no encuentro el botón", valor, flush=True); errs.append(valor); return
    seg._buttons_dict[valor].invoke()


def clics_de_la_ficha():
    """Pulsa de verdad los accesos a la ficha y dice si cada uno llega donde debe (escribe «CLIC ok» o «CLIC FALLA»)."""
    def todos(w):
        yield w
        for h in w.winfo_children():
            yield from todos(h)

    def dice(nombre, bien):
        print(("CLIC ok " if bien else "CLIC FALLA ") + nombre, flush=True)
        if not bien:
            errs.append(nombre)

    def volver():
        ui.on_escape()
        ui.root.update()

    volver()
    dice("Esc vuelve a Parche", ui.page == "parche")

    def desde_estadisticas():
        fila = next((w for w in todos(ui.patch_view.stats_host) if w.winfo_class() == "Label" and w.cget("cursor") == "hand2" and w.cget("text")), None)
        if fila is not None:
            fila.event_generate("<Button-1>")
            ui.root.update()
        dice("fila de Estadísticas abre la ficha", ui.page == "ficha" and ui.ficha_view.cid > 0)
        volver()
        ui.set_page("Repertorio")
        ui.root.after(1500, buscar)

    def buscar():
        caja = next((w for w in todos(ui.pool_view.box) if type(w).__name__ == "CTkEntry"), None)
        if caja is not None:
            caja.insert(0, "kaisa")
            caja._entry.focus_force()
            ui.root.update()
            caja._entry.event_generate("<Return>")
            ui.root.update()
        dice("el buscador abre Kai'Sa", ui.page == "ficha" and ui.ficha_view.cid == 145)
        dice("vuelve a Campeones", (volver(), ui.page == "repertorio")[1])

    ui.patch_view.set_tab("Estadísticas")
    ui.root.after(2500, desde_estadisticas)


def boton(texto):
    """Pulsa el primer botón visible con ese texto (si no está, cuenta como error)."""
    import customtkinter as ctk
    def walk(w):
        for ch in w.winfo_children():
            if isinstance(ch, ctk.CTkButton) and ch.cget("text") == texto and ch.winfo_ismapped():
                return ch
            r = walk(ch)
            if r is not None:
                return r
    b = walk(ui.body)
    if b is None:
        print("no encuentro el botón", texto, flush=True); errs.append(texto); return
    b.invoke()


def vista(v):
    ui.set("rec_view", v, redraw=True)


_SEMANA_REAL = None


def semana(clave, abierta=False):
    """Inicio con la línea del objetivo semanal, con datos de ejemplo y sin escribir nada. `False` la deja como estaba."""
    global _SEMANA_REAL
    import patrones, ui_semana
    _SEMANA_REAL = _SEMANA_REAL or patrones.week_state
    ui_semana.ELIGIENDO[0] = abierta
    if clave is False:
        patrones.week_state = _SEMANA_REAL
    else:
        marcas = [True, False, True, True, False]
        estado = {"week": {"clave": clave, "desde": 0} if clave else None, "suggested": "muertes_pronto",
                  "progress": {"ok": 3, "n": 5, "marcas": marcas, "dias": 4, "over": False} if clave else None}
        patrones.week_state = lambda *a, **k: estado
    ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras.")


# (nombre, acción, espera en ms antes de capturar)
PASOS = [
    ("01_espera_sin_cliente", lambda: (ui.link(False), ui.idle(asesor.player_info(P), "Abre el cliente de League of Legends para empezar.")), 3500),
    ("02_inicio_conectado", lambda: (ui.link(True), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras.")), 3500),
    ("02a_actualizacion_pendiente", lambda: (ui.link(True), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."), setattr(ui, "update_info", {"version": "1.99.0"}), ui.show_update_button(), ui.update_link()), 2500),
    ("02a2_sin_actualizacion", lambda: (ui.update_btn.pack_forget(), setattr(ui, "update_info", None)), 800),
    ("02b_inicio_aleatorio", lambda: (ui.link(True), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."), setattr(ui.idle_secs[5], "open", True), ui.idle_secs[5].roll()), 4500),
    ("02c_semana_sin_elegir", lambda: semana(None), 2500),
    ("02d_semana_elegida", lambda: semana("muertes_pronto"), 2500),
    ("02e_semana_lista", lambda: semana("muertes_pronto", True), 2500),
    ("02f_semana_fin", lambda: semana(False), 800),
    ("02g_aspecto_abierto", lambda: ui.abrir_aspecto(), 1200),
    ("02h_aspecto_cerrado", lambda: ui.cerrar_aspecto(), 600),
    ("03_seleccion_turno", lambda: (push(ses), ui.players(team)), 6000),
    ("03a_segun_tu_equipo_clic", lambda: ui.recs.ir_a({"cid": ui.recs.r["situaciones"][0]["cids"][-1]}) if ui.recs.r.get("situaciones") else None, 2500),   # con LOLE_ALIADOS: salta al último de «Según tu equipo»
    ("03b_seleccion_baneos", lambda: push({**ses, "timer": {**ses["timer"], "phase": "PLANNING"}, "actions": [[{"actorCellId": 0, "type": "ban", "isInProgress": True, "completed": False}]]}), 4000),
    ("03c_baneos_con_historial", lambda: (P.__setitem__("opp", {**(P.get("opp") or {}), 122: (4, 3)}), P.__setitem__("oppr", {("TOP", 122): (4, 3)}),
                                          push({**ses, "timer": {**ses["timer"], "phase": "PLANNING"}, "actions": []})), 4000),
    ("04_seleccion_sinergias", lambda: ui.recs.set_tab("Sinergias"), 2000),
    ("05_seleccion_meta", lambda: ui.recs.set_tab("Meta y build"), 2500),
    ("06_seleccion_lista", lambda: vista("lista"), 3000),
    ("06a_lista_clic", lambda: ui.recs.ir_a({"cid": ui.recs.r["situaciones"][0]["cids"][-1]}) if ui.recs.r.get("situaciones") else None, 2500),   # con LOLE_ALIADOS, en la vista de lista
    ("07_seleccion_listas", lambda: vista("listas"), 3000),
    ("08_seleccion_bloqueado", lambda: (vista("carrusel"), push(ses, mine=int(os.environ.get("LOLE_MINE", 86)))), 5000),
    ("08b_historial_rival", lambda: (P.__setitem__("matchups", P.get("matchups") or {}), ejemplo_rival(), setattr(ui.kit, "epoch", ui.kit.epoch + 1), push(ses, mine=86)), 5000),
    ("08c_duo", lambda: (ejemplo_duo(), setattr(ui.kit, "epoch", ui.kit.epoch + 1), push({**ses, "timer": {**ses["timer"], "phase": "PLANNING"}, "actions": []}), ui.players(team)), 5000),
    ("08c2_duo_eligiendo", lambda: (ejemplo_duo(), setattr(ui.kit, "epoch", ui.kit.epoch + 1), push(ses), ui.players(team)), 5000),
    ("08c4_grupo_de_cinco", lambda: grupo_de(["fake0", "fake1", "fake2", "fake3"], lambda: (ejemplo_duo(), setattr(ui.kit, "epoch", ui.kit.epoch + 1), push({**ses, "timer": {**ses["timer"], "phase": "PLANNING"}, "actions": []}), ui.players(team))), 5000),
    ("08c3_baneos_con_duo", lambda: (ejemplo_duo(), P.__setitem__("oppr", {("TOP", 122): (4, 3), ("TOP", 121): (3, 3)}), P.__setitem__("opp", {122: (4, 3), 121: (3, 3)}),
                                     setattr(ui.kit, "epoch", ui.kit.epoch + 1), push({**ses, "timer": {**ses["timer"], "phase": "PLANNING"}, "actions": []}), ui.players(team)), 5000),
    ("08d_duo_bloqueado", lambda: (push(ses, mine=86), ui.players(team), ui.root.after(2500, lambda: ui.jump.go(ui.sec["duo"]))), 5000),
    ("09_aram", lambda: push(aram, {"id": 450, "group": "ARAM", "kind": "aram"}), 5000),
    ("10_partida_plan", en_partida, 6000),
    ("10b_salto_a_jugadores", lambda: getattr(ui.game_view, "jump_roster", lambda: print("sin enlace (ventana ancha)", flush=True))(), 1500),
    ("10c_partida_en_vivo", lambda: (ui.ctx["plan"].__setitem__("opp", next(c for c, v in champs.items() if v["name"] == "Darius")),   # tu rival de línea: el de la muestra
                                     ui.live(__import__("live").summarize(__import__("cliente_falso").live_sample(), champs))), 3000),
    ("10c2_vivo_apoyo", lambda: _vivo_apoyo(), 3000),   # como apoyo: visión y asistencias frente a tu rival en vez de nivel y súbditos; el estado cuenta también los objetivos
    ("10d_vivo_compra", lambda: ui.live(__import__("live").summarize(__import__("cliente_falso").live_sample(), champs)), 3500),   # 2.ª lectura: ya con la build cargada
    ("10d2_vivo_alternativas", lambda: _vivo_alternativas(), 3500),   # el hueco admite otros objetos casi igual de buenos: «O también» con sus porcentajes (clicables)
    ("10g_vivo_saltado", lambda: (_restaurar_compra(), boton("Saltar este")), 1500),   # el siguiente objeto pasa a ser el objetivo, con «Volver al orden»
    ("10h_vivo_a_medias", lambda: (boton("Volver al orden"), ui.live(vivo_aparcado())), 2500),   # una pieza aparcada (Chaleco de zarzas)
    ("10f_vivo_detalle", lambda: (ui.conf.setdefault("folds", {}).__setitem__("live_board", True), ui.game_view.refresh(ui.make_ctx(), True),
                                  ui.root.after(1200, lambda: ui.live(vivo2()))), 4500),   # el pliegue de los diez abierto y una segunda lectura con cambios: se actualiza en sitio
    ("10e_fin_con_scroll", lambda: (ui.body._parent_canvas.yview_moveto(1.0), ui.root.after(300, lambda: (ui.idle(asesor.player_info(P), "Partida terminada. Historial actualizado. Esperando la siguiente…"), ui.phase("None"), analisis_guardado()))), 3500),   # el usuario miraba la parte baja del bloque en vivo cuando acabó la partida: no debe quedar la pantalla en blanco
    ("11_partida_analisis", lambda: (fin_partida(), tab_partida("Análisis")), 5000),
    ("11b_analisis_guardado", analisis_guardado, 5000),
    ("11c_analisis_grieta", lambda: analisis_guardado(True), 5000),
    ("11d_ruta_muertes", analisis_con_muertes, 4000),   # la ruta con tus muertes (el análisis de ejemplo no trae el punto: se añade a mano en el paso de abajo)
    ("11e_resumen", lambda: resumen_final(), 5000),
    ("11f_resumen_completo", lambda: ui.game_view.an.show_full(), 5000),
    ("11d_plan_terminado", lambda: tab_partida("Plan"), 4000),
    ("12_enfrentamiento", lambda: ui.set_page("Enfrentamiento"), 4000),
    ("13_enfrentamiento_rival", lambda: ui.matchup_view.select(157), 4000),
    ("14_historial", lambda: ui.set_page("Historial"), 4000),
    ("14c_ayuda", lambda: (ui.set_page("Historial"), ui.open_help(), ui.root.after(600, lambda: (ui.help_win.toggle("runas_builds")))), 3500),   # la ayuda abierta con una pregunta desplegada
    ("14b_historial_anio", lambda: (ui.conf.setdefault("folds", {}).__setitem__("hist_wrapped", True), ui.set_page("Historial"), ui.refresh_current(True)), 5000),   # el resumen «Tu año en LoL» desplegado
    ("14c_historial_muertes", lambda: (setattr(__import__("muertes"), "collect", lambda an: [{"x": 11000 + (k * 137) % 1800, "y": 6000 + (k * 311) % 2400, "t": 3 + k * 1.7, "zone": "jungla rival", "phase": __import__("muertes").phase_of(3 + k * 1.7), "exact": k % 4 != 0, "role": "TOP", "game": k % 6} for k in range(20)] + [{"x": 2500 + k * 200, "y": 2500 + k * 150, "t": 6 + k, "zone": "línea", "phase": "temprana", "exact": True, "role": "TOP", "game": k % 6} for k in range(8)]), ui.conf.setdefault("folds", {}).__setitem__("hist_muertes", True), ui.set_page("Historial"), ui.refresh_current(True)), 5000),   # «Dónde mueres» desplegado con muertes inventadas
    ("15_datos", lambda: ui.set_page("Datos"), 4000),
    ("17_inicio_modos", lambda: (ui.set_page("Asesor"), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                                 ui.root.after(900, lambda: ui.idle_secs[6].switch("Modos"))), 3500),
    ("17b_inicio_pl", lambda: (ui.set_page("Asesor"), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                               ui.root.after(900, lambda: (ui.idle_secs[6].switch("Rango y logros"), ui.root.after(400, lambda: ui.idle_secs[6].toggle("lp"))))), 3500),   # la ficha «Tus PL guardados» abierta (gráfico)
    ("17c_pl_hover", lambda: (ui.set_page("Asesor"), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                              ui.root.after(900, lambda: (ui.idle_secs[6].switch("Rango y logros"), ui.root.after(500, lambda: (lambda ch: ch.hover(type("E", (), {"x": int(ch.px(ch.pts[-7]["t"]))})()))(ui.idle_secs[6].lp_chart))))), 3500),   # el cuadro con el campeón, el resultado y los PL de una partida
    ("17d_pl_7_dias", lambda: (ui.set_page("Asesor"), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                        ui.root.after(900, lambda: (ui.idle_secs[6].switch("Rango y logros"), ui.root.after(500, lambda: ui.idle_secs[6].lp_chart.set_range("7 días"))))), 3500),   # el tramo cambia el eje
    ("17e_pl_90_dias", lambda: (ui.set_page("Asesor"), ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                        ui.root.after(900, lambda: (ui.idle_secs[6].switch("Rango y logros"), ui.root.after(500, lambda: ui.idle_secs[6].lp_chart.set_range("90 días"))))), 3500),   # el tramo cambia el eje
    ("18_repertorio", lambda: ui.set_page("Repertorio"), 4500),
    ("18a_repertorio_por_cola", lambda: (ui.set_page("Repertorio"), ui.pool_view.panel.set_scope("Solo/Dúo")), 4000),   # el filtro de un tipo de cola (solo lo guardado)
    ("18b_repertorio_detalle", lambda: (ui.pool_view.panel.set_scope("Grieta (temporada)"), ui.pool_view.panel.__setattr__("dtab", "Partidas"), ui.pool_view.panel.render()), 3000),
    ("19_seleccion_contra_rival", lambda: (push(ses), ui.players(team), ui.root.after(2500, lambda: ui.recs.set_tab("Contra rival"))), 6000),
    ("20_datos_abierto", lambda: (abrir_pliegues(), ui.set_page("Datos"), ui.refresh_current(True)), 5000),
    ("21_historial_filtros", lambda: (ui.set_page("Historial"), ui.refresh_current(True)), 5000),
    *([("22_parche_notas", lambda: (ui.set_page("Parche"), ui.patch_view.set_tab("Notas")), 6000),   # con red real; sin ella enseña el aviso de descarga
       ("23_parche_estadisticas", lambda: ui.patch_view.set_tab("Estadísticas"), 5000),
       ("24_ficha_campeon", lambda: ui.abrir_ficha(85), 25000),
       ("24b_ficha_clics", lambda: ui.root.after(100, clics_de_la_ficha), 9000)] if __import__("parche").ACTIVO else []),   # solo con LOLE_PARCHE=1
    ("22_build_variantes", lambda: (en_partida(), ui.root.after(3500, lambda: pulsar("Variantes"))), 7000),
    ("23_build_situaciones", lambda: pulsar("Situaciones"), 3500),
    ("24_perfil_completo", lambda: (ui.kit.__dict__.update(open_prof={"fake0"}), conf["folds"].update(lobby=True, sel_team=True, team=True),
                                    ui.set_page("Asesor"), push(ses), ui.players(team)), 7000),
    ("25_arena", lambda: push(ses, {"id": 1700, "group": "Arena", "kind": "other"}), 5000),
    ("25b_arena_seleccion", lambda: push(asesor.sanitize_session(arena_ses), {"id": 1740, "group": "Arena", "kind": "other"}), 4000),
    ("25c_arena_partida", lambda: (en_arena(), ui.root.after(900, lambda: ui.live(__import__("live").summarize(__import__("cliente_falso").live_sample(), champs)))), 6000),
    ("26_mayhem", lambda: push(aram, {"id": 2400, "group": "ARAM: Mayhem", "kind": "aram"}, mine=103), 6000),
    ("27_filtros_abiertos", lambda: (ui.set_page("Asesor"), push(ses), ui.players(team),
                                     ui.root.after(2500, lambda: (ui.recs.toggle_filters(), ui.recs.set_filter("clase", "Tanque")))), 6000),
    ("17f_pl_recien_instalado", lambda: (setattr(lpseries, "series", lambda *a, **k: []), setattr(ui.kit, "epoch", ui.kit.epoch + 1), ui.set_page("Asesor"),
                                         ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras."),
                                         ui.root.after(900, lambda: (ui.idle_secs[6].switch("Rango y logros"), ui.root.after(400, lambda: ui.idle_secs[6].toggle("lp"))))), 4000),
    ("16_ajustes", lambda: (ui.set_page("Asesor"), ui.open_dock()), 4500),
    ("16b_ajustes_buscar", lambda: (ui.dock_finder.insert(0, "sonido"), ui.dock_refilter()), 2500),
    ("16c_ajustes_avisos", lambda: (ui.dock_finder.delete(0, "end"), ui.dock_finder.insert(0, "avisos de la partida"), ui.dock_refilter()), 2500),   # los seis interruptores de avisos, cada uno con su ▶
]
def _vivo_alternativas():
    """La compra normal, pero con dos alternativas equivalentes del mismo hueco (inventadas con objetos del catálogo) para ver la fila «O también»."""
    import ui_live
    orig = ui_live._buy_hint
    ids = [i for i in ui.kit.items if 3000 <= i < 3200 and ui.kit.items[i].get("g", 0) >= 2500][:2]
    def con_alternativas(*a, **k):
        r = orig(*a, **k)
        return (tuple(r[:5]) + ([(ids[0], 54.0, 1800), (ids[1], 53.4, 1250)],)) if r else r
    _ORIG_COMPRA.append(orig)
    ui_live._buy_hint = con_alternativas   # se queda puesto hasta el paso siguiente (la captura se hace unos segundos después)
    ui_live._memo.update(snap=None, key=None, val=None)
    import traceback
    ui.root.report_callback_exception = lambda *e: print("CALLBACK:", "".join(traceback.format_exception(*e))[-1500:])
    ui.live(__import__("live").summarize(__import__("cliente_falso").live_sample(), champs))


_ORIG_COMPRA = []


def _restaurar_compra():
    import ui_live
    if _ORIG_COMPRA:
        ui_live._buy_hint = _ORIG_COMPRA.pop()
        ui_live._memo.update(snap=None, key=None, val=None)


def _vivo_apoyo():
    """La misma lectura en vivo, pero siendo apoyo: pone visión a ti y a tu rival, y objetivos claramente en contra."""
    ui.ctx["plan"]["role"] = "SUPPORT"
    snap = __import__("live").summarize(__import__("cliente_falso").live_sample(), champs)
    for p in snap["players"]:
        if p["me"]:
            p["ward"] = 41.0
        elif p["team"] != snap["me_team"]:
            p["ward"] = 28.0
    for k, tm in snap["teams"].items():
        tm.update({"dragons": 0, "heralds": 0, "grubs": 0} if k == snap["me_team"] else {"dragons": 3, "heralds": 1, "grubs": 3, "towers": 4})
    ui.live(snap)


SOLO = [x for x in os.environ.get("LOLE_SOLO", "").split(",") if x]
MAXP = int(os.environ.get("LOLE_PAGINAS", "4"))


def pw_grab(x, y, w, h, widget=None):
    """La ventana de LOL-E con PrintWindow: sale bien aunque otra ventana (p. ej. la de quien mira) la tape; None si no se puede (entonces se usa ImageGrab)."""
    try:
        import ctypes
        from ctypes import wintypes as wt
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        u.GetAncestor.restype = wt.HWND
        hwnd = u.GetAncestor(wt.HWND((widget or ui.root).winfo_id()), 2)
        r = wt.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))
        W, H = r.right - r.left, r.bottom - r.top
        dc = u.GetWindowDC(hwnd)
        mdc = g.CreateCompatibleDC(dc)
        bm = g.CreateCompatibleBitmap(dc, W, H)
        g.SelectObject(mdc, bm)
        u.PrintWindow(hwnd, mdc, 2)

        class BI(ctypes.Structure):
            _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                        ("biSizeImage", wt.DWORD), ("a", wt.LONG), ("b", wt.LONG), ("c", wt.DWORD), ("d", wt.DWORD)]
        bi = BI(ctypes.sizeof(BI), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(W * H * 4)
        g.GetDIBits(mdc, bm, 0, H, buf, ctypes.byref(bi), 0)
        g.DeleteObject(bm)
        g.DeleteDC(mdc)
        u.ReleaseDC(hwnd, dc)
        from PIL import Image
        full = Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1).convert("RGB")
        ox, oy = x - r.left, y - r.top
        return full.crop((ox, oy, ox + w, oy + h))
    except Exception:
        return None


TEXTOS = {}


def textos_visibles(w, out):
    """Los textos que hay en pantalla (también los que quedan fuera por el desplazamiento), en el orden de los elementos."""
    try:
        if not w.winfo_ismapped():
            return
        if w.winfo_class() == "Canvas":
            out += [w.itemcget(i, "text") for i in w.find_all() if w.type(i) == "text" and w.itemcget(i, "state") != "hidden"]
        elif "text" in w.keys() and str(w.cget("text")):
            out.append(str(w.cget("text")))
    except Exception:
        pass
    for hijo in w.winfo_children():
        textos_visibles(hijo, out)


def grab(name):
    if not re.search(r"_p\d+$", name):   # una vez por escena (las demás «páginas» son el mismo contenido desplazado); lo usa comparar_capturas.py
        ui.root.update_idletasks()
        TEXTOS[name] = []
        textos_visibles(ui.root, TEXTOS[name])
        with open(os.path.join(OUT, "textos.json"), "w", encoding="utf-8") as f:
            json.dump(TEXTOS, f, ensure_ascii=False, indent=1)
    if os.environ.get("LOLE_SINFOTO"):   # solo recorrer las pantallas (lo usa comprobar_todo.py): sin guardar imágenes
        ui.root.update_idletasks()
        return
    ui.root.update_idletasks()
    x, y, w, h = ui.root.winfo_rootx(), ui.root.winfo_rooty(), ui.root.winfo_width(), ui.root.winfo_height()
    im = pw_grab(x, y, w, h) or ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    im.save(os.path.join(OUT, name + ".png"))
    hw = getattr(ui, "help_win", None)
    if hw is not None and hw.alive():   # la ventana de ayuda es otra ventana: se guarda aparte
        hw.win.update_idletasks()
        sub = pw_grab(hw.win.winfo_rootx(), hw.win.winfo_rooty(), hw.win.winfo_width(), hw.win.winfo_height(), hw.win)
        if sub is not None:
            sub.save(os.path.join(OUT, name + "_ventana.png"))
    print("capturada", name, w, h, flush=True)


def paginas(name, seguir, n=0):
    """Captura la página visible y baja una pantalla (con algo de solape) hasta el final."""
    cv = ui.body._parent_canvas
    if n == 0 and not name.startswith("10e"):   # la primera captura de cada escena es siempre la parte de arriba (la 10e prueba justo lo contrario)
        cv.yview_moveto(0)
        ui.root.update_idletasks()
    grab(name + ("" if n == 0 else f"_p{n + 1}"))
    a, b = cv.yview()
    if name.startswith("16") and n < 6:   # Ajustes: se pagina el panel, no el cuerpo
        try:
            sc = ui.dock_scroll._parent_canvas
            a, b = sc.yview()
            if b < 0.999:
                sc.yview_moveto(a + (b - a) * 0.9)
                ui.root.after(900, lambda: paginas(name, seguir, n + 1))
                return
        except Exception as e:
            print("ajustes sin paginar:", repr(e), flush=True)
    if b >= 0.999 or n + 1 >= MAXP or name.startswith(("16", "10b")):
        cv.yview_moveto(0)
        ui.root.after(200, seguir)
        return
    cv.yview_moveto(a + (b - a) * 0.9)
    ui.root.after(900, lambda: paginas(name, seguir, n + 1))


def correr(i=0):
    if i >= len(PASOS):
        print("errores:", len(errs), flush=True)
        ui.root.after(300, ui.close)
        return
    name, fn, wait = PASOS[i]
    print(">> paso", name, flush=True)
    try:
        fn()
    except Exception as e:
        errs.append(e); print(f"{name}: FALLA -> {type(e).__name__}: {e}", flush=True)
    if SOLO and not any(name.startswith(s) for s in SOLO):
        ui.root.after(700 if i < 3 else 300, lambda: correr(i + 1))
        return
    ui.root.after(wait, lambda: paginas(name, lambda: correr(i + 1)))


ui.root.after(800, correr)
try:
    ui.root.mainloop()
finally:
    if os.path.exists(PLAN_BAK):
        shutil.move(PLAN_BAK, PLAN)
if errs:
    sys.exit(1)   # el código de salida distingue «recorrido limpio» de «hubo errores»
