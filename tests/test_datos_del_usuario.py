"""Datos del usuario, privacidad, diagnóstico y actualizaciones."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class ActualizacionAutomatica(unittest.TestCase):
    def test_instalacion_sin_ventanas_y_activada_por_defecto(self):
        import inspect, updater
        self.assertIn("/VERYSILENT", inspect.getsource(updater.install))
        self.assertTrue(nucleo.DEFAULT_CONF["auto_update"] and nucleo.DEFAULT_CONF["auto_install"])

    def test_una_instalacion_nueva_no_ve_las_novedades_de_una_version_que_no_tuvo(self):
        tmp = tempfile.mkdtemp()
        orig, orig_save = nucleo.CONF_FILE, nucleo.save_conf
        nucleo.CONF_FILE = os.path.join(tmp, "config.json")
        nucleo.save_conf = lambda c: None
        try:
            conf = nucleo.load_conf()
            self.assertTrue(conf["tour_pending"])
            self.assertEqual(conf["notes_seen"], nucleo.APP_VERSION)                 # no saltan encima de la oferta del recorrido
        finally:
            nucleo.CONF_FILE, nucleo.save_conf = orig, orig_save

    def test_una_config_editada_a_mano_con_tipos_raros_no_impide_abrir(self):
        tmp = tempfile.mkdtemp()
        orig = nucleo.CONF_FILE
        nucleo.CONF_FILE = os.path.join(tmp, "config.json")
        try:
            for raro in ({"filters": [1, 2]}, {"params": 5}, {"filters": "x", "params": None}):
                json.dump(raro, open(nucleo.CONF_FILE, "w"))
                conf = nucleo.load_conf()
                self.assertEqual(conf["params"]["off_role_games"], nucleo.params.DEFAULT_PARAMS["off_role_games"])
                self.assertIsInstance(conf["filters"], dict)
        finally:
            nucleo.CONF_FILE = orig

    def test_una_direccion_guardada_vacia_no_apaga_las_actualizaciones(self):
        tmp = tempfile.mkdtemp()
        orig = nucleo.CONF_FILE
        nucleo.CONF_FILE = os.path.join(tmp, "config.json")
        try:
            for guardada in ("", "   ", None):
                json.dump({"update_url": guardada, "top_n": 7}, open(nucleo.CONF_FILE, "w"))
                conf = nucleo.load_conf()
                self.assertEqual(conf["update_url"], nucleo.DEFAULT_CONF["update_url"], repr(guardada))
                self.assertEqual(conf["top_n"], 7)                     # lo demás guardado se respeta
            json.dump({"update_url": "https://github.com/otro/repo/releases/latest/download/latest.json"}, open(nucleo.CONF_FILE, "w"))
            self.assertIn("otro/repo", nucleo.load_conf()["update_url"])  # una dirección propia se respeta
        finally:
            nucleo.CONF_FILE = orig

    def test_solo_github(self):
        import updater
        self.assertTrue(updater.safe_url(nucleo.DEFAULT_CONF["update_url"]))
        self.assertTrue(updater.safe_url("https://objects.githubusercontent.com/x/Instalar.exe"))
        for mala in ("http://github.com/a/b.exe", "https://github.com.evil.es/a.exe", "https://evil.es/github.com/a.exe", "file:///c:/a.exe", ""):
            self.assertFalse(updater.safe_url(mala), mala)

    def test_solo_el_repositorio_del_proyecto_y_sin_redirecciones_ajenas(self):
        import updater, urllib.error
        self.assertFalse(updater.safe_url("https://github.com/otro/LOL-E/releases/latest/download/latest.json"))
        self.assertFalse(updater.safe_url("https://github.com/adanprietobenegas/otra-cosa/releases/x"))
        h = updater._Redirect()
        with self.assertRaises(urllib.error.URLError):
            h.redirect_request(None, None, 302, "Found", {}, "https://evil.es/a.exe")
        with self.assertRaises(urllib.error.URLError):
            h.redirect_request(None, None, 302, "Found", {}, "http://objects.githubusercontent.com/a.exe")

    def test_el_instalador_se_revalida_justo_antes_de_lanzarlo(self):
        import updater, tempfile, hashlib, os
        d = tempfile.mkdtemp()
        p = os.path.join(d, "Instalar-LOL-E-9.9.9.exe")
        open(p, "wb").write(b"bueno")
        updater._ESPERADO[p] = hashlib.sha256(b"bueno").hexdigest()
        open(p, "wb").write(b"cambiado")   # alguien lo sustituye mientras la app espera a que acabe la partida
        with self.assertRaises(RuntimeError):
            updater.install(p)

    def test_el_informe_no_deja_el_nombre_de_usuario_de_windows(self):
        import lol_advisor as c
        t = c.anonimizar('File "c:/users/usuario Uno Dos/AppData/x.py" y C:\\Users\\usuarioTres\\y y c:/USERS/usuarioCuatro/b', r"C:\Users\usuarioCinco")
        for nombre in ("Uno", "Dos", "Tres", "Cuatro", "Cinco"):
            self.assertNotIn(nombre, t)

    def test_comprobar_si_hay_version_nueva(self):
        import updater, json
        manifiesto = {"version": "2.0.0", "url": "https://github.com/adanprietobenegas/LOL-E/releases/download/v2.0.0/Instalar-LOL-E-2.0.0.exe", "sha256": "ab" * 32}
        class Resp:
            def __init__(self, d): self.raw = json.dumps(d).encode()
            def read(self): return self.raw
            def __enter__(self): return self
            def __exit__(self, *a): return False
        orig = updater._open
        url = "https://github.com/adanprietobenegas/LOL-E/releases/latest/download/latest.json"
        try:
            updater._open = lambda u, t: Resp(manifiesto)
            self.assertEqual(updater.check(url, "1.9.9")["version"], "2.0.0")
            self.assertIsNone(updater.check(url, "2.0.0"))                       # la misma: nada
            self.assertIsNone(updater.check(url, "2.0.1"))                       # la tuya es más nueva
            for roto in ({k: v for k, v in manifiesto.items() if k != "sha256"},        # falta la huella
                         {**manifiesto, "version": "2.0.0; calc"},                     # la versión va en el nombre del archivo
                         {**manifiesto, "url": "https://evil.es/Instalar-LOL-E-2.0.0.exe"}):
                updater._open = lambda u, t, r=roto: Resp(r)
                with self.assertRaises(RuntimeError):
                    updater.check(url, "1.0.0")
            with self.assertRaises(RuntimeError):
                updater.check("https://evil.es/latest.json", "1.0.0")
            with self.assertRaises(RuntimeError):
                updater.check("", "1.0.0")
        finally:
            updater._open = orig

    def test_la_cache_de_perfiles_no_crece_sin_limite(self):
        import players, time
        orig = dict(players._cache)
        try:
            players._cache.clear()
            ahora = time.time()
            for i in range(players.CACHE_MAX):
                players._cache[f"p{i}"] = (ahora - i, {})
            class Lcu:
                def get(self, *a, **k): return []
            players.fetch_player(Lcu(), "nuevo")
            self.assertLessEqual(len(players._cache), players.CACHE_MAX // 2 + 1)
            self.assertIn("nuevo", players._cache)
            self.assertIn("p0", players._cache)                      # se quedan los más recientes
        finally:
            players._cache.clear(); players._cache.update(orig)

    def test_el_patron_rapido_no_relee_el_disco_cada_vez(self):
        import patrones, tempfile
        from unittest import mock
        d = tempfile.mkdtemp()
        patrones._CACHE.pop(d, None); patrones._VISTA.pop(d, None)
        with mock.patch.object(patrones.glob, "glob", wraps=patrones.glob.glob) as g:
            patrones.load(d, rapido=True)
            patrones.load(d, rapido=True)
            patrones.load(d, rapido=True)
            self.assertEqual(g.call_count, 1)                    # las otras dos, de la memoria
            patrones.reset(d)
            patrones.load(d, rapido=True)
            self.assertEqual(g.call_count, 2)                    # análisis nuevo: se vuelve a mirar
            patrones.load(d)
            self.assertEqual(g.call_count, 3)                    # sin `rapido`, siempre se mira el disco

    def test_si_retiras_el_permiso_con_un_aviso_en_camino_se_vuelve_a_borrar(self):
        import stats
        from unittest import mock
        conf = {"stats_optin": True, "stats_id": stats.new_id(), "stats_last": 0}
        llamadas = []
        def post(url, path, body, timeout=10):
            llamadas.append(path)
            if path == "/ping":
                conf["stats_optin"], conf["stats_id"] = False, ""      # el usuario apaga el interruptor justo ahora
            return True
        with mock.patch.object(stats, "_post", post), mock.patch.object(stats, "enabled", lambda url=None: True):
            self.assertFalse(stats.ping(conf, "1.0.0", url="https://x.test"))
        self.assertEqual(llamadas, ["/ping", "/olvidar"])
        self.assertEqual(conf["stats_last"], 0)

    def test_si_data_dragon_aun_no_tiene_los_ficheros_de_la_ultima_version_se_usa_la_anterior(self):
        import lol_advisor as core
        from unittest import mock
        viejo_dd = (nucleo.DD_VERSION, list(nucleo.VERSIONES_DD))
        tmp = tempfile.mkdtemp()
        pedidas = []
        champ = {"Ahri": {"key": "103", "name": "Ahri", "id": "Ahri", "tags": ["Mage"], "info": {}}}
        def http(url, timeout=15):
            pedidas.append(url)
            if url.endswith("versions.json"):
                return ["99.2.1", "99.1.1"]
            if "/99.2.1/" in url:
                raise OSError("404: aún no publicado")
            return {"data": champ}
        with mock.patch.object(nucleo, "CACHE", tmp), mock.patch.object(core, "http_json", http), mock.patch.object(core, "load_meraki", lambda: {}), \
             mock.patch.object(core.danio, "aplicar", lambda c: None):
            champs = core.load_champions()
        try:
            self.assertIn(103, champs)
            self.assertEqual(nucleo.DD_VERSION, "99.1.1")
        finally:
            nucleo.DD_VERSION, nucleo.VERSIONES_DD = viejo_dd

    def test_limpiar_instaladores_viejos_solo_toca_lo_suyo(self):
        import updater, time
        d = tempfile.mkdtemp()
        nombres = ["Instalar-LOL-E-1.0.0.exe", "Instalar-LOL-E-1.1.0.exe", "Instalar-LOL-E-1.2.0.exe.123.456.part", "otra-cosa.exe", "notas.txt"]
        for n in nombres:
            open(os.path.join(d, n), "w").write("x")
        mantener = os.path.join(d, "Instalar-LOL-E-1.1.0.exe")
        updater.clean_old(d, mantener)
        quedan = set(os.listdir(d))
        self.assertIn("Instalar-LOL-E-1.1.0.exe", quedan)             # el que se va a instalar
        self.assertNotIn("Instalar-LOL-E-1.0.0.exe", quedan)          # el anterior, fuera
        self.assertIn("otra-cosa.exe", quedan)                        # lo que no es de LOL-E no se toca
        self.assertIn("notas.txt", quedan)
        updater.clean_old(d, mantener, now=time.time() + 7200)       # una descarga a medias vieja (más de una hora) también se limpia
        self.assertIn("Instalar-LOL-E-1.2.0.exe.123.456.part", quedan)   # una descarga a medias reciente puede estar en marcha: se respeta
        self.assertNotIn("Instalar-LOL-E-1.2.0.exe.123.456.part", set(os.listdir(d)))

    def test_comparacion_de_versiones(self):
        import updater
        self.assertGreater(updater.vtuple("1.20.0"), updater.vtuple("1.19.9"))
        self.assertGreater(updater.vtuple("v1.10.0"), updater.vtuple("1.9.9"))


class InformeDeDiagnostico(unittest.TestCase):
    def test_incluye_el_estado_de_los_datos_sin_rutas_personales(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        txt = l.diagnostics(["Ajustes: x=sí"])
        for k in ("Esquema de datos", "Partidas de la Grieta", "Ajustes: x=sí"):
            self.assertIn(k, txt)
        self.assertNotIn(os.path.expanduser("~") + os.sep + "Documents", txt.replace("\\", os.sep))   # las rutas personales se abrevian con ~


class CuentaAnonimaDeInstalaciones(unittest.TestCase):
    """Voluntaria, anónima y apagada de fábrica (stats.py)."""

    def servidor(self):
        import http.server, threading, json as _j
        recibidos = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                recibidos.append((self.path, _j.loads(self.rfile.read(n).decode("utf-8")), dict(self.headers)))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def do_GET(self):
                recibidos.append((self.path, None, dict(self.headers)))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"total": 3, "activas": {"1": 1, "7": 2, "30": 3}}')

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_address[1]}", recibidos

    def test_apagada_de_fabrica_y_sin_servidor_no_hay_nada(self):
        import stats
        self.assertTrue(not stats.STATS_URL or stats.STATS_URL.startswith("https://"))    # solo HTTPS
        self.assertFalse(stats.enabled(""))
        self.assertIsNone(nucleo.DEFAULT_CONF["stats_optin"])                          # sin respuesta del usuario: no se pregunta ni se envía
        self.assertFalse(stats.due({"stats_optin": None, "stats_id": "x"}))
        self.assertFalse(stats.due({"stats_optin": False, "stats_id": "x"}))
        self.assertFalse(stats.due({"stats_optin": True, "stats_id": ""}))
        self.assertFalse(stats.ping({"stats_optin": True, "stats_id": "x"}, "1.0.0", url=""))    # sin servidor configurado no se envía

    def test_solo_se_envia_el_id_y_la_version(self):
        import stats
        url, recibidos = self.servidor()
        conf = {"stats_optin": True, "stats_id": stats.new_id(), "stats_last": 0, "opgg_name": "SecretoNombre", "lol_path": "C:\\Juegos"}
        guardado = []
        self.assertTrue(stats.ping(conf, "1.23.0", url=url, save=lambda c: guardado.append(1), now=1e6))
        path, cuerpo, cab = recibidos[0]
        self.assertEqual(path, "/ping")
        self.assertEqual(sorted(cuerpo), ["id", "v"])                                # nada más: ni nombre, ni ruta, ni ajustes
        self.assertEqual(cuerpo["v"], "1.23.0")
        self.assertNotIn("SecretoNombre", json.dumps(cuerpo))
        self.assertEqual(conf["stats_last"], 1e6)
        self.assertEqual(guardado, [1])
        self.assertFalse(stats.ping(conf, "1.23.0", url=url, now=1e6 + 3600))     # una hora después: aún no toca (una vez al día)
        self.assertEqual(len(recibidos), 1)
        self.assertTrue(stats.ping(conf, "1.23.0", url=url, now=1e6 + stats.PING_EVERY + 1))

    def test_retirar_el_permiso_pide_borrar_el_registro(self):
        import stats
        url, recibidos = self.servidor()
        ident = stats.new_id()
        self.assertTrue(stats.forget({"stats_id": ident}, url=url))
        self.assertEqual(recibidos[0][0], "/olvidar")
        self.assertEqual(recibidos[0][1], {"id": ident})
        self.assertFalse(stats.forget({"stats_id": ""}, url=url))                    # sin id no hay nada que borrar

    def test_un_servidor_caido_no_rompe_nada(self):
        import stats
        conf = {"stats_optin": True, "stats_id": stats.new_id(), "stats_last": 0}
        self.assertFalse(stats.ping(conf, "1.23.0", url="http://127.0.0.1:9", now=5.0))   # puerto cerrado: se ignora y se reintentará
        self.assertEqual(conf["stats_last"], 0)

    def test_panel_del_administrador_solo_con_clave(self):
        import stats
        url, recibidos = self.servidor()
        self.assertEqual(stats.admin_url({"admin_token": ""}, url=url), "")
        self.assertTrue(stats.admin_url({"admin_token": "k1"}, url=url).endswith("/panel?k=k1"))
        self.assertTrue(stats.admin_url({"admin_token": "a&b#c"}, url=url).endswith("/panel?k=a%26b%23c"))     # una clave con símbolos no rompe la dirección
        self.assertIsNone(stats.admin_summary({"admin_token": ""}, url=url))
        res = stats.admin_summary({"admin_token": "k1"}, url=url)
        self.assertEqual(res["activas"]["7"], 2)
        self.assertEqual(recibidos[0][0], "/resumen?k=k1")


class ActualizacionIncompleta(unittest.TestCase):
    def test_se_avisa_si_la_actualizacion_no_llego_a_completarse(self):
        import updater, tempfile
        d = tempfile.mkdtemp()
        updater.mark_pending(d, r"C:\temp\Instalar-LOL-E-1.22.30.exe")
        self.assertEqual(updater.check_pending(d, "1.22.29"), "1.22.30")           # sigue la versión de antes: falló
        self.assertIsNone(updater.check_pending(d, "1.22.29"))                      # solo se avisa una vez
        updater.mark_pending(d, r"C:\temp\Instalar-LOL-E-1.22.30.exe")
        self.assertIsNone(updater.check_pending(d, "1.22.30"))                      # se completó: nada que decir
        updater.mark_pending(d, "otra-cosa.exe")                                    # un nombre raro no escribe nada
        self.assertIsNone(updater.check_pending(d, "1.0.0"))


class DescargaDeActualizaciones(unittest.TestCase):
    class Resp:
        def __init__(self, data, length=None):
            self.data, self.pos = data, 0
            self.headers = {"Content-Length": str(len(data) if length is None else length)}
        def read(self, n):
            c = self.data[self.pos:self.pos + n]
            self.pos += len(c)
            return c
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def close(self): pass

    def run_download(self, data, sha=None, length=None):
        import updater, hashlib, tempfile
        orig_open, orig_tmp = updater._open, tempfile.gettempdir
        d = tempfile.mkdtemp()
        updater._open = lambda url, timeout=20: self.Resp(data, length)
        tempfile.gettempdir = lambda: d
        try:
            info = {"version": "9.9.9", "url": "https://github.com/x/y", "sha256": sha or hashlib.sha256(data).hexdigest()}
            try:
                return updater.download(info), d
            except RuntimeError as e:
                return str(e), d
        finally:
            updater._open, tempfile.gettempdir = orig_open, orig_tmp

    def test_descarga_buena(self):
        r, d = self.run_download(b"x" * 1000)
        self.assertTrue(r.endswith("Instalar-LOL-E-9.9.9.exe") and os.path.exists(r))
        self.assertEqual([n for n in os.listdir(os.path.join(d, "LOL-E-update")) if n.endswith(".part")], [])

    def test_se_borran_los_instaladores_anteriores_y_nada_mas(self):
        import updater, tempfile
        d = tempfile.mkdtemp()
        nombres = ["Instalar-LOL-E-1.0.0.exe", "Instalar-LOL-E-9.9.9.exe", "Instalar-LOL-E-1.1.0.exe.12.34.part",
                   "Instalar-LOL-E-9.9.9.exe.56.78.part", "otro.exe", "notas.txt"]
        for n in nombres:
            open(os.path.join(d, n), "w").close()
        viejo = os.path.join(d, nombres[2])
        os.utime(viejo, (1, 1))                                                     # resto antiguo; el otro .part es reciente
        updater.clean_old(d, os.path.join(d, nombres[1]))
        self.assertEqual(sorted(os.listdir(d)), sorted([nombres[1], nombres[3], "otro.exe", "notas.txt"]))

    def test_huella_distinta_se_descarta(self):
        r, d = self.run_download(b"x" * 1000, sha="0" * 64)
        self.assertIn("huella", r)
        self.assertEqual(os.listdir(os.path.join(d, "LOL-E-update")), [])

    def test_descarga_cortada_se_descarta_con_mensaje_claro(self):
        r, d = self.run_download(b"x" * 500, length=1000)
        self.assertIn("se cortó", r)
        self.assertEqual(os.listdir(os.path.join(d, "LOL-E-update")), [])


class DatosDelUsuarioSeguros(unittest.TestCase):
    """Lo que el cliente no puede volver a dar (historial, PL, partidas con rival, ajustes, fotos de rango) no se pierde por un archivo dañado."""

    def setUp(self):
        import tempfile
        self.d = tempfile.mkdtemp()

    def p(self, n):
        return os.path.join(self.d, n)

    def test_escribir_deja_el_archivo_completo_y_sin_temporales(self):
        import safeio
        safeio.write(self.p("a.json"), {"x": 1})
        safeio.write(self.p("a.json"), {"x": 2})
        self.assertEqual(json.load(open(self.p("a.json"), encoding="utf-8")), {"x": 2})
        self.assertEqual([n for n in os.listdir(self.d) if n.endswith(".tmp")], [])

    def test_un_bloqueo_pasajero_del_destino_no_pierde_el_guardado(self):
        """Un antivirus u OneDrive tienen el archivo bloqueado un instante (PermissionError al renombrar): se reintenta en vez de perder, p. ej., el PL de la partida."""
        import safeio
        from unittest import mock
        real, intentos = os.replace, []

        def a_ratos(a, b):
            intentos.append(1)
            if len(intentos) < 3:
                raise PermissionError("bloqueado")
            return real(a, b)
        with mock.patch.object(safeio.os, "replace", a_ratos):
            safeio.write(self.p("b.json"), {"x": 7})
        self.assertEqual(len(intentos), 3)
        self.assertEqual(json.load(open(self.p("b.json"), encoding="utf-8")), {"x": 7})
        self.assertEqual([n for n in os.listdir(self.d) if n.endswith(".tmp")], [])

    def test_un_archivo_danado_se_aparta_y_no_se_pisa(self):
        import safeio
        open(self.p("a.json"), "w").write('{"x": 1')            # truncado
        d, st = safeio.read(self.p("a.json"))
        self.assertEqual((d, st), ({}, "corrupt"))
        self.assertFalse(os.path.exists(self.p("a.json")))
        self.assertEqual(len([n for n in os.listdir(self.d) if ".corrupt-" in n]), 1)
        self.assertEqual(safeio.read(self.p("nada.json"))[1], "missing")

    def test_copia_diaria_recupera_un_archivo_danado(self):
        import safeio
        safeio.write(self.p("c.json"), {"x": 1}, daily_backup=True)
        safeio.write(self.p("c.json"), {"x": 2}, daily_backup=True)       # la copia del día se hace con lo que había: {"x": 1}
        self.assertEqual(json.load(open(self.p("c.json.bak"), encoding="utf-8")), {"x": 1})
        safeio.write(self.p("c.json"), {"x": 3}, daily_backup=True)       # el mismo día no se vuelve a copiar
        self.assertEqual(json.load(open(self.p("c.json.bak"), encoding="utf-8")), {"x": 1})
        open(self.p("c.json"), "w").write('{"x": ')
        self.assertEqual(safeio.read(self.p("c.json")), ({"x": 1}, "ok"))
        self.assertEqual(json.load(open(self.p("c.json"), encoding="utf-8")), {"x": 1})
        self.assertEqual(len([n for n in os.listdir(self.d) if ".corrupt-" in n]), 1)

    def test_una_copia_buena_no_se_sustituye_por_un_guardado_casi_vacio(self):
        import safeio
        grande = {str(i): {"x": i} for i in range(20)}
        safeio.write(self.p("g.json"), grande)
        open(self.p("g.json.bak"), "w").write(json.dumps(grande))
        os.utime(self.p("g.json.bak"), (1, 1))                                       # copia de un día anterior
        safeio.write(self.p("g.json"), {"0": {"x": 0}})                              # guardado erróneo casi vacío
        safeio.write(self.p("g.json"), {"0": {"x": 0}}, daily_backup=True)           # …y la copia diaria no lo toma
        self.assertEqual(len(json.load(open(self.p("g.json.bak")))), 20)

    def test_solo_se_conservan_las_tres_ultimas_copias_apartadas(self):
        for i in range(1, 6):
            open(self.p(f"x.json.corrupt-2026010{i}-000000"), "w").write("x")
        open(self.p("x.json"), "w").write("{")
        import safeio
        safeio.quarantine(self.p("x.json"))
        quedan = sorted(n for n in os.listdir(self.d) if n.startswith("x.json.corrupt-"))
        self.assertEqual(len(quedan), 3)
        self.assertNotIn("x.json.corrupt-20260101-000000", quedan)   # se van las más viejas
        self.assertNotIn("x.json.corrupt-20260102-000000", quedan)

    def test_la_nota_del_duelo_ignora_el_ruido(self):
        import live
        self.assertEqual(live.duel_note({"value": 9000}, {"value": 10000}), "")                      # 1.000 de 10.000 = 10 %: ruido
        self.assertEqual(live.duel_note({"value": 8000}, {"value": 10000}), "Tu rival va por delante en objetos.")
        self.assertEqual(live.duel_note({"value": 10000}, {"value": 8000}), "Tú vas por delante en objetos.")
        self.assertEqual(live.duel_note({"value": 500}, {"value": 1000}), "")                        # menos de 800: solo el último componente

    def test_pregunta_de_permiso_limitada_y_espaciada(self):
        import stats
        DIA = 86400
        c = {"stats_optin": None, "stats_asked": 0, "stats_ask_t": 0}
        self.assertTrue(stats.should_ask(c, now=1000 * DIA))                     # la primera vez
        c.update(stats_asked=1, stats_ask_t=1000 * DIA)
        self.assertFalse(stats.should_ask(c, now=1003 * DIA))                    # antes de una semana, no
        self.assertTrue(stats.should_ask(c, now=1007 * DIA))
        c["stats_asked"] = stats.MAX_ASKS
        self.assertFalse(stats.should_ask(c, now=2000 * DIA))                    # agotadas: no se vuelve a preguntar
        self.assertFalse(stats.more_asks(c))
        self.assertFalse(stats.should_ask({"stats_optin": False}, now=2000 * DIA))   # ya decidió
        self.assertFalse(stats.should_ask({"stats_optin": True}, now=2000 * DIA))

    def test_lp_dañado_no_se_sobrescribe_con_uno_casi_vacio(self):
        import analysis
        analysis.save_lp(self.d, 1, {"d": 10})
        analysis.save_lp(self.d, 2, {"d": -5})
        raw = open(self.p("lp.json"), encoding="utf-8").read()
        open(self.p("lp.json"), "w").write(raw[:-3])             # corte de luz a medias
        analysis.save_lp(self.d, 3, {"d": 7})
        copias = [n for n in os.listdir(self.d) if n.startswith("lp.json.corrupt-")]
        self.assertEqual(len(copias), 1)                          # lo dañado se conserva para recuperarlo
        self.assertEqual(open(self.p(copias[0]), encoding="utf-8").read(), raw[:-3])

    def test_historial_danado_usa_la_copia_y_no_pisa_la_copia_con_el_dano(self):
        import history
        path = self.p("history_x.json")
        history.save(path, [{"id": "1", "t": 1000, "c": 1, "w": True}])
        history.save(path, [{"id": "2", "t": 2000, "c": 2, "w": False}])
        self.assertTrue(os.path.exists(path + ".bak"))
        bueno = open(path + ".bak", encoding="utf-8").read()
        open(path, "w").write('{"1": {')                          # dañado
        history.save(path, [{"id": "3", "t": 3000, "c": 3, "w": True}])
        self.assertEqual(open(path + ".bak", encoding="utf-8").read(), bueno)   # la copia buena sigue intacta
        d = json.load(open(path, encoding="utf-8"))
        self.assertIn("3", d)
        self.assertTrue([n for n in os.listdir(self.d) if ".corrupt-" in n])

    def test_historial_que_no_se_puede_leer_ahora_no_se_pisa(self):
        import history, safeio
        path = self.p("history_y.json")
        history.save(path, [{"id": "1", "t": 1000, "c": 1, "w": True}])
        antes = open(path, encoding="utf-8").read()
        original = safeio.read
        safeio.read = lambda p, default=None, kind=dict: ({}, "unreadable") if p == path else original(p, default, kind)
        try:
            history.save(path, [{"id": "2", "t": 2000, "c": 2, "w": True}])
        finally:
            safeio.read = original
        self.assertEqual(open(path, encoding="utf-8").read(), antes)

    def test_los_patrones_solo_usan_partidas_de_la_cuenta_actual(self):
        import history, patrones
        os.makedirs(self.p("analysis"))
        for gid, t_ in (("11", 1000), ("22", 2000)):
            json.dump({"gid": gid}, open(self.p(f"analysis/{gid}.json"), "w"))
        json.dump({"33": {"id": "33", "t": 3000}}, open(self.p("history_otra.json"), "w"))
        old = history.ACCOUNT
        try:
            history.ACCOUNT = "otra"
            patrones._CACHE.clear()
            json.dump({"22": {"id": "22", "t": 2000}, "11": {"id": "11", "t": 1000}}, open(self.p("history_otra.json"), "w"))
            self.assertEqual([a["gid"] for a in patrones.load(self.d)], ["22", "11"])   # la más reciente por fecha de la partida
            json.dump({"11": {"id": "11", "t": 1000}}, open(self.p("history_otra.json"), "w"))
            self.assertEqual([a["gid"] for a in patrones.load(self.d)], ["11"])        # ya no entran las de otra cuenta
        finally:
            history.ACCOUNT = old
            patrones._CACHE.clear()

    def test_las_fotos_de_rango_son_de_cada_perfil_de_opgg(self):
        old = nucleo.CACHE
        nucleo.CACHE = self.d
        try:
            json.dump({"2026-11-01": {"x": 1}}, open(self.p("opgg_lp.json"), "w"))
            a = core.snaps_path({"opgg_region": "euw", "opgg_name": "Ana", "opgg_tag": "EUW"})
            b = core.snaps_path({"opgg_region": "euw", "opgg_name": "Beto", "opgg_tag": "EUW"})
            self.assertNotEqual(a, b)
            self.assertTrue(os.path.exists(a) and os.path.exists(b))       # cada uno hereda lo anterior la primera vez
            json.dump({"2026-11-02": {"x": 2}}, open(a, "w"))
            self.assertEqual(json.load(open(core.snaps_path({"opgg_region": "euw", "opgg_name": "Beto", "opgg_tag": "EUW"}))), {"2026-11-01": {"x": 1}})
        finally:
            nucleo.CACHE = old

    def test_ajustes_dañados_se_apartan_y_arranca_con_los_de_fabrica(self):
        original = nucleo.CONF_FILE
        nucleo.CONF_FILE = self.p("config.json")
        try:
            open(nucleo.CONF_FILE, "w").write("{")
            c = nucleo.load_conf()
            self.assertEqual(c["preset"], nucleo.DEFAULT_CONF["preset"])
            self.assertTrue([n for n in os.listdir(self.d) if n.startswith("config.json.corrupt-")])
        finally:
            nucleo.CONF_FILE = original


class PrivacidadDeLosDatosGuardados(unittest.TestCase):
    def test_scrub_vacia_solo_las_claves_que_identifican(self):
        d = {"myTeam": [{"cellId": 1, "championId": 54, "puuid": "abc", "gameName": "Fulano", "tagLine": "EUW", "summonerId": 7}],
             "allPlayers": [{"championName": "Malphite", "riotId": "Fulano#EUW", "summonerName": "Fulano", "items": [1, 2]}], "n": 3}
        s = nucleo.scrub(d)
        self.assertEqual(s["myTeam"][0], {"cellId": 1, "championId": 54, "puuid": "", "gameName": "", "tagLine": "", "summonerId": ""})
        self.assertEqual(s["allPlayers"][0], {"championName": "Malphite", "riotId": "", "summonerName": "", "items": [1, 2]})
        self.assertEqual(d["myTeam"][0]["gameName"], "Fulano")          # el original no se toca
        self.assertNotIn("Fulano", json.dumps(s))

    def test_la_migracion_limpia_lo_ya_guardado(self):
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "live_samples"))
        json.dump({"myTeam": [{"puuid": "abc", "gameName": "Fulano"}]}, open(os.path.join(tmp, "last_session.json"), "w"))
        json.dump({"allPlayers": [{"summonerName": "Mengano", "riotId": "Mengano#1"}]}, open(os.path.join(tmp, "live_samples", "a.json"), "w"))
        nucleo._DIAG["last"], antes = "", nucleo.CACHE
        nucleo.CACHE = tmp
        try:
            core._scrub_3(tmp)
        finally:
            nucleo.CACHE = antes
        for f in ("last_session.json", os.path.join("live_samples", "a.json")):
            t = open(os.path.join(tmp, f), encoding="utf-8").read()
            self.assertNotIn("Fulano", t); self.assertNotIn("Mengano", t); self.assertNotIn("abc", t)

    def test_las_muestras_en_vivo_viejas_se_borran(self):
        tmp, antes = tempfile.mkdtemp(), nucleo.CACHE
        os.makedirs(os.path.join(tmp, "live_samples"))
        viejo, nuevo = os.path.join(tmp, "live_samples", "v.json"), os.path.join(tmp, "live_samples", "n.json")
        for f in (viejo, nuevo):
            open(f, "w").write("{}")
        hace = time.time() - 20 * 86400
        os.utime(viejo, (hace, hace))
        nucleo.CACHE = tmp
        try:
            core.prune_cache()
        finally:
            nucleo.CACHE = antes
        self.assertFalse(os.path.exists(viejo))
        self.assertTrue(os.path.exists(nuevo))

    def test_la_conexion_sin_verificar_certificado_solo_va_al_equipo_local(self):
        """El cliente de LoL usa un certificado propio, así que se acepta sin verificar; eso solo es admisible si la
        dirección es siempre 127.0.0.1. Cualquier otro uso de esa excepción haría fallar esta prueba."""
        import re
        self.assertTrue(cliente_lcu.LCU(2999, "x").base.startswith("https://127.0.0.1:"))
        permitidos = {"cliente_lcu.py", "augments.py"}      # CTX sin verificar (LCU) y el sondeo del puerto 2999
        for f in sorted(os.listdir(ROOT)):
            if not f.endswith(".py"):
                continue
            src = open(os.path.join(ROOT, f), encoding="utf-8").read()
            if re.search(r"CERT_NONE|_create_unverified_context", src):
                self.assertIn(f, permitidos, f"{f} desactiva la verificación de certificado")
        aug = open(os.path.join(ROOT, "augments.py"), encoding="utf-8").read()
        self.assertEqual(re.findall(r'urlopen\(\s*"([^"]+)"', aug), ["https://127.0.0.1:2999/liveclientdata/allgamedata"])
        for f in ("itemset.py", "cliente_lcu.py"):       # los demás usuarios de CTX construyen la dirección con lcu.base / self.base
            src = open(os.path.join(ROOT, f), encoding="utf-8").read()
            for m in re.finditer(r"Request\(([^,)]+)", src):
                if "context=" in src[m.start():m.start() + 400] and "CTX" in src[m.start():m.start() + 400]:
                    self.assertRegex(m.group(1), r"(lcu|self)\.base")


class FallosQueDejanRastro(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cache = tempfile.mkdtemp(), nucleo.CACHE
        nucleo.CACHE = self.tmp
        nucleo._DIAG["last"] = ""

    def tearDown(self):
        nucleo.CACHE = self.cache

    def leer(self, name):
        p = os.path.join(self.tmp, name)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

    def test_cliente_que_no_responde_va_al_diagnostico_y_un_fallo_del_programa_al_registro(self):
        try:
            raise ConnectionError("cerrado")
        except Exception:
            nucleo.soft_fail("Leer tus maestrías")
        self.assertIn("Leer tus maestrías: el cliente no respondió", self.leer("diag.log"))
        self.assertEqual(self.leer("error.log"), "")
        try:
            {}["falta"]
        except Exception:
            nucleo.soft_fail("Leer tu perfil y tu rango")
        self.assertIn("KeyError", self.leer("error.log"))

    def test_las_lecturas_de_otros_jugadores_tambien_avisan(self):
        import players
        self.assertIs(players.on_fail, nucleo.soft_fail)

        class Roto:
            def get(self, path, timeout=0):
                if "summoners-by-puuid" in path or "ranked-stats" in path: return {}
                raise ConnectionError()
        players._cache.pop("zz", None)
        p = players.fetch_player(Roto(), "zz")
        players._cache.pop("zz", None)
        self.assertEqual(p["recent"], [])                                   # sigue devolviendo al jugador, sin datos
        self.assertIn("de un jugador: el cliente no respondió", self.leer("diag.log"))

    def test_un_perfil_a_medias_por_un_fallo_no_se_guarda_diez_minutos(self):
        import time
        import players

        class Roto:
            def get(self, path, timeout=0):
                if "summoners-by-puuid" in path or "ranked-stats" in path: return {}
                raise ConnectionError()
        players._cache.pop("zy", None)
        players.fetch_player(Roto(), "zy")
        antes = time.time() - players._cache["zy"][0]                       # edad con la que queda guardado el perfil a medias
        players._cache.pop("zy", None)
        self.assertGreaterEqual(antes, players.CACHE_TTL - players.CACHE_TTL_FALLO - 1)   # caduca en unos segundos, no en diez minutos

    def test_version_de_los_datos_guardados(self):
        self.assertEqual(core.check_schema(), core.SCHEMA)
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], core.SCHEMA)
        json.dump({"v": core.SCHEMA + 5}, open(os.path.join(self.tmp, "schema.json"), "w"))
        self.assertEqual(core.check_schema(), core.SCHEMA + 5)              # datos de una versión más nueva: no se tocan
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], core.SCHEMA + 5)
        self.assertIn("más nueva", self.leer("diag.log"))
        json.dump({"v": 1}, open(os.path.join(self.tmp, "schema.json"), "w"))
        import migraciones
        hechos, orig_s, orig_m = [], migraciones.SCHEMA, migraciones.MIGRATIONS
        migraciones.SCHEMA, migraciones.MIGRATIONS = 3, {1: lambda c: hechos.append(1), 2: lambda c: hechos.append(2)}
        try:
            self.assertEqual(core.check_schema(), 3)
        finally:
            migraciones.SCHEMA, migraciones.MIGRATIONS = orig_s, orig_m
        self.assertEqual(hechos, [1, 2])                                    # una a una y en orden
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], 3)


class MapaDeUso(unittest.TestCase):
    """Contadores locales de uso: tiempo por pantalla y momento, sin nada personal."""

    def test_momento_segun_la_fase(self):
        import uso
        self.assertEqual([uso.momento(f) for f in (None, "Lobby", "Matchmaking", "ChampSelect", "InProgress", "EndOfGame")],
                         ["reposo", "reposo", "cola", "seleccion", "partida", "despues"])

    def test_cuenta_solo_con_la_ventana_a_la_vista(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            u = uso.Uso(os.path.join(d, "uso.json"))
            u.tick(100.0, "asesor", None, True)
            u.tick(102.0, "asesor", None, True)           # +2 s en asesor
            u.tick(104.0, "asesor", None, False)          # ventana sin foco: no cuenta
            u.tick(105.0, "partida", "InProgress", True)  # cambia de pantalla: +1 apertura, el segundo sin foco no suma
            u.tick(107.0, "partida", "InProgress", True)
            u.tick(400.0, "partida", "InProgress", True)  # salto enorme (PC dormido): no cuenta
            self.assertAlmostEqual(u.data["seg"]["asesor"]["reposo"], 2.0)
            self.assertAlmostEqual(u.data["seg"]["partida"]["partida"], 2.0)
            self.assertEqual(u.data["veces"]["asesor"]["reposo"], 1)
            self.assertEqual(u.data["veces"]["partida"]["partida"], 1)

    def test_guarda_y_borra(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "uso.json")
            u = uso.Uso(ruta)
            uso.sumar(u.data, "cola", "asesor", secs=30, veces=1)
            u.guardar()
            self.assertEqual(uso.Uso(ruta).data["seg"]["asesor"]["cola"], 30)
            u.borrar()
            self.assertFalse(os.path.exists(ruta))
            self.assertEqual(u.data["seg"], {})

    def test_apagado_no_cuenta_y_el_resumen_no_lleva_datos_personales(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            u = uso.Uso(os.path.join(d, "uso.json"), lambda: False)
            u.tick(1.0, "asesor", None, True)
            u.tick(2.0, "asesor", None, True)
            self.assertEqual(u.data["seg"], {})
        dat = uso.vacio()
        uso.sumar(dat, "partida", "partida", secs=600, veces=3)
        uso.sumar(dat, "reposo", "partida", secs=200)
        txt = uso.resumen(dat, {"partida": "Partida"})
        self.assertIn("Partida: 13 min, 3 veces", txt)
        self.assertIn("en partida 75 %", txt)
        self.assertIn("Todavía no hay datos", uso.resumen(uso.vacio()))


class AuditoriaDelSeisDeDiciembre(unittest.TestCase):
    """Lo que encontraron los dos expertos (robustez y consejos), cada cosa con su prueba."""

    def test_baneos_simultaneos_te_tocan_ya_si_tu_paso_esta_en_curso(self):
        import draft5
        acts = [[{"type": "ban", "actorCellId": c, "completed": False, "isInProgress": True} for c in range(5)]]
        r = draft5.progress({"actions": acts, "myTeam": [{"cellId": 2}], "localPlayerCellId": 2})
        self.assertEqual(r["wait"], 0)

    def test_segunda_tanda_de_baneos_espera_a_seis_elecciones(self):
        import draft5
        acts = [[{"type": "ban", "actorCellId": c, "completed": True, "isInProgress": False} for c in range(6)],
                [{"type": "pick", "actorCellId": 0, "completed": True, "isInProgress": False}]]
        r = draft5.progress({"actions": acts, "myTeam": [{"cellId": 0}], "localPlayerCellId": 0})
        self.assertFalse(r["second_bans"])

    def test_estilo_explica_el_sentido_correcto(self):
        import params
        info = params.PARAM_INFO["estilo"]
        self.assertIn("tuyo", info[-2])
        self.assertIn("meta", info[-1])

    def test_todos_los_estilos_traen_lo_necesario_incluido_sobrio(self):
        import temas
        self.assertIn("Sobrio", temas.ESTILOS_NOMBRES)
        claves = set(temas.ESTILOS["Plano"])
        for nombre, forma in temas.ESTILOS.items():
            self.assertEqual(set(forma), claves, nombre)

    def test_las_cabeceras_de_pantalla_son_de_vistas_que_existen(self):
        import gui
        self.assertTrue({"matchup", "pool", "history", "patch"} >= set(gui.App.PAGE_HEADS) if hasattr(gui, "App") else True)
        for k, (t, sub) in [(k, v) for cls in vars(gui).values() if hasattr(cls, "PAGE_HEADS") for k, v in cls.PAGE_HEADS.items()]:
            self.assertTrue(t and sub, k)

    def test_duelo_de_mana_no_esta_invertido(self):
        import guide
        def champ(mp):
            return {"res": "Maná", "stats": {"attackrange": 550, "movespeed": 330, "mp": mp}, "spells": [{"cost": [50], "cd": []}] * 3 + [{"cost": [0], "cd": [], "n": "R", "k": "R"}]}
        at0, ehp0 = guide.at, guide.ehp
        guide.at, guide.ehp = (lambda d, l: {"hp": 100, "ar": 10, "ad": 50, "hpr": 0}), (lambda x: 1.0)
        try:
            peor = [o for o in guide.duel(champ(300), champ(600), "Tú", "Él") if o[0] == "Maná"][0]
            mejor = [o for o in guide.duel(champ(600), champ(300), "Tú", "Él") if o[0] == "Maná"][0]
        finally:
            guide.at, guide.ehp = at0, ehp0
        self.assertIn("menos margen", peor[1])
        self.assertEqual(peor[2], "bad")
        self.assertIn("presiona", mejor[1])
        self.assertEqual(mejor[2], "good")

    def test_sin_parche_anterior_nada_esta_en_auge(self):
        import trends
        self.assertFalse(trends.analyse({"g": 900, "pr": 5.0, "wr": 51.0, "gp": 0, "pp": None, "r": {}})["rising"])
        self.assertTrue(trends.analyse({"g": 900, "pr": 5.0, "wr": 51.0, "gp": 800, "pp": 2.0, "r": {}})["rising"])
        self.assertEqual(trends.analyse({"g": 900, "pr": 5.0, "pp": None, "r": {"kr": [500, 9.0, None]}})["leaders"], [])

    def test_remake_y_arena_no_dan_consejos_y_el_minuto_15_tiene_que_existir(self):
        import analysis
        base = {"team": 100, "me": 1, "win": True, "kills": [], "objectives": [], "towers": [], "minutes": [0.0, 1.0, 2.0],
                "players": {"1": {"pid": 1, "team": 100, "role": "TOP", "champ": 1, "k": 0, "d": 0, "a": 0, "dmg": 1, "taken": 1, "gold": 1, "cs": 0, "jcs": 0, "vision": 0,
                                  "gold_s": [0, 1, 2], "xp_s": [0, 1, 2], "cs_s": [0, 0, 0], "lvl_s": [1, 1, 1], "items": []}}}
        self.assertEqual(analysis.advice({**base, "queue": 420, "dur": 71}, None), [])
        self.assertEqual(analysis.advice({**base, "queue": 1700, "dur": 1500}, None), [])
        self.assertEqual(analysis.headline({"dur": 71}, [{"tone": "good", "title": "x"}]), "")
        self.assertIn(720, analysis.ARAM_QUEUES)

    def test_objetivos_sin_equipo_conocido_no_cuentan_como_del_rival(self):
        import analysis
        a = {"team": 100, "objectives": [{"team": None, "what": "dragón", "type": "DRAGON", "t": 6.0}, {"team": 200, "what": "dragón", "type": "DRAGON", "t": 12.0}]}
        theirs = [x for x in a["objectives"] if x["team"] not in (None, a["team"])]
        self.assertEqual(len(theirs), 1)

    def test_visión_ausente_no_es_cero(self):
        import live
        self.assertEqual(live.vision_note({"ward": None}, 12.0, "TOP"), "")
        self.assertIn("Visión baja", live.vision_note({"ward": 0.0}, 12.0, "TOP"))

    def test_inventario_lleno_se_avisa(self):
        import shopping
        items = {i: {"n": f"o{i}", "t": [], "g": 3000} for i in range(1, 8)}
        items[99] = {"n": "baliza", "t": ["Trinket"], "g": 0}
        self.assertTrue(shopping.full_inventory([1, 2, 3, 4, 5, 6, 99], items))
        self.assertFalse(shopping.full_inventory([1, 2, 3, 4, 5, 99], items))
        res = {"id": 7, "remaining": 3000, "affordable": True, "partial": [], "missing": 0, "why": ""}
        self.assertIn("Inventario lleno", shopping.describe(res, items, [1, 2, 3, 4, 5, 6]))
        self.assertNotIn("Inventario lleno", shopping.describe(res, items, [1, 2, 3]))
        self.assertNotIn("Inventario lleno", shopping.describe(res, items))

    def test_el_objeto_de_mision_no_cuenta_como_poder_del_rival(self):
        import live
        db = {3865: {"t": ["SpellDamage", "Lane", "GoldPer"], "g": 400}, 3089: {"t": ["SpellDamage"], "g": 3600}}
        r = live.itemization([{"items": [3865, 3089]}], db)
        self.assertEqual(r["ap"], 3600)

    def test_un_archivo_bloqueado_no_se_pisa(self):
        import reclog, safeio, tempfile, os, uso
        orig = safeio.read
        with tempfile.TemporaryDirectory() as d:
            safeio.write(reclog.path(d), [{"cid": 1, "t": 1, "w": True}, {"cid": 2, "t": 2}])
            safeio.read = lambda p, default=None, kind=dict: (default if default is not None else {}, "unreadable")
            try:
                self.assertFalse(reclog._add(d, {"t": 99999999999, "cid": 3, "top": [], "rank": 1, "n": 1, "parts": {}}, 99999999999))
                self.assertEqual(reclog.resolve_and_save(d, [])[:0], [])
                u = uso.Uso(os.path.join(d, "uso.json"))
                self.assertTrue(u.protegido)
                u.guardar(1.0)
            finally:
                safeio.read = orig
            self.assertEqual(len(reclog.load(d)), 2)   # el registro sigue entero
            self.assertFalse(os.path.exists(os.path.join(d, "uso.json")))

    def test_uso_protegido_suma_al_poder_leer(self):
        import safeio, tempfile, os, uso
        orig = safeio.read
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "uso.json")
            safeio.write(ruta, {"seg": {"cola": {"inicio": 100.0}}, "veces": {"cola": {"inicio": 2}}})
            safeio.read = lambda p, default=None, kind=dict: ({}, "unreadable")
            try:
                u = uso.Uso(ruta)
            finally:
                safeio.read = orig
            u.data = {"seg": {"cola": {"inicio": 5.0}}, "veces": {"cola": {"inicio": 1}}}
            u.guardar(1.0)
            guardado = safeio.read(ruta)[0]
            self.assertEqual(guardado["seg"]["cola"]["inicio"], 105.0)
            self.assertEqual(guardado["veces"]["cola"]["inicio"], 3)

    def test_la_cache_de_sonidos_usa_una_clave_estable(self):
        import inspect, sounds
        src = inspect.getsource(sounds._scaled_wav)
        self.assertIn("hashlib", src)
        self.assertNotIn("hash((", src)

    def test_los_archivos_de_cache_se_escriben_con_safeio(self):
        import inspect, items, meta, builds, matchups, opgg_builds, runes, guide, aram_builds, parche, parche_stats, itemset
        for mod in (items, meta, builds, matchups, opgg_builds, runes, guide, aram_builds, parche, parche_stats, itemset):
            self.assertNotIn('open(path, "w"', inspect.getsource(mod), mod.__name__)


class MigracionesSeguras(unittest.TestCase):
    """Actualizar no puede costar datos: antes de migrar se copia el historial y los ajustes, y `config.json` tiene su propia versión."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.ctx = nucleo.datos_en(self.tmp)
        self.ctx.__enter__()
        os.makedirs(nucleo.CACHE)

    def tearDown(self):
        self.ctx.__exit__(None, None, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def escribir(self, ruta, datos):
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f)

    def copias(self):
        return sorted(d for d in os.listdir(nucleo.CACHE) if d.startswith("copia_esquema_"))

    def test_copia_antes_de_migrar(self):
        import migraciones
        self.escribir(nucleo.ruta("history_abc.json"), {"1": {"r": "JUNGLE", "c": 86}})
        self.escribir(nucleo.CONF_FILE, {"volume": 0.3})
        migraciones.check_schema()
        carpeta = nucleo.ruta(self.copias()[0])
        self.assertEqual(sorted(os.listdir(carpeta)), ["config.json", "history_abc.json"])
        with open(os.path.join(carpeta, "history_abc.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["1"]["r"], "JUNGLE")           # la copia es la de ANTES de migrar
        with open(nucleo.ruta("history_abc.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["1"]["r"], "")
        migraciones.check_schema()                                       # ya al día: no se vuelve a copiar
        self.assertEqual(len(self.copias()), 1)

    def test_instalacion_nueva_sin_copia_y_solo_se_guardan_dos(self):
        import migraciones
        migraciones.check_schema()
        self.assertEqual(self.copias(), [])
        for d in ("copia_esquema_1_20200101-000000", "copia_esquema_3_20210101-000000"):
            os.makedirs(nucleo.ruta(d))
        self.escribir(nucleo.ruta("games_abc.json"), {})
        migraciones.copia_previa(2)
        self.assertEqual(len(self.copias()), 2)
        self.assertNotIn("copia_esquema_1_20200101-000000", self.copias())

    def test_la_copia_original_no_se_rota_si_la_migracion_se_reintenta(self):
        import migraciones
        self.escribir(nucleo.ruta("games_abc.json"), {"1": {"r": "TOP"}})
        primera = migraciones.copia_previa(2)
        self.escribir(nucleo.ruta("games_abc.json"), {"1": {"r": "a medias"}})       # una migración fallida dejó datos a medias
        segunda = migraciones.copia_previa(2)
        self.assertEqual(primera, segunda)                                             # no se hace otra copia encima
        with open(os.path.join(primera, "games_abc.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["1"]["r"], "TOP")                          # la original sigue intacta

    def test_si_la_copia_falla_no_se_migra(self):
        import migraciones
        from unittest import mock
        self.escribir(nucleo.ruta("history_abc.json"), {"1": {"r": "JUNGLE"}})
        with mock.patch("shutil.copy2", side_effect=OSError("disco lleno")):
            migraciones.check_schema()
        self.assertFalse(os.path.exists(nucleo.ruta("schema.json")))
        with open(nucleo.ruta("history_abc.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["1"]["r"], "JUNGLE")

    def test_config_guardada_por_una_version_anterior(self):
        self.escribir(nucleo.CONF_FILE, {"params": {"winrate_prior": 4}, "volume": 0.3})
        conf = nucleo.load_conf()
        self.assertEqual((conf["conf_v"], conf["volume"], conf["params"]["winrate_prior"] != 4), (nucleo.CONF_VERSION, 0.3, True))

    def test_un_valor_elegido_por_ti_se_respeta_y_una_config_nueva_no_se_migra(self):
        self.assertEqual(nucleo.migrate_conf({"params": {"winrate_prior": 7}})["params"], {"winrate_prior": 7})
        self.assertEqual(nucleo.migrate_conf({"conf_v": 99, "params": {"winrate_prior": 4}})["params"], {"winrate_prior": 4})
        self.assertEqual(nucleo.load_conf()["conf_v"], nucleo.CONF_VERSION)       # instalación nueva
        self.assertEqual(sorted(nucleo.CONF_MIGRATIONS), list(range(nucleo.CONF_VERSION)))

    def test_el_tema_nuevo_solo_se_ofrece_a_quien_no_habia_elegido_nada(self):
        casos = [({"conf_v": 1}, "pendiente"),                                                   # todo de fábrica
                 ({"conf_v": 1, "color_theme": "Predeterminado", "accent": "Dorado", "style": "Plano"}, "pendiente"),
                 ({"conf_v": 1, "color_theme": "Papel", "accent": "Tema"}, "no"),               # ya tenía otro tema
                 ({"conf_v": 1, "accent": "Cian"}, "no"),                                       # o un acento a mano
                 ({"conf_v": 1, "style": "Sobrio"}, "no")]                                      # o un estilo
        for saved, esperado in casos:
            antes = {k: v for k, v in saved.items() if k not in ("conf_v",)}
            self.assertEqual(nucleo.migrate_conf(dict(saved)).get("tema_oferta"), esperado, saved)
            self.assertEqual({k: v for k, v in nucleo.migrate_conf(dict(saved)).items() if k in antes}, antes, "la migración no toca lo elegido")

    def test_una_instalacion_nueva_arranca_con_el_tema_principal(self):
        conf = nucleo.load_conf()
        self.assertEqual((conf["color_theme"], conf["accent"], conf["tema_oferta"]), (nucleo.TEMA_PRINCIPAL, "Tema", "no"))
        import temas
        self.assertIn(nucleo.TEMA_PRINCIPAL, temas.COLORES)

    def test_una_config_que_ya_tenia_tema_no_cambia_al_actualizar(self):
        self.escribir(nucleo.CONF_FILE, {"conf_v": 1, "color_theme": "Brasa", "accent": "Tema", "volume": 0.3})
        conf = nucleo.load_conf()
        self.assertEqual((conf["color_theme"], conf["tema_oferta"], conf["conf_v"]), ("Brasa", "no", nucleo.CONF_VERSION))
        self.escribir(nucleo.CONF_FILE, {"conf_v": 1, "volume": 0.3})
        self.assertEqual(nucleo.load_conf()["color_theme"], "Predeterminado")   # el de siempre: no se cambia solo, solo se ofrece
        self.assertEqual(nucleo.load_conf()["tema_oferta"], "pendiente")

    def test_las_muestras_de_los_temas_salen_de_su_paleta(self):
        import temas
        for nombre in temas.NOMBRES:
            for oscuro in (True, False):
                m = temas.muestra(nombre, oscuro)
                self.assertEqual(len(m), 4, nombre)
                self.assertTrue(all(isinstance(c, str) and c.startswith("#") and len(c) == 7 for c in m), (nombre, m))
        self.assertEqual(temas.muestra("Escarcha", True)[2], temas.COLORES["Escarcha"]["oscuro"]["acento_consulta"])


class DiagnosticoDeCierres(unittest.TestCase):
    """Sin telemetría: lo que ayuda a entender un fallo se queda en tu PC (versión en cada error, cierres anormales y caídas nativas)."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.ctx = nucleo.datos_en(self.tmp)
        self.ctx.__enter__()
        nucleo._DIAG["last"] = ""

    def tearDown(self):
        import faulthandler
        faulthandler.disable()
        if nucleo._NATIVO["f"]:
            nucleo._NATIVO["f"].close()
            nucleo._NATIVO["f"] = None
        self.ctx.__exit__(None, None, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def leer(self, nombre):
        p = nucleo.ruta(nombre)
        if not os.path.exists(p):
            return ""
        with open(p, encoding="utf-8") as f:
            return f.read()

    def test_cada_error_lleva_la_version(self):
        nucleo.log_error("algo se rompió")
        self.assertIn(f"  v{core.APP_VERSION}  algo se rompió", self.leer("error.log"))

    def test_un_cierre_anormal_se_nota_al_volver_a_abrir(self):
        nucleo.empezar_sesion()
        self.assertNotIn("no se cerró", self.leer("diag.log"))
        nucleo.empezar_sesion()                       # la anterior no llamó a terminar_sesion
        self.assertIn("no se cerró normalmente", self.leer("diag.log"))
        nucleo.terminar_sesion()
        self.assertFalse(os.path.exists(nucleo.ruta("ejecutando.lock")))
        nucleo._DIAG["last"] = ""
        antes = self.leer("diag.log").count("no se cerró")
        nucleo.empezar_sesion()
        self.assertEqual(self.leer("diag.log").count("no se cerró"), antes)

    def test_el_informe_no_enseña_tu_carpeta(self):
        casa = os.path.expanduser("~")
        nucleo.diag("algo en " + os.path.join(casa, "x"))
        self.assertNotIn(casa, core.diagnostics())
