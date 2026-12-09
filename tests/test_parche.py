"""El parche que se juega frente al último publicado, y la referencia del anterior cuando faltan datos."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402
from unittest import mock

VERSIONES = ["16.24.1", "16.23.1", "16.22.1"]


class ConParche(unittest.TestCase):
    def setUp(self):
        self.antes = (nucleo.PARCHE_CLIENTE, nucleo.VERSIONES_DD, nucleo.DD_VERSION)
        nucleo.PARCHE_CLIENTE, nucleo.VERSIONES_DD, nucleo.DD_VERSION = "", list(VERSIONES), "16.24.1"

    def tearDown(self):
        nucleo.PARCHE_CLIENTE, nucleo.VERSIONES_DD, nucleo.DD_VERSION = self.antes


class ElParcheQueSeJuega(ConParche):
    def test_manda_el_del_cliente(self):
        self.assertEqual((nucleo.parche_juego(), nucleo.juego_atrasado(), nucleo.parche_pedido()), ("16.24", False, ""))
        self.assertTrue(core.ajustar_parche("16.23.8418428+branch.releases-16-23.code.public", {}))
        self.assertEqual((nucleo.parche_juego(), nucleo.DD_VERSION, nucleo.juego_atrasado(), nucleo.parche_pedido()), ("16.23", "16.23.1", True, "16.23"))
        self.assertFalse(core.ajustar_parche("16.23.1", {}), "sin cambios no hay que releer nada")

    def test_una_respuesta_que_no_se_entiende_no_cambia_nada(self):
        for v in ("", None, "{}", "lolpatch_7.20"):
            self.assertFalse(core.ajustar_parche(v, {}))
        self.assertEqual((nucleo.PARCHE_CLIENTE, nucleo.DD_VERSION), ("", "16.24.1"))

    def test_juego_actualizado_con_la_app_abierta_trae_los_campeones_nuevos(self):
        champs = {1: {"name": "Antiguo"}}

        def releer():
            nucleo.VERSIONES_DD = ["16.25.1"] + VERSIONES
            return {1: {"name": "Antiguo"}, 2: {"name": "Recién salido"}}
        with mock.patch.object(core, "load_champions", releer):
            self.assertTrue(core.ajustar_parche("16.25.99", champs))
        self.assertEqual((sorted(champs), nucleo.DD_VERSION, core.faltan_datos_del_parche()), ([1, 2], "16.25.1", False))

    def test_si_riot_aun_no_ha_publicado_los_datos_se_sigue_y_se_vuelve_a_mirar(self):
        with mock.patch.object(core, "load_champions", side_effect=SystemExit("sin red")):
            self.assertTrue(core.ajustar_parche("16.25.1", {}))
        self.assertEqual((nucleo.parche_juego(), nucleo.DD_VERSION, core.faltan_datos_del_parche()), ("16.25", "16.24.1", True))

    def test_el_anterior_del_primer_parche_del_ano(self):
        nucleo.VERSIONES_DD = ["17.1.1", "16.24.1", "16.23.1"]
        self.assertEqual((nucleo.parche_anterior("17.1"), nucleo.parche_anterior("16.24"), nucleo.publico("17.1")), ("16.24", "16.23", "27.1"))
        nucleo.VERSIONES_DD = []
        self.assertEqual((nucleo.parche_anterior("17.1"), nucleo.parche_anterior("16.10"), nucleo.orden("16.9") < nucleo.orden("16.10")), ("", "16.9", True))

    def test_las_claves_solo_avisan_si_tu_parche_es_posterior(self):
        import claves
        with mock.patch.object(claves, "load", lambda: {"patch": "26.9"}):
            self.assertEqual([claves.stale(v) for v in ("16.10", "16.9", "16.8", "")], ["26.10", "", "", ""])


class ReferenciaDelParcheAnterior(ConParche):
    def filas(self, n, juegos=1000, wr=50.0):
        return {str(i): {"wr": wr, "pr": 5, "br": 1, "games": juegos, "d": 0} for i in range(n)}

    def pedir_meta(self, por_parche):
        import meta
        with mock.patch.object(meta, "_fetch", lambda patch, lane, tier: (por_parche.get(patch, {}), 50)):
            return meta.load(tempfile.mkdtemp(), "17.1", "gold_plus", anterior="16.24")

    def test_sin_partidas_del_parche_nuevo_se_usan_las_del_anterior(self):
        d = self.pedir_meta({"16.24": self.filas(30)})
        self.assertEqual((d["patch"], d["current"], d.get("ref")), ("16.24", "17.1", None))

    def test_a_medias_cada_campeon_sin_muestra_se_queda_entero_con_el_anterior(self):
        d = self.pedir_meta({"17.1": self.filas(25, 300, 60.0), "16.24": self.filas(40)})
        self.assertEqual((d["patch"], d["ref"], d["refilled"]), ("17.1", "16.24", 15))
        top = d["lanes"]["top"]
        self.assertEqual((len(top), top[0]["wr"], top[30]["wr"], top[30].get("ant")), (40, 60.0, 50.0, True))

    def test_relleno_sin_mezclar_lineas_de_dos_parches(self):
        import meta
        cur = {"top": {}, "support": {"7": {"games": 300}}}
        old = {"top": {"7": {"games": 9000}}, "support": {"7": {"games": 100}}}
        self.assertEqual(meta.fill_from(cur, old), 1)
        self.assertEqual((cur["top"]["7"]["games"], cur["support"]["7"]["games"]), (9000, 100))

    def pedir_build(self, por_parche, caches=None):
        """`por_parche`: parche pedido («» = el de la web) -> partidas de la build, o None si no hay datos."""
        import builds
        import urllib.error
        pedidas = []

        class Respuesta:
            def __init__(self, g): self.g = g
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return str(self.g).encode()

        def abrir(req, timeout=0):
            u = req.full_url
            p = u.split("&patch=")[1] if "&patch=" in u else ""
            pedidas.append(p)
            if por_parche.get(p) is None:
                raise urllib.error.HTTPError(u, 404, "no", {}, None)
            return Respuesta(por_parche[p])
        with mock.patch("urllib.request.urlopen", abrir), mock.patch.object(builds, "parse", lambda h: {"v": 3, "stats": {"core": {"games": int(h)}}}), \
                mock.patch.object(builds, "patch_of", lambda h: ""), mock.patch.object(builds, "fetch_rune_pages", lambda *a: []):
            d = builds.load(caches or tempfile.mkdtemp(), {"icon": "Leona", "name": "Leona"}, "support")
        return (d["stats"]["core"]["games"] if d else None), pedidas

    def test_build_del_parche_nuevo_sin_datos_o_casi(self):
        self.assertEqual(self.pedir_build({"": 5000}), (5000, [""]))
        self.assertEqual(self.pedir_build({"16.23": 4000})[0], 4000, "sin página del parche nuevo, la del anterior")
        self.assertEqual(self.pedir_build({"": 20, "16.23": 4000})[0], 4000, "con 20 partidas no se elige nada")
        self.assertEqual(self.pedir_build({"": 20})[0], 20, "si no hay otra cosa, la poca muestra vale más que nada")

    def test_juego_atrasado_pide_tu_parche(self):
        nucleo.PARCHE_CLIENTE = "16.23"
        self.assertEqual(self.pedir_build({"16.23": 5000}), (5000, ["16.23"]))


class TemporadaNueva(unittest.TestCase):
    def test_la_temporada_anterior_queda_de_referencia(self):
        vieja = {"champs": {"89": [100, 60]}, "matchups": {"89:412": [10, 6]}}
        p = core.temporada_anterior(vieja, {"89": [3, 1]})
        self.assertEqual(p["champs"], vieja["champs"])
        self.assertEqual(core.temporada_anterior({"champs": {"89": [3, 1]}, "prev": p}, {"89": [20, 9]})["champs"], vieja["champs"])
        self.assertIsNone(core.temporada_anterior({"champs": {"89": [40, 20]}, "prev": p}, {"89": [55, 30]}), "con la mitad de partidas ya vale la nueva sola")

    def test_dentro_de_una_temporada_no_se_guarda_nada(self):
        self.assertIsNone(core.temporada_anterior({"champs": {"89": [100, 60]}}, {"89": [104, 62]}))
        self.assertIsNone(core.temporada_anterior({"champs": {"89": [100, 60]}}, {}), "una página sin datos no es una temporada nueva")
        self.assertIsNone(core.temporada_anterior({}, {"89": [2, 1]}))

    def test_al_leer_se_suman(self):
        conf = {"opgg_name": "x", "opgg_region": "euw", "opgg_tag": "y"}
        antes, nucleo.CACHE = nucleo.CACHE, tempfile.mkdtemp()
        try:
            nucleo.write_json(core.opgg_path(conf), {"champs": {"89": [3, 1]}, "matchups": {},
                                                     "prev": {"champs": {"89": [100, 60], "412": [5, 5]}, "matchups": {"89:412": [10, 6]}}})
            s = core.load_season({}, conf)
        finally:
            nucleo.CACHE = antes
        self.assertEqual((s["champs"], s["matchups"]), ({89: [103, 61], 412: [5, 5]}, {(89, 412): [10, 6]}))


class AvisoDeCambiosDelCampeon(ConParche):
    def notas(self, d, v, veredicto):
        import parche
        os.makedirs(os.path.join(d, "parche"), exist_ok=True)
        ficha = {"kind": "champion", "name": "Leona", "href": ".../champions/leona/", "verdict": veredicto, "blocks": []}
        with open(os.path.join(d, "parche", f"notas_{v}.json"), "w", encoding="utf-8") as f:
            json.dump({"schema": parche.VERSION, "sections": [{"kind": "champions", "groups": [{"entries": [ficha]}]}]}, f)

    def test_se_pregunta_por_una_version_concreta(self):
        import parche
        d = tempfile.mkdtemp()
        champs = {89: {"name": "Leona", "icon": "Leona"}}
        self.notas(d, "26.23", "buff")
        self.notas(d, "26.24", "nerf")
        with open(os.path.join(d, "parche", "lista.json"), "w", encoding="utf-8") as f:
            json.dump({"versions": ["26.24", "26.23"]}, f)
        self.assertEqual(parche.latest_version(d), "26.24")
        self.assertEqual([parche.latest_effect(d, champs, v)[89]["verdict"] for v in ("26.23", "26.24", "26.23")], ["buff", "nerf", "buff"])
        self.assertEqual(parche.latest_effect(d, champs)[89]["verdict"], "nerf")
        self.assertTrue(parche.anteriores("26.9", "26.10"))
        self.assertFalse(parche.anteriores("26.10", "26.10"))


if __name__ == "__main__":
    unittest.main()
