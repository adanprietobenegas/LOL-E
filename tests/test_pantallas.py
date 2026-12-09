"""Pantallas, temas, ayuda y recorrido guiado."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class Sonidos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        sounds.CACHE_DIR = self.tmp

    def test_valores_por_defecto_de_cada_fase(self):
        conf = {"sound": "Campana", "phase_sounds": {}}
        self.assertEqual(sounds.phase_cfg(conf, "ban"), ("Campana", ""))        # sin ajuste propio: el sonido general
        self.assertEqual(sounds.phase_cfg(conf, "locked")[0], "Arpegio")
        self.assertEqual(sounds.phase_cfg(conf, "start")[0], sounds.NONE)

    def test_ajuste_propio(self):
        conf = {"phase_sounds": {"pick": {"sound": sounds.FILE, "file": "x.wav"}}}
        self.assertEqual(sounds.phase_cfg(conf, "pick"), (sounds.FILE, "x.wav"))

    def test_wav_propio_se_escala_al_volumen(self):
        src = os.path.join(self.tmp, "u.wav")
        with wave.open(src, "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(22050)
            f.writeframes(struct.pack("<2000h", *(int(20000 * math.sin(i / 5)) for i in range(2000))))
        out = sounds._scaled_wav(src, 0.5)
        with wave.open(out) as f:
            peak = max(struct.unpack("<2000h", f.readframes(2000)))
        self.assertTrue(9000 < peak < 11000, peak)

    def test_archivo_inexistente_o_no_wav(self):
        self.assertFalse(sounds.play_file(os.path.join(self.tmp, "no.wav"), 0.5))
        mp3 = os.path.join(self.tmp, "a.mp3")
        open(mp3, "w").close()
        self.assertFalse(sounds.play_file(mp3, 0.5))

    def test_play_phase_respeta_el_interruptor_y_el_respaldo(self):
        calls = []
        real_alert, real_file = sounds.play_alert, sounds.play_file
        try:
            sounds.play_alert = lambda s, v: calls.append(("a", s, v))
            sounds.play_file = lambda p, v: (calls.append(("f", p)), False)[1]
            sounds.play_phase({"beep": False}, "found")
            self.assertEqual(calls, [])
            sounds.play_phase({"beep": True, "volume": .4, "sound": "Pulso",
                               "phase_sounds": {"pick": {"sound": sounds.FILE, "file": "z.wav"}}}, "pick")
            self.assertEqual(calls, [("f", "z.wav"), ("a", "Pulso", .4)])   # el archivo falla: suena el general
        finally:
            sounds.play_alert, sounds.play_file = real_alert, real_file


class ClavesDelCampeon(unittest.TestCase):
    def test_archivo_valido_y_con_los_casos_conocidos(self):
        import claves
        d = claves.load()
        self.assertTrue(d["patch"] and len(d["champs"]) > 50)
        for k, v in d["champs"].items():
            self.assertTrue(v["n"] and v["c"], k)
            for tipo, texto in v["c"]:
                self.assertIn(tipo, claves.TIPOS, k)
                self.assertTrue(10 < len(texto) <= 260, (k, len(texto)))
        kaisa = " ".join(t for _, t in claves.for_champ("Kaisa"))
        self.assertIn("100", kaisa)                      # umbrales de evolución
        cas = " ".join(t for _, t in claves.for_champ("Cassiopeia")).lower()
        self.assertIn("sí puede comprar botas", cas)     # error de la primera pasada, corregido
        self.assertNotIn("no puede comprar botas", cas)
        self.assertEqual(claves.for_champ("NoExiste"), [])
        self.assertEqual(claves.for_champ(None), [])

    def test_aviso_de_parche(self):
        import claves
        self.assertEqual(claves.patch_of("16.22.1"), "26.22")
        self.assertEqual(claves.patch_of(""), "")
        a, b = (int(x) for x in claves.load()["patch"].split("."))   # solo avisa de un parche posterior al verificado, no de uno anterior
        self.assertEqual(claves.stale(f"{a - 10}.{b}.1"), "")
        self.assertEqual(claves.stale(f"{a - 10}.{b - 1}.1"), "")
        self.assertEqual(claves.stale(f"{a - 10}.{b + 1}.1"), f"{a}.{b + 1}")
        self.assertEqual(claves.stale("basura"), "")

    def test_el_archivo_de_la_app_sale_del_documento_verificado(self):
        src = json.load(open(os.path.join(ROOT, "docs", "rediseno", "claves_campeones.json"), encoding="utf-8"))["campeones"]
        import claves
        for k in claves.load()["champs"]:
            self.assertIn(k, src)


class Temas(unittest.TestCase):
    ROLES = ("bg", "s1", "s2", "text", "text2", "acento_consulta", "acento_vivo", "positivo", "negativo", "aliado", "rival", "aviso")

    @staticmethod
    def lum(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]

    def cr(self, a, b):
        la, lb = sorted((self.lum(a), self.lum(b)), reverse=True)
        return (la + .05) / (lb + .05)

    def test_todos_los_temas_tienen_los_dos_modos_y_contraste(self):
        import temas
        for nombre, t in {**temas.COLORES, **temas.LOOKS}.items():
            for modo in ("oscuro", "claro"):
                m = t[modo]
                self.assertTrue(all(r in m for r in self.ROLES), (nombre, modo))
                for r in ("text", "text2"):
                    self.assertGreaterEqual(self.cr(m[r], m["s2"]), 4.5, (nombre, modo, r))
                for r in ("positivo", "negativo", "aliado", "rival", "aviso"):
                    self.assertGreaterEqual(self.cr(m[r], m["s2"]), 4.4, (nombre, modo, r))   # 4,4: margen de redondeo del cálculo

    def test_estilos_y_looks_tienen_todos_los_tokens(self):
        import temas
        for nombre, e in {**temas.ESTILOS, **temas.FORMA_LOOKS}.items():
            for k in ("radio", "bw", "sombra", "borde", "filo", "sombra_color", "doble", "titulo", "nota"):
                self.assertIn(k, e, (nombre, k))
        for nombre in temas.LOOKS:
            self.assertIn(nombre, temas.FORMA_LOOKS)

    def test_aplicar_cambia_paleta_estilo_y_tipografia(self):
        import temas, ui_kit
        try:
            temas.apply({"color_theme": "Terminal", "style": "Plano"})
            self.assertEqual(ui_kit.BODY, "Consolas")
            self.assertEqual(temas.style()["titulo"], "corchetes")
            self.assertEqual(ui_kit.PAL["fg"][1].upper(), "#C8F5D0")
            temas.apply({"color_theme": "Abisal", "style": "Brutal"})
            self.assertEqual(ui_kit.BODY, "Segoe UI")        # un tema de color no cambia la tipografía
            self.assertEqual(temas.style()["bw"], 2)
        finally:
            temas.apply({"color_theme": "Predeterminado", "style": "Plano"})
        self.assertEqual(tuple(ui_kit.PAL["bg"]), temas._DEFAULT_PAL["bg"])
        self.assertNotIn("Tema", ui_kit.ACCENTS)


class TourDeLaDemostracion(unittest.TestCase):
    def test_las_lecciones_son_validas(self):
        import tour
        self.assertEqual(set(tour.RECORRIDO) - set(tour.LESSONS), set())
        validos = set(tour.TARGETS) | set(tour.REGISTRADOS)
        for lid, lesson in tour.LESSONS.items():
            self.assertTrue(lesson["steps"], lid)
            for i, s in enumerate(lesson["steps"]):
                donde = f"{lid} paso {i + 1}"
                self.assertIn(s["scene"], (None,) + tour.SCENES, donde)
                self.assertIn(s["page"], (None,) + tour.PAGES, donde)
                self.assertIn(s.get("act"), (None,) + tour.ACTS, donde)
                self.assertTrue(s["target"] is None or s["target"] in validos, f"{donde}: el elemento «{s['target']}» no existe")
                self.assertLessEqual(len(s["title"].split()), 5, f"{donde}: el título debe tener de 3 a 5 palabras")
                self.assertLessEqual(tour.words(s["text"]), 30, f"{donde}: el texto debe ser corto (unas 25 palabras)")

    def test_las_preguntas_de_la_ayuda_enlazan_con_lecciones_reales(self):
        import ayuda, tour
        ids = {t[0] for t in ayuda.TOPICS}
        for pregunta, leccion in tour.PREGUNTAS.items():
            self.assertIn(pregunta, ids)
            self.assertIn(leccion, tour.LESSONS)
        self.assertIn("runas_builds", tour.PREGUNTAS)       # la pregunta estrella tiene su lección
        self.assertIn("en_partida", tour.PREGUNTAS)

    def test_todos_los_ids_registrados_se_anotan_en_alguna_pantalla(self):
        import tour
        codigo = " ".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in os.listdir(ROOT) if f.startswith("ui_") and f.endswith(".py"))
        for tid in tour.REGISTRADOS:
            self.assertIn(f'reg("{tid}"', codigo, f"nadie anota «{tid}»: el tour no lo encontraría")

    def test_los_datos_de_ejemplo_son_deterministas_y_no_son_de_nadie(self):
        import demo_data
        a, b = demo_data.history_entries(1_800_000_000_000), demo_data.history_entries(1_800_000_000_000)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 80)
        self.assertEqual(demo_data.PROFILE["name"], "Jugador")


class FilasDeLaBarraIrA(unittest.TestCase):
    def test_reparto(self):
        from ui_kit import flow
        self.assertEqual(flow([50, 50, 50], 106), [[0, 1], [2]])
        self.assertEqual(flow([50, 50, 50], 400), [[0, 1, 2]])
        self.assertEqual(flow([500, 20], 100), [[0], [1]])   # uno que no cabe va solo
        self.assertEqual(flow([], 100), [])


class UltimaPartida(unittest.TestCase):
    def test_hace_cuanto(self):
        from ui_sections import ago_text
        now = 1_000_000
        f = lambda s: ago_text((now - s) * 1000, now)
        self.assertEqual((f(20), f(600), f(7200), f(90000), f(5 * 86400)), ("hace 1 min", "hace 10 min", "hace 2 h", "ayer", "hace 5 días"))
        self.assertEqual(ago_text(0, now), "")


class ParcheEncendida(unittest.TestCase):
    """Desde la 1.23.0 la pantalla «Parche» está encendida: aparece en la barra, en la Ayuda y en la demostración."""

    def test_encendida_aparece_en_todos_los_sitios(self):
        import parche, ui_rail, ayuda, tour
        if not parche.ACTIVO:
            self.skipTest("LOLE_PARCHE=0: apagada a propósito")
        self.assertIn("Parche", [i[0] for i in ui_rail.ITEMS])
        self.assertIn("Parche", ayuda.PAGES)
        self.assertIn("parche", tour.LESSONS)
        self.assertIn("parche", tour.OTRAS)
        self.assertEqual(tour.PREGUNTAS.get("parche"), "parche")


class ParcheReservada(unittest.TestCase):
    """La pantalla «Parche» está reservada hasta revisarla con un parche real: sin `parche.ACTIVO` no se ve en ningún sitio."""

    def test_apagada_no_aparece(self):
        import parche, ui_rail, ayuda, tour
        if parche.ACTIVO:
            self.skipTest("LOLE_PARCHE=1: la pantalla está encendida a propósito")
        self.assertNotIn("Parche", [i[0] for i in ui_rail.ITEMS])
        self.assertNotIn("Parche", ayuda.PAGES)
        self.assertNotIn("parche", [t[0] for t in ayuda.TOPICS])
        self.assertNotIn("parche", tour.LESSONS)
        self.assertNotIn("parche", tour.OTRAS)
        self.assertNotIn("parche", tour.PREGUNTAS)


class AyudaDeLaApp(unittest.TestCase):
    def test_cada_pregunta_apunta_a_una_pagina_que_existe(self):
        import ayuda
        ids = [t[0] for t in ayuda.TOPICS]
        self.assertEqual(len(ids), len(set(ids)))
        for tid, q, a, dest, kw in ayuda.TOPICS:
            self.assertTrue(dest == "ajustes" or dest in ayuda.PAGES, tid)
            self.assertLessEqual(len(a), 330, f"{tid}: la respuesta es larga; una o dos frases")
            self.assertTrue(q.startswith("¿") and q.endswith("?"), tid)

    def test_todas_las_paginas_de_la_barra_tienen_ayuda(self):
        import ayuda, ui_rail
        for key, _icon, _label, _live in ui_rail.ITEMS:
            self.assertIn(key, ayuda.PAGES)
            self.assertEqual(len(ayuda.PAGES[key]), 4)
        self.assertIn("Datos", ayuda.PAGES)

    def test_glosario(self):
        import ayuda
        for termino, texto in ayuda.GLOSARIO.items():
            self.assertEqual(termino, termino.upper())
            self.assertLessEqual(len(texto), 140, termino)       # un globo, no un párrafo
        self.assertIsNotNone(ayuda.glossary("kda medio"))
        self.assertIsNone(ayuda.glossary("cosa inventada"))

    def test_buscador_sin_acentos_y_con_varias_palabras(self):
        import ayuda
        self.assertEqual(len(ayuda.search("")), len(ayuda.TOPICS))
        self.assertIn("runas_builds", [t[0] for t in ayuda.search("RUNAS")])
        self.assertIn("seguro", [t[0] for t in ayuda.search("sancion")])           # sin tilde
        self.assertIn("seguro", [t[0] for t in ayuda.search("sanción riot")])      # con tilde y dos palabras
        self.assertEqual(ayuda.search("zzzz nada"), [])
        self.assertEqual([t[0] for t in ayuda.search("datos")][0], "que_es")       # respeta el orden del catálogo

    def test_los_nombres_de_la_barra_coinciden_con_la_ayuda(self):
        import ayuda, ui_rail
        for key, _icon, label, live in ui_rail.ITEMS:
            esperado = "En vivo" if key == "Partida" else label    # la ayuda llama a la página por el nombre que tiene en modo en vivo
            self.assertEqual(ayuda.PAGES[key][0], esperado)


class PistasDeLaPrimeraVez(unittest.TestCase):
    def test_toca_la_primera_no_vista_y_con_espera(self):
        import pistas
        vis = {"inicio.grafica", "inicio.perfil", "no.existe"}
        self.assertEqual(pistas.toca({}, vis, 100.0), "inicio.perfil")                        # sigue el orden
        self.assertEqual(pistas.toca({"pistas_vistas": ["inicio.perfil"]}, vis, 100.0), "inicio.grafica")
        self.assertIsNone(pistas.toca({"pistas_vistas": ["inicio.perfil", "inicio.grafica"]}, vis, 100.0))
        self.assertIsNone(pistas.toca({"pistas": False}, vis, 100.0))                         # el interruptor manda
        self.assertIsNone(pistas.toca({}, vis, 101.0, last=100.0))                            # espera entre pistas
        self.assertIsNone(pistas.toca({}, set(), 100.0))                                      # nada en pantalla

    def test_marcar_y_reiniciar(self):
        import pistas
        c = {}
        pistas.marcar(c, "inicio.grafica")
        pistas.marcar(c, "inicio.grafica")
        self.assertEqual(c["pistas_vistas"], ["inicio.grafica"])
        pistas.reiniciar(c)
        self.assertEqual(c["pistas_vistas"], [])

    def test_todas_las_pistas_tienen_texto(self):
        import pistas
        for tid in pistas.ORDEN:
            self.assertTrue(pistas.texto(tid), tid)


class VentanasSencillasDeTk(unittest.TestCase):
    """La vista rápida y la ventana de uso son de Tk sencillo: los colores de la paleta (claro, oscuro) hay que darlos ya resueltos."""

    def test_se_abren_sin_error_de_color(self):
        import tempfile, os, types, tkinter as tk
        import ui_kit, uso
        from ui_uso import VentanaUso
        from ui_vistazo import Vistazo
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("sin pantalla")
        try:
            u = uso.Uso(os.path.join(tempfile.mkdtemp(), "u.json"))
            uso.sumar(u.data, "partida", "partida", secs=60, veces=1)
            ui = types.SimpleNamespace(root=root, uso=u, tab_names={"partida": "Partida"}, status=lambda m: None,
                                     kit=types.SimpleNamespace(hexm=lambda c: ui_kit.hexc(c, True)))   # como la ventana real: hexm vive en el kit, no en la ventana
            v = VentanaUso(ui)
            v.abrir()
            root.update()
            q = Vistazo(ui)
            q.abrir()
            root.update()
            q.cerrar()
        finally:
            root.destroy()


class IconoConBordeDeLaPaleta(unittest.TestCase):
    """El icono de un campeón con un borde de la paleta (par claro/oscuro) tiene que salir: antes fallaba en silencio y se quedaba el recuadro con las tres letras."""

    def test_el_borde_en_par_no_rompe_el_icono(self):
        import os, tempfile, ui_kit
        from PIL import Image
        import customtkinter as ctk
        try:
            root = ctk.CTk()
        except Exception:
            self.skipTest("sin pantalla")
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "icons"))
        Image.new("RGBA", (120, 120), (200, 30, 30, 255)).save(os.path.join(d, "icons", "Prueba.png"))
        old = nucleo.CACHE
        nucleo.CACHE = d
        try:
            k = ui_kit.Kit(root, dict(nucleo.DEFAULT_CONF), {1: {"name": "Prueba", "icon": "Prueba", "tags": []}}, lambda ev: None)
            self.assertIsNotNone(k.icon(1, 48, k.acc))                      # el par de la paleta
            self.assertIsNotNone(k.icon(1, 48, k.hexm(k.acc)))              # y uno ya resuelto
        finally:
            nucleo.CACHE = old
            root.destroy()


class AtajoDelGrupo(unittest.TestCase):
    """El atajo «Tu dúo» de la selección cambia de nombre cuando el grupo es de más de dos."""

    def test_nombre_segun_el_grupo(self):
        import types
        import ui_sections as us
        for n, esperado in ((1, "Tu dúo"), (2, "Tu trío"), (3, "Tu grupo"), (4, "Tu grupo")):
            yo = types.SimpleNamespace(ctx={"n": n})
            sec = types.SimpleNamespace(mates=lambda ctx, n=n: ["x"] * n)
            self.assertEqual(us.JumpBar.label(yo, "Tu dúo", sec), esperado)
        yo = types.SimpleNamespace(ctx={})
        self.assertEqual(us.JumpBar.label(yo, "Tu campeón", types.SimpleNamespace()), "Tu campeón")

    def test_nombres_largos_no_se_cortan_a_medias(self):
        import ui_sections as us
        self.assertEqual(us.SelectRisers.short("Twisted Fate"), "Twisted Fate")
        self.assertTrue(us.SelectRisers.short("Nunu y Willump").endswith("…"))


class VistaRapida(unittest.TestCase):
    def test_contenido(self):
        import ui_vistazo
        self.assertEqual(ui_vistazo.contenido(None), ("", "Sin partida en curso", "", False))
        r = ui_vistazo.contenido({"t": 754, "compra": "Compra Botas", "lista": True, "aviso": "El dragón sale pronto."})
        self.assertEqual(r, ("12:34", "Compra Botas", "El dragón sale pronto.", True))
        self.assertEqual(ui_vistazo.contenido({"t": 5})[:2], ("0:05", "Sin compra que proponer"))


class UnaSolaListaDePantallas(unittest.TestCase):
    """Añadir una pantalla es una fila en `pantallas.TODAS`; estas pruebas dicen qué más le falta."""

    def test_cada_pantalla_tiene_vista_en_la_ventana(self):
        import inspect, gui, pantallas
        fuente = inspect.getsource(gui.GUI.build_views)
        for vista in pantallas.VISTAS:
            self.assertIn(f"self.{vista}_view = ", fuente, vista)

    def test_cada_pantalla_tiene_ayuda_e_icono(self):
        import ayuda, pantallas, ui_rail
        otro = ui_rail.icon("list", (0, 0, 0)).tobytes()   # el dibujo que sale cuando un icono no está definido
        for p in pantallas.activas():
            self.assertIn(p.clave, ayuda.PAGES, p.clave)
            self.assertEqual(ayuda.PAGES[p.clave][0], p.vivo or p.nombre, p.clave)
            if p.icono and p.icono != "list":
                self.assertNotEqual(ui_rail.icon(p.icono, (0, 0, 0)).tobytes(), otro, p.icono)

    def test_las_claves_no_se_repiten(self):
        import pantallas
        for campo in ("pagina", "clave", "vista"):
            valores = [getattr(p, campo) for p in pantallas.TODAS if getattr(p, campo)]
            self.assertEqual(len(valores), len(set(valores)), campo)


class OrdenDePintadoDeLaSeleccion(unittest.TestCase):
    """Las tarjetas se pintan de arriba abajo según la fase, para que lo primero que se ve sea lo primero que sale."""

    def pintar(self, kind):
        import gui
        from types import SimpleNamespace as NS
        hechas = []
        sec = {n: NS(refresh=lambda c, f, n=n: hechas.append(n)) for n in gui.GUI.ORDERS["pick"]}
        jump = NS(refresh=lambda c, f: hechas.append("jump"))
        lienzo = NS(bbox=lambda x: (0, 0, 0, 100), yview=lambda: (0.0, 1.0), yview_moveto=lambda y: None)
        yo = NS(ORDERS=gui.GUI.ORDERS, sec=sec, jump=jump, select_secs=list(sec.values()) + [jump], _order_kind=kind, running=True,
                order_select=lambda c: False, kit=NS(anim=False), body=NS(_parent_canvas=lienzo), select_view=NS(winfo_reqheight=lambda: 500),
                root=NS(after=lambda ms, fn: fn(), update_idletasks=lambda: None), anotar_pintado=lambda: hechas.append("anotado"))
        gui.GUI.refresh_select(yo, {})
        return hechas

    def test_se_pinta_en_el_orden_de_la_pantalla(self):
        import gui
        for kind, nombres in gui.GUI.ORDERS.items():
            self.assertEqual(self.pintar(kind), nombres + ["jump", "anotado"], kind)

    def test_todas_las_fases_tienen_los_mismos_bloques(self):
        import gui
        bloques = sorted(gui.GUI.ORDERS["pick"])
        for kind, nombres in gui.GUI.ORDERS.items():
            self.assertEqual(sorted(nombres), bloques, kind)   # si a una le falta uno, ese bloque no se repintaría en esa fase
