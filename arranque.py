"""Arranque de LOL-E: `main` (ventana o consola), la autoprueba del ejecutable, el aviso de error fatal y la salida por consola.

Está aparte de `lol_advisor` porque aquí se importan la ventana y el modo demo; `lol_advisor` (el asesor y el cliente) no debe depender de ninguna pantalla."""
import nucleo
import lol_advisor as core
import asesor
import motor
import json, os, shutil, sys, threading
import history


# ---------- Pantalla 1: consola con colores ----------
ANSI = {"r": "\033[91m", "g": "\033[92m", "y": "\033[93m", "b": "\033[94m", "m": "\033[95m", "c": "\033[96m",
        "d": "\033[90m", "B": "\033[1m", "0": "\033[0m"}


KIND_ANSI = {"good": "g", "bad": "r", "info": "b"}


def paint(txt, *codes):
    return "".join(ANSI[c] for c in codes) + str(txt) + ANSI["0"]


def cbar(frac, width=14, color="g"):
    n = int(round(max(0.0, min(1.0, frac)) * width))
    return paint("█" * n, color) + paint("░" * (width - n), "d")


class ConsoleUI:
    def __init__(self, champs):
        self.champs = champs
        os.system("")  # activa los colores ANSI en la consola de Windows 10

    def stopped(self):
        return False

    def link(self, ok):
        pass

    def players(self, data):
        pass

    def poll_cmd(self):
        return None

    def status(self, text):
        if text:
            print(paint(text, "d"))

    def _clear(self):
        os.system("cls" if os.name == "nt" else "clear")

    def _head(self, rank, form, games):
        racha = " ".join(paint("V", "g", "B") if w else paint("D", "r", "B") for w in form) or "-"
        tilt = paint("  !! 3 derrotas seguidas: cuidado con el tilt", "y", "B") if form[-3:] == [False] * 3 else ""
        return f"{paint(rank or 'Sin rango', 'y', 'B')}  | racha {racha}  | {games} partidas guardadas{tilt}"

    def idle(self, info, msg):
        self._clear()
        print(self._head(info["rank"], info["form"], info["games"]))
        print("\n" + paint(msg, "B"))
        if info["pool"]:
            print("\n" + paint("Tu repertorio de la temporada:", "d"))
            for cid, g, w in info["pool"]:
                wr = w / g
                print(f"  {nucleo.name(cid, self.champs):<14} {cbar(wr, 10, 'g' if wr >= .5 else 'r')} {w}/{g} ({wr:.0%})")

    def _comp(self, st):
        if not st:
            return ""
        tot = st["ad"] + st["ap"] or 1
        line = f"   AD {paint('█' * st['ad'], 'y')}{paint('█' * st['ap'], 'b')} AP   {st['ad']}/{st['ap']}  tanques {st['tanks']}  CC {st['cc']:.1f}"
        return line + (paint(f"  -> {st['tip']}", "y", "B") if st["tip"] else "")

    def show(self, session, r):
        ch = self.champs
        self._clear()
        secs = int(session["timer"].get("adjustedTimeLeftInPhase", 0) / 1000)
        print(self._head(r["rank"], r["form"], r["games"]))
        print(paint(f"\n SELECCIÓN · {session['timer']['phase']} · rol {r['role'] or '?'} · {secs}s al refrescar ", "B", "c"))
        if r["turn"]:
            col = "r" if r["turn"] == "ban" else "g"
            print(paint(f"\n >>> ES TU TURNO DE {'BAN' if r['turn'] == 'ban' else 'PICK'} <<< ", "B", col))
        print("\n" + paint("Aliados ", "g", "B") + (", ".join(nucleo.name(c, ch) for c in r["allies"]) or "-"))
        print(self._comp(r["ally_stats"]))
        print(paint("Rivales ", "r", "B") + (", ".join(nucleo.name(c, ch) for c in r["enemies"]) or "-"))
        print(self._comp(r["enemy_stats"]))
        print(paint("Bans    ", "d", "B") + (", ".join(nucleo.name(c, ch) for c in r["bans"]) or "-"))
        if r["turn"] == "ban" or session["timer"]["phase"] == "PLANNING":
            ideas = ", ".join(f"{n} ({w}/{g})" for n, w, g, _ in r["ban_ideas"])
            print("\n" + paint("Ban sugerido ", "r", "B") + (ideas or paint("sin datos suficientes todavía", "d")))
        print("\n" + paint("RECOMENDADO", "y", "B"))
        best = max((t[0] for t in r["top"]), default=1) or 1
        for i, (sc, cid, why) in enumerate(r["top"], 1):
            tags = "  ".join(paint(w[:1].upper() + w[1:], KIND_ANSI[asesor.why_kind(w)]) for w in why) or paint("encaja con el rol", "d")
            print(f" {paint(i, 'y', 'B')} {paint(f'{nucleo.name(cid, ch):<13}', 'B')} {cbar(sc / best, 14, 'y' if i == 1 else 'b')} {sc:5.1f}  {tags}")


def install_error_hooks():
    """Cualquier error no controlado (en la ventana o en un hilo) queda en el registro en vez de perderse."""
    sys.excepthook = lambda t, v, tb: nucleo.log_exc("Error no controlado", (t, v, tb))
    try:
        threading.excepthook = lambda a: nucleo.log_exc(f"Error en un hilo ({getattr(a.thread, 'name', '?')})", (a.exc_type, a.exc_value, a.exc_traceback))
    except Exception:
        pass


_MUTEX = None


def single_instance():
    """Solo una copia de LOL-E a la vez: si ya hay una abierta, se trae al frente y esta se cierra."""
    global _MUTEX
    try:
        import ctypes
        k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
        _MUTEX = k32.CreateMutexW(None, False, "Local\\LOL-E-instancia-unica")
        if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            hwnd = u32.FindWindowW(None, core.APP_NAME)
            if hwnd:
                u32.ShowWindow(hwnd, 9)  # SW_RESTORE
                u32.SetForegroundWindow(hwnd)
            else:   # la otra copia aún está arrancando (ventana sin crear): sin esto el segundo doble clic parecía no hacer nada
                u32.MessageBoxW(None, "LOL-E ya se está abriendo. Dale unos segundos.", core.APP_NAME, 0x40)
            return False
    except Exception:
        pass
    return True


def fatal(text, reintentar=False):
    """Aviso de error. Con `reintentar`, ofrece «Reintentar» y devuelve True si el usuario lo pide."""
    nucleo.log_error(text)
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk(); root.withdraw()
        if reintentar:
            return bool(messagebox.askretrycancel(core.APP_NAME, text))
        messagebox.showerror(core.APP_NAME, text)
    except Exception:
        print(text)
    return False


def migrate_data():
    """La 1.0 guardaba los datos en LoLAdvisor; ahora la carpeta se llama LOL-E."""
    old = os.path.join(os.environ.get("LOCALAPPDATA", ""), "LoLAdvisor")
    if nucleo.FROZEN and os.path.isdir(old) and not os.path.exists(nucleo.DATA_DIR):
        try:
            shutil.move(old, nucleo.DATA_DIR)
        except Exception:
            nucleo.soft_fail("Mover los datos de la versión antigua")


def seed_cache():
    """Primer arranque: copia los datos que vienen en el instalador (campeones e iconos) para no depender de internet."""
    src = os.path.join(nucleo.HERE, "seed_cache")
    if not os.path.isdir(src):
        return
    for root, _, files in os.walk(src):
        dst = nucleo.ruta(os.path.relpath(root, src))
        os.makedirs(dst, exist_ok=True)
        for f in files:
            if not os.path.exists(os.path.join(dst, f)):
                shutil.copy2(os.path.join(root, f), os.path.join(dst, f))


# módulos de la app que el ejecutable empaquetado debe poder importar (la prueba `ComprobacionDelEmpaquetado` los compara con los archivos de la carpeta)
AUTOTEST_MODULES = ("observador", "estabilidad", "ui_ficha", "guias", "ui_guias", "stats", "ui_semana", "ui_resumen_inicio", "ui_aspecto", "gui_aspecto", "ui_history_resumen", "ui_recs_listas", "ui_patch_entradas", "ui_analysis_util", "ui_analysis_graficos", "ui_analysis_tablas", "ui_duo", "ui_contrarrestos", "ui_stats", "analysis", "aram_builds", "augments", "auto_view", "avisos", "ayuda", "backfill", "builds", "calibrar", "claves", "contratos", "draft5", "demo_cliente", "demo_data", "danio", "demo_mode", "duo", "form", "gui", "guide", "history", "items", "itemset", "learn", "live", "lol_advisor", "lpseries", "matchups", "meta", "migraciones", "modos", "motor", "muertes", "nucleo", "arranque", "asesor", "cliente_lcu", "ui_section", "ui_recs", "ui_inicio", "ui_seleccion", "ui_parche_tarjetas", "gui_dock", "gui_eventos", "gui_updates", "gui_sonido", "gui_vivo", "novedades", "opgg_builds", "pantallas", "params", "pistas", "uso", "ui_uso", "reclog", "itemtext", "relato", "parche", "parche_stats", "patrones", "plan_partida", "players", "randomizer", "recurso", "readycheck", "rivals", "runes", "runesend", "safeio", "sesion", "shopping", "sounds", "spellsend", "line_art", "synergy", "temas", "tour", "trends", "ui_analysis", "ui_aram", "ui_build", "ui_claves", "ui_controles", "ui_data", "ui_draft", "ui_game", "ui_guide", "ui_help", "ui_history", "ui_imagenes", "ui_kit", "ui_live", "ui_lp", "ui_matchup", "ui_mayhem", "ui_opp", "ui_patch", "ui_patch_estadisticas", "ui_player", "ui_pool", "ui_rail", "ui_random", "ui_sections", "ui_vistazo", "ui_vs", "updater", "version", "wrapped")


def autotest():
    """Comprobación del EJECUTABLE empaquetado (`LOL-E.exe --autotest`): que se importan todos los módulos, que están los recursos (iconos, fuentes, claves, certificados)
    y que Tk arranca. Lo ejecuta `publicar.py` antes de dar nada por publicable: un módulo o archivo que falta solo en el paquete no se ve ejecutando el código fuente.
    Devuelve la lista de fallos (vacía si todo bien) y la deja también en un archivo de la carpeta temporal (el ejecutable no tiene consola)."""
    fallos = []
    for m in AUTOTEST_MODULES:
        try:
            __import__(m)
        except Exception as e:
            fallos.append(f"módulo {m}: {type(e).__name__} {e}")
    try:
        import ui_kit, certifi
        for parts in (("icon.png",), ("icon.ico",), ("claves.json",)):
            if not os.path.exists(ui_kit.res(*parts)):
                fallos.append("falta el recurso " + "/".join(parts))
        fonts = ui_kit.res("fonts")
        if not os.path.isdir(fonts) or not os.listdir(fonts):
            fallos.append("faltan las fuentes")
        json.load(open(ui_kit.res("claves.json"), encoding="utf-8"))
        import guias
        if not guias.campeones():
            fallos.append("faltan las guías de campeón (assets/guias)")
        if not os.path.exists(certifi.where()):
            fallos.append("faltan los certificados (certifi)")
    except Exception as e:
        fallos.append(f"recursos: {type(e).__name__} {e}")
    try:
        import tkinter
        r = tkinter.Tk()
        r.withdraw()
        r.destroy()
    except Exception as e:
        fallos.append(f"Tk no arranca: {type(e).__name__} {e}")
    try:
        import tempfile
        with open(os.path.join(tempfile.gettempdir(), "lole_autotest.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(fallos) if fallos else "BIEN")
    except OSError:
        pass
    return fallos


def main():
    sys.modules.setdefault("lol_advisor", sys.modules[__name__])
    if "--autotest" in sys.argv:
        sys.exit(1 if autotest() else 0)  # si se lanza como script, que gui.py comparta este modulo
    if "--demo" in sys.argv:   # la demostración: la app con datos inventados, en otra ventana y sin tocar los datos reales
        install_error_hooks()
        core.install_certs()
        import demo_mode
        lessons = [x for a in sys.argv if a.startswith("--leccion=") for x in a.split("=", 1)[1].split(",") if x]
        demo_mode.run(os.environ.get("LOLE_DEMO_SCENE") or None, lessons)
        return
    if "--consola" not in sys.argv and not single_instance():
        return
    install_error_hooks()
    core.install_certs()
    migrate_data()
    nucleo.empezar_sesion()
    seed_cache()
    core.check_schema()
    history.load_account(nucleo.CACHE)   # sin cliente se enseña el historial de la última cuenta vista
    nucleo.diag(f"--- {core.APP_NAME} {core.APP_VERSION} arranca ---")
    threading.Thread(target=core.prune_cache, daemon=True).start()
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass
    conf = nucleo.load_conf()
    while True:
        try:
            champs = core.load_champions()
            break
        except SystemExit as e:
            if not fatal(f"{e}\n\nComprueba tu conexión a internet la primera vez que abras la aplicación.", reintentar=True):
                return
    ui = None
    if "--consola" not in sys.argv:
        try:
            from gui import GUI
            ui = GUI(conf, champs)
        except Exception as e:
            nucleo.log_error(f"No se pudo abrir la ventana: {type(e).__name__}: {e}")
            if nucleo.FROZEN:   # el .exe va sin consola (--windowed): seguir «en consola» dejaba un proceso invisible que, además, impedía abrir otro LOL-E
                fatal(f"LOL-E no ha podido abrir su ventana ({type(e).__name__}: {e}).\n\nEl detalle queda en el registro de errores de la carpeta de datos de LOL-E (error.log). "
                      "Cierra y vuelve a abrir el programa; si sigue igual, envía ese archivo.")
                nucleo.terminar_sesion()
                return
            print(f"No he podido abrir la ventana ({e}); uso la consola.")
    if ui is None:
        print(f"{len(champs)} campeones cargados. Esperando al cliente de LoL…")
        motor.run(conf, champs, ConsoleUI(champs))
        nucleo.terminar_sesion()
        return
    threading.Thread(target=motor.run, args=(conf, champs, ui), daemon=True).start()
    ui.root.mainloop()
    nucleo.terminar_sesion()


if __name__ == "__main__":
    main()
