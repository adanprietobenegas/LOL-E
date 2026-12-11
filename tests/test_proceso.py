"""Estructura del código, documentación, versiones y publicación."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class PreparacionDeLaPublicacion(unittest.TestCase):
    def test_notas_de_la_publicacion_salen_de_novedades_y_dicen_lo_no_probado(self):
        import publicar
        e = {"v": "9.9.9", "titulo": "Un título", "items": [("arreglo", "Arregla algo."), ("nuevo", "Añade algo.")]}
        t = publicar.notas_markdown(e, "el flujo de una partida completa.")
        self.assertTrue(t.startswith("Un título.\n\n- **Arreglo:** Arregla algo.\n- **Nuevo:** Añade algo.\n"))
        self.assertIn("instala esta a mano una vez", t)
        self.assertTrue(t.rstrip().endswith("Sin probar todavía: el flujo de una partida completa."))
        for tipo, _ in __import__("novedades").NOTES[0]["items"]:           # todos los tipos reales tienen etiqueta propia
            self.assertIn(tipo, publicar.TIPOS)

    def test_los_archivos_de_release_se_verifican(self):
        import hashlib, publicar
        rel = tempfile.mkdtemp()
        self.assertTrue(publicar.problemas_de_artefactos(rel, "1.0.0"))                  # no hay nada
        exe = os.path.join(rel, "Instalar-LOL-E-1.0.0.exe")
        open(exe, "wb").write(b"x" * 6_000_000)
        open(os.path.join(rel, "LOL-E-1.0.0.zip"), "wb").write(b"z")
        info = {"version": "1.0.0", "url": "https://github.com/a/b/releases/latest/download/Instalar-LOL-E-1.0.0.exe",
                "sha256": hashlib.sha256(open(exe, "rb").read()).hexdigest()}
        json.dump(info, open(os.path.join(rel, "latest.json"), "w"))
        self.assertEqual(publicar.problemas_de_artefactos(rel, "1.0.0"), [])
        json.dump({**info, "sha256": "0" * 64}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertIn("la huella SHA-256 de latest.json no es la del instalador", publicar.problemas_de_artefactos(rel, "1.0.0"))
        json.dump({**info, "version": "0.9.0"}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertTrue(any("latest.json dice 0.9.0" in m for m in publicar.problemas_de_artefactos(rel, "1.0.0")))
        json.dump({**info, "url": "https://github.com/a/b/releases/latest/download/Instalar-LOL-E-0.9.0.exe"}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertTrue(any("no apunta al instalador" in m for m in publicar.problemas_de_artefactos(rel, "1.0.0")))


class ConstruccionDeLaVersion(unittest.TestCase):
    """`build_release.py` con las herramientas simuladas y TODAS sus carpetas en temporales: no toca `release/`."""

    def construir(self, falla):
        import contextlib, io
        from unittest import mock
        import build_release as br
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        rel, tmp, datos = os.path.join(d, "release"), os.path.join(d, "tmp"), os.path.join(d, "cache")
        os.makedirs(os.path.join(datos, "icons"))
        os.makedirs(rel)
        for f in ("champions.json", "meraki.json"):
            open(os.path.join(datos, f), "w").write("{}")
        open(os.path.join(rel, "anterior.txt"), "w").write("la versión de antes")

        def herramienta(cmd):
            if cmd[0] == "iscc":
                if falla:
                    raise RuntimeError("Inno Setup ha fallado")
                open(os.path.join(tmp, f"Instalar-LOL-E-{br.VER}.exe"), "wb").write(b"x")

        with mock.patch.object(br, "REL", rel), mock.patch.object(br, "TMP", tmp), mock.patch.object(br, "USER_DATA", datos), \
                mock.patch.object(br, "ISCC", "iscc"), mock.patch.object(br, "run", herramienta), contextlib.redirect_stdout(io.StringIO()):
            br.main()
        return rel

    def test_se_sustituye_la_carpeta_cuando_todo_sale_bien(self):
        import build_release as br
        rel = self.construir(falla=False)
        self.assertEqual(sorted(os.listdir(rel)),
                         sorted([f"LOL-E {br.VER}", f"LOL-E-{br.VER}.zip", f"Instalar-LOL-E-{br.VER}.exe", "latest.json"]))

    def test_un_fallo_a_medias_conserva_la_version_anterior(self):
        from unittest import mock
        rmtree, borradas = shutil.rmtree, []
        with mock.patch.object(shutil, "rmtree", lambda p, *a, **k: (borradas.append(os.path.basename(p)), rmtree(p, *a, **k))):
            with self.assertRaises(RuntimeError):
                self.construir(falla=True)
        self.assertNotIn("release", borradas)


class ComprobacionDelEmpaquetado(unittest.TestCase):
    def test_la_lista_de_modulos_de_la_autoprueba_es_la_de_la_carpeta(self):
        import glob
        excluidos = {"app", "build_release", "make_icon", "make_icon_options", "make_icon_options2", "make_icon_options3"}
        en_carpeta = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(os.path.dirname(core.__file__), "*.py"))} - excluidos
        self.assertEqual(sorted(arranque.AUTOTEST_MODULES), sorted(en_carpeta))   # un módulo nuevo debe entrar en la lista (y así se prueba en el ejecutable)

    def test_todo_modulo_de_la_autoprueba_entra_en_el_ejecutable(self):
        """PyInstaller solo mete lo que se importa desde `app.py`: lo demás hay que declararlo con `--hidden-import` en `build_release.py`."""
        import ast, re
        raiz = os.path.dirname(core.__file__)
        modulos = set(arranque.AUTOTEST_MODULES) | {"app"}
        with open(os.path.join(raiz, "build_release.py"), encoding="utf-8") as f:
            declarados = set(re.findall(r'"--hidden-import", "(\w+)"', f.read()))
        vistos, pendientes = set(), ["app", *declarados]
        while pendientes:
            m = pendientes.pop()
            if m in vistos or m not in modulos:
                continue
            vistos.add(m)
            with open(os.path.join(raiz, m + ".py"), encoding="utf-8") as f:
                for n in ast.walk(ast.parse(f.read())):
                    if isinstance(n, ast.Import):
                        pendientes += [a.name.split(".")[0] for a in n.names]
                    elif isinstance(n, ast.ImportFrom) and n.module:
                        pendientes.append(n.module.split(".")[0])
        self.assertEqual(sorted(set(arranque.AUTOTEST_MODULES) - vistos), [], "añádelo con --hidden-import en build_release.py")

    @unittest.skipIf(os.environ.get("LOLE_SIN_VENTANAS"), "necesita Tk: no se abre nada mientras se juega")
    def test_la_autoprueba_pasa_desde_el_codigo_fuente(self):
        self.assertEqual(arranque.autotest(), [])


class EstructuraDelCodigo(unittest.TestCase):
    """Guardas de arquitectura (ver docs/GRANDES_CAMBIOS.md): los módulos de datos no dependen de la ventana y no hay ciclos de imports nuevos.
    Las listas de excepciones son lo que había al hacer el orden; solo deben encogerse."""
    UI_Y_ARRANQUE = {"app", "gui", "arranque", "demo_mode", "tour", "novedades", "pistas", "temas", "wrapped", "ui_kit"}   # excepciones de hoy (pantalla o arranque, o con partes de pantalla por separar)
    CICLOS_CONOCIDOS = [["temas", "ui_kit"]]

    @staticmethod
    def grafo():
        import ast
        mods = {os.path.splitext(f)[0] for f in os.listdir(ROOT) if f.endswith(".py")}
        g, tk = {}, {}
        for m in mods:
            tree = ast.parse(open(os.path.join(ROOT, m + ".py"), encoding="utf-8-sig").read())
            g[m], tk[m] = set(), set()
            for n in ast.walk(tree):
                names = [a.name for a in n.names] if isinstance(n, ast.Import) else ([n.module] if isinstance(n, ast.ImportFrom) and n.module and not n.level else [])
                for x in names:
                    if x in mods and x != m:
                        g[m].add(x)
                    if x.split(".")[0] in ("tkinter", "customtkinter"):
                        tk[m].add(x)
        return g, tk

    def test_los_modulos_de_datos_no_importan_la_ventana(self):
        g, tk = self.grafo()
        for m, deps in sorted(g.items()):
            if m.startswith(("ui_", "gui_")) or m in self.UI_Y_ARRANQUE:
                continue
            malos = sorted(d for d in deps if d.startswith(("ui_", "gui_")) or d in ("gui", "arranque", "demo_mode")) + sorted(tk[m])
            self.assertEqual(malos, [], f"{m} es de datos y no puede importar la ventana: {malos}")

    # Tamaño: ningún módulo pasa de 800 líneas, salvo estos, que no pueden crecer más del margen (al tocarlos, mejor sacar algo a otro archivo; ver docs/GRANDES_CAMBIOS.md).
    LIMITES = {"gui.py": 1450, "ui_seleccion.py": 700,
               "ui_inicio.py": 520, "ui_build.py": 950, "analysis.py": 850, "asesor.py": 840}

    def test_ningun_modulo_crece_sin_control(self):
        for f in sorted(os.listdir(ROOT)):
            if f.endswith(".py"):
                n = len(open(os.path.join(ROOT, f), encoding="utf-8-sig").read().splitlines())
                self.assertLessEqual(n, self.LIMITES.get(f, 800), f"{f} tiene {n} líneas: sácale una parte a otro módulo antes de seguir creciendo")

    # Capas: un módulo solo importa de capas más bajas. 0 = base (nucleo, safeio, modos, params) · datos y lógica · pantalla (ui_*, tour, novedades…) · ventana (gui, gui_*) · arranque (app, arranque, demo_mode).
    BASE = {"nucleo", "safeio", "modos", "params", "version"}
    PANTALLA = {"tour", "novedades", "pistas", "temas", "wrapped"}
    DATOS_QUE_IMPORTAN_EL_MOTOR = {"itemset", "opgg_builds", "runesend", "spellsend", "stats"}   # excepciones de hoy: solo deben encogerse

    def test_capas_del_codigo(self):
        g, _tk = self.grafo()
        pantalla = lambda m: m.startswith("ui_") or m in self.PANTALLA
        ventana = lambda m: m == "gui" or m.startswith("gui_")
        arranque = {"app", "arranque", "demo_mode"}
        errores = []
        for m, deps in sorted(g.items()):
            if m in self.BASE and deps - self.BASE:
                errores.append(f"{m} es base y no puede importar {sorted(deps - self.BASE)}")
            if pantalla(m) and any(ventana(d) or d in arranque for d in deps):
                errores.append(f"{m} es de pantalla y no puede importar la ventana ni el arranque: {sorted(d for d in deps if ventana(d) or d in arranque)}")
            if m.startswith("gui_") and deps & {"gui", "arranque", "app"}:
                errores.append(f"{m} es un trozo de la ventana y no puede importar {sorted(deps & {'gui', 'arranque', 'app'})}")
            if m not in ("app", "arranque") and deps & {"arranque", "app"}:
                errores.append(f"{m} importa el arranque")
            datos = not (pantalla(m) or ventana(m) or m in arranque or m in ("lol_advisor", "motor", "build_release") or m.startswith("make_icon"))
            if datos and "lol_advisor" in deps and m not in self.DATOS_QUE_IMPORTAN_EL_MOTOR:
                errores.append(f"{m} es de datos y no puede importar lol_advisor (el motor)")
        self.assertEqual(errores, [])

    def test_no_hay_ciclos_de_imports_nuevos(self):
        g, _tk = self.grafo()
        idx, low, st, on, out, c = {}, {}, [], set(), [], [0]

        def sc(v):
            idx[v] = low[v] = c[0]
            c[0] += 1
            st.append(v)
            on.add(v)
            for w in g[v]:
                if w not in idx:
                    sc(w)
                    low[v] = min(low[v], low[w])
                elif w in on:
                    low[v] = min(low[v], idx[w])
            if low[v] == idx[v]:
                comp = []
                while True:
                    w = st.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    out.append(sorted(comp))
        for v in sorted(g):
            if v not in idx:
                sc(v)
        self.assertEqual(sorted(out), self.CICLOS_CONOCIDOS, "ciclo de imports nuevo (se cuentan también los imports dentro de funciones)")


class Documentacion(unittest.TestCase):
    """El punto de partida de las conversaciones nuevas (docs/CONTINUAR.md) no puede quedarse atrás: estas pruebas fallan si no se actualiza."""
    def leer(self, nombre):
        return open(os.path.join(ROOT, "docs", nombre), encoding="utf-8").read()

    def test_continuar_menciona_la_version_del_codigo(self):
        self.assertIn(core.APP_VERSION, self.leer("CONTINUAR.md"),
                      f"docs/CONTINUAR.md no menciona la versión {core.APP_VERSION}: actualiza su sección «Estado» y su registro")

    def test_todas_las_herramientas_estan_en_la_tabla(self):
        txt = self.leer("CONTINUAR.md")
        for f in sorted(os.listdir(os.path.join(ROOT, "herramientas"))):
            if f.endswith(".py") and not f.startswith("_"):
                self.assertIn(f, txt, f"herramientas/{f} no aparece en docs/CONTINUAR.md (sección «Herramientas»)")

    def test_los_documentos_de_contexto_existen_y_tienen_fecha(self):
        for nombre in ("CONTINUAR.md", "PLAN_DE_FUTURO.md", "HISTORIAL_DE_SESIONES.md"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", nombre)), nombre)
        self.assertRegex(self.leer("CONTINUAR.md"), r"Última actualización: \d{1,2}/\d{1,2}/\d{4}")
        self.assertRegex(self.leer("PLAN_DE_FUTURO.md"), r"Actualizado el \d{1,2}/\d{1,2}/\d{4}")

    def test_el_estado_dice_que_version_esta_publicada(self):
        self.assertRegex(self.leer("CONTINUAR.md"), r"Publicado en GitHub: \*{0,2}\d+\.\d+\.\d+")

    def test_el_leeme_del_zip_no_fija_una_version(self):
        """Va dentro del zip de cada versión: un número escrito a mano se queda viejo (decía 1.11.2 en la 1.37)."""
        import re
        self.assertNotRegex(self.leer("LEEME_PRIMERO.txt"), r"1\.\d{1,2}\.\d{1,2}")

    def test_la_guia_visual_y_el_empaquetado_usan_las_mismas_imagenes(self):
        import re
        plantilla = self.leer("guia.template.html")
        claves = set(re.findall(r"\{\{(IMG_[A-Z]+)\}\}", plantilla))
        empaquetado = open(os.path.join(ROOT, "build_release.py"), encoding="utf-8").read()
        pares = dict(re.findall(r'\("(IMG_[A-Z]+)", "(\w+)"\)', empaquetado))
        self.assertEqual(claves, set(pares), "las imágenes de guia.template.html y las de build_release.py no coinciden")
        for imagen in pares.values():
            self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", "img", imagen + ".png")), f"falta docs/img/{imagen}.png")


class Versiones(unittest.TestCase):
    def test_la_version_tiene_notas_y_documentacion(self):
        import novedades
        v = core.APP_VERSION
        self.assertEqual(novedades.NOTES[0]["v"], v)
        for n in novedades.NOTES:
            for tipo, texto in n["items"]:
                self.assertIn(tipo, novedades.TIPOS)
                self.assertTrue(texto.strip())
        notas = open(os.path.join(ROOT, "docs", "NOTAS_DE_VERSION.txt"), encoding="utf-8").read()
        self.assertIn(f"VERSIÓN {v}", notas)

    def test_latest_json_coincide_si_existe(self):
        p = os.path.join(ROOT, "release", "latest.json")
        if os.path.exists(p):
            self.assertEqual(json.load(open(p, encoding="utf-8"))["version"], core.APP_VERSION)


class InformeDePartida(unittest.TestCase):
    """`herramientas/informe_partida.py` lee el diagnóstico de una partida y dice qué salió bien y qué merece mirarse."""
    def cargar(self):
        sys.path.insert(0, os.path.join(ROOT, "herramientas"))
        import informe_partida
        return informe_partida

    L = ["2026-12-10 20:00:00  --- LOL-E 1.40.0 arranca ---", "2026-12-10 20:01:00  Fase: ReadyCheck -> ChampSelect",
         "2026-12-10 20:01:02  Selección pintada: primera tarjeta a los 0.4 s, entera a los 0.9 s",
         "2026-12-10 20:20:00  Aviso sonoro: Dragón (minuto 5:00)", "2026-12-10 20:40:00  Partida terminada: 900 (cola 420), esperas 0",
         "2026-12-10 20:40:05  Variación de PL (solo): +20 PL, ahora EMERALD 40 PL"]

    def test_una_partida_sana_sale_en_bien(self):
        ip = self.cargar()
        out = ip.analizar(ip.cortar(self.L), "1.40.0", completo=self.L)
        self.assertFalse([t for e, t in out if e == ip.OJO], out)
        self.assertTrue(any("Dragón" in t for e, t in out))

    def test_lo_lento_y_los_errores_se_marcan(self):
        ip = self.cargar()
        lineas = self.L + ["2026-12-10 20:40:07  Evento «analysis» tardó 6.2 s en la ventana", "2026-12-10 20:40:08  Resumen de la partida pintado en 4.1 s",
                           "2026-12-10 20:40:09  Sin análisis de la partida 900 a la primera: se reintenta una vez"]
        out = ip.analizar(ip.cortar(lineas), "1.39.0", completo=lineas, errores=["2026-12-10 20:41:00 Traceback algo"])
        malos = " ".join(t for e, t in out if e == ip.OJO)
        for clave in ("Versión en marcha", "Eventos lentos", "Resumen tarda", "reintentó", "error.log"):
            self.assertIn(clave, malos)

    def test_corta_desde_la_ultima_seleccion(self):
        ip = self.cargar()
        antes = ["2026-12-10 18:00:00  Fase: ReadyCheck -> ChampSelect", "2026-12-10 18:01:00  Evento «x» tardó 9.0 s en la ventana"]
        self.assertNotIn("Evento", " ".join(ip.cortar(antes + self.L)))


class HigieneDelRepositorio(unittest.TestCase):
    """Dos protecciones baratas: ningún nombre sin definir (un `import` perdido al mover código) y ningún dato personal en un repositorio público."""
    def test_sin_nombres_sin_definir(self):
        import nombres
        self.assertEqual(nombres.revisar(), [], "python herramientas/nombres.py lo detalla")

    def test_el_comprobador_de_nombres_detecta_lo_que_debe(self):
        import nombres
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "a.py"), "w") as f:
                f.write("X = 1\n")
            with open(os.path.join(d, "b.py"), "w") as f:
                f.write("import a\nclass C:\n    k = 1\n    def m(self):\n        return a.X, a.Y, nada, k, hasattr(a, 'W'), getattr(a, 'Z', 0), getattr(a, 'PUESTO', 0)\n")
            with open(os.path.join(d, "c.py"), "w") as f:
                f.write("import a as otro\notro.PUESTO = True\n")   # lo que otro módulo asigna desde fuera no es un error
            with open(os.path.join(d, "d.py"), "w") as f:
                f.write("def f():\n    from a import X, Q\n    return X, Q\n")
            msgs = sorted(m for _, _, m in nombres.revisar(d))
            self.assertEqual(msgs, ["a no define «Q»", "a no define «W»", "a no define «Y»", "a no define «Z»", "nombre sin definir: k",
                                    "nombre sin definir: nada"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_sin_datos_personales_en_lo_que_se_sube(self):
        import re, subprocess
        r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("no es un repositorio de git")
        patrones = {"ruta de usuario de Windows": re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!<|usuario|tu_|Public|%|\{)[\w.-]+", re.I),
                    "correo": re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.I),
                    "identificador de cuenta (UUID)": re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)}
        permitidos = {"B3A94D1E-52C7-4F08-8E6B-1D7A0C9F4E25",   # AppId del instalador
                      "3F2B9C1E-8A47-4D3B-9E60-1A2B3C4D5E6F"}   # ejemplo del manual del servidor
        hallazgos = []
        for f in r.stdout.split("\n"):
            if not f.endswith((".py", ".md", ".txt", ".json", ".iss", ".bat", ".toml", ".yml", ".cfg", ".sh")) or f.startswith("tests/fixtures/"):
                continue
            try:
                with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                    t = fh.read()
            except (OSError, UnicodeDecodeError):
                continue
            for que, p in patrones.items():
                for m in p.finditer(t):
                    if m.group(0).upper() not in permitidos:
                        hallazgos.append(f"{f}: {que}")
        self.assertEqual(sorted(set(hallazgos)), [], "datos personales en archivos que se suben")


class AjustesDeclarados(unittest.TestCase):
    """Todo lo que el código lee o escribe en `conf` con una clave fija está declarado en DEFAULT_CONF (o es de ejecución: «_x», «weights»)."""
    def test_ninguna_clave_sin_declarar(self):
        import ast, glob
        sin = {}
        for f in sorted(glob.glob(os.path.join(ROOT, "*.py"))):
            with open(f, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for n in ast.walk(tree):
                recv = key = None
                if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
                    recv, key = n.value, n.slice.value
                elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop", "setdefault")
                      and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                    recv, key = n.func.value, n.args[0].value
                name = recv.id if isinstance(recv, ast.Name) else recv.attr if isinstance(recv, ast.Attribute) else None
                if key and name in ("conf", "_conf") and key not in nucleo.DEFAULT_CONF and not key.startswith("_") and key != "weights":
                    sin.setdefault(key, []).append(f"{os.path.basename(f)}:{n.lineno}")
        self.assertEqual(sin, {}, "claves de conf sin declarar en nucleo.DEFAULT_CONF")


class DatosAislados(unittest.TestCase):
    """Las pruebas no tocan los datos reales del usuario (ajustes y caché) ni usan la red."""
    def test_las_pruebas_viven_en_una_carpeta_temporal(self):
        real = os.path.join(ROOT, "cache")
        self.assertNotEqual(os.path.normcase(nucleo.CACHE), os.path.normcase(real))
        self.assertTrue(os.path.isfile(nucleo.ruta("champions.json")))

    def test_datos_en_cambia_y_restaura(self):
        antes = (nucleo.DATA_DIR, nucleo.CACHE, nucleo.CONF_FILE)
        with nucleo.datos_en(os.path.join(ROOT, "x")):
            self.assertEqual(nucleo.CACHE, os.path.join(ROOT, "x", "cache"))
            self.assertEqual(nucleo.CONF_FILE, os.path.join(ROOT, "x", "config.json"))
            self.assertEqual(nucleo.ruta("a", "b.json"), os.path.join(ROOT, "x", "cache", "a", "b.json"))
        self.assertEqual((nucleo.DATA_DIR, nucleo.CACHE, nucleo.CONF_FILE), antes)

    def test_sin_red(self):
        with self.assertRaises(urllib.error.URLError):
            core.http_json("https://ddragon.leagueoflegends.com/api/versions.json")

    def test_variable_de_entorno_para_la_carpeta_de_datos(self):
        import subprocess
        d = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, "-c", "import nucleo; print(nucleo.CACHE)"], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "LOLE_DATA_DIR": d})
        self.assertEqual(r.stdout.strip(), os.path.join(d, "cache"), r.stderr)
        shutil.rmtree(d, ignore_errors=True)


class SubirVersion(unittest.TestCase):
    """`herramientas/subir_version.py`: una sola orden cambia la versión y deja el esqueleto de las notas."""
    def copia(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "docs"))
        for rel in ("version.py", "novedades.py", os.path.join("docs", "NOTAS_DE_VERSION.txt")):
            shutil.copy(os.path.join(ROOT, rel), os.path.join(d, rel))
        return d

    def leer(self, d, *p):
        with open(os.path.join(d, *p), encoding="utf-8") as f:
            return f.read()

    def test_sube_la_version_y_deja_el_esqueleto(self):
        import ast, subir_version
        d = self.copia()
        subir_version.subir("99.0.0", "Una versión 'de prueba'", raiz=d, fecha="1 de enero de 2030")
        self.assertIn('APP_VERSION = "LOL-E", "99.0.0"', self.leer(d, "version.py"))
        arbol = ast.parse(self.leer(d, "novedades.py"))   # sigue siendo Python válido
        notas = next(n.value for n in arbol.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "NOTES")
        primera = ast.literal_eval(notas.elts[0])
        self.assertEqual((primera["v"], primera["titulo"], primera["items"]), ("99.0.0", "Una versión 'de prueba'", [("mejora", "PENDIENTE")]))
        self.assertIn("VERSIÓN 99.0.0   (1 de enero de 2030)", self.leer(d, "docs", "NOTAS_DE_VERSION.txt").split("VERSIÓN " + core.APP_VERSION)[0])

    def test_rechaza_una_version_que_no_vale_sin_tocar_nada(self):
        import subir_version
        d = self.copia()
        antes = self.leer(d, "version.py"), self.leer(d, "novedades.py")
        for mala in ("1.2", "v9.0.0", "0.0.1", core.APP_VERSION):
            with self.assertRaises(ValueError, msg=mala):
                subir_version.subir(mala, "x", raiz=d)
        self.assertEqual((self.leer(d, "version.py"), self.leer(d, "novedades.py")), antes)

    def test_la_version_actual_no_tiene_notas_pendientes(self):
        import novedades
        actual = next(n for n in novedades.NOTES if n["v"] == core.APP_VERSION)
        self.assertNotIn("PENDIENTE", [t for _, t in actual["items"]], "escribe las novedades de esta versión antes de publicar")
        with open(os.path.join(ROOT, "docs", "NOTAS_DE_VERSION.txt"), encoding="utf-8") as f:
            self.assertNotIn("  · PENDIENTE", f.read())


class CompararCapturas(unittest.TestCase):
    """`herramientas/comparar_capturas.py`: lo que cambia entre dos recorridos de pantallas."""

    def test_los_relojes_no_cuentan(self):
        import comparar_capturas as c
        self.assertEqual(c.diferencias_de_texto({"a": ["Quedan 0:27", "hace 3 min"]}, {"a": ["Quedan 0:12", "hace 9 min"]}), {})

    def test_dice_que_escena_y_que_texto(self):
        import comparar_capturas as c
        d = c.diferencias_de_texto({"a": ["Inicio", "Tu build"], "b": ["igual"]}, {"a": ["Inicio", "Tus runas"], "b": ["igual"]})
        self.assertEqual(d, {"a": ["-Tu build", "+Tus runas"]})

    def test_marca_los_pixeles_distintos(self):
        import comparar_capturas as c
        from PIL import Image
        a, b = Image.new("RGB", (10, 10), (0, 0, 0)), Image.new("RGB", (10, 10), (0, 0, 0))
        b.putpixel((1, 1), (255, 255, 255))
        ra, rb = nucleo.ruta("a.png"), nucleo.ruta("b.png")
        a.save(ra)
        b.save(rb)
        fraccion, junta = c.diferencia_de_imagen(ra, rb)
        self.assertEqual((fraccion, junta.size), (0.01, (46, 10)))
        self.assertEqual(c.diferencia_de_imagen(ra, ra), (0.0, None))


class ComprobarTodo(unittest.TestCase):
    """`herramientas/comprobar_todo.py`: qué pasos se ejecutan y cuándo se para (sin lanzar ninguno)."""

    def correr(self, malos, paralelo):
        import comprobar_todo as c, contextlib, io
        hechos = []

        def falso(paso, extra=None):
            hechos.append(paso.nombre)
            return paso.nombre not in malos, 0.0, ["x"]
        with contextlib.redirect_stdout(io.StringIO()):
            fallidos = c.correr(c.carriles(), paralelo, ejecutar=falso)
        return hechos, fallidos

    def test_en_serie_se_para_al_primer_fallo(self):
        hechos, fallidos = self.correr({"Pruebas unitarias"}, False)
        self.assertEqual((hechos, fallidos), (["Pruebas unitarias"], ["Pruebas unitarias"]))

    def test_en_paralelo_los_otros_carriles_siguen(self):
        import comprobar_todo as c
        hechos, fallidos = self.correr({"Pruebas unitarias"}, True)
        self.assertEqual(fallidos, ["Pruebas unitarias"])
        otros = [p.nombre for g in c.carriles() if g[0].nombre != "Pruebas unitarias" for p in g]
        self.assertEqual(sorted(hechos), sorted(otros + ["Pruebas unitarias"]))   # su carril se para; los demás, no

    def test_todos_los_pasos_existen(self):
        import comprobar_todo as c
        for g in c.carriles():
            for p in g:
                self.assertTrue(os.path.exists(os.path.join(ROOT, "herramientas", p.script)), p.script)
        self.assertEqual([p.script for g in c.carriles(rapido=True) for p in g], ["tests_unitarios.py", "capturas.py"])
