"""Builds, runas, hechizos, parche y fuentes de datos."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class BuildSinRed(unittest.TestCase):
    def setUp(self):
        import builds, tempfile
        self.b, self.d = builds, tempfile.mkdtemp()

    def guardada(self, edad):
        import json, os, time
        p = self.b._path(self.d, GAREN, "top", None)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump({"ts": time.time() - edad, "data": {"v": 3, "runes": {"keystone": 1}, "items": {"core": [1]}, "patch": "26.21"}}, open(p, "w"))

    def pagina(self, texto):
        import io
        from unittest import mock
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = texto.encode()
        return mock.patch("builds.urllib.request.urlopen", return_value=r)

    def test_sin_red_se_usa_lo_guardado_con_su_marca(self):
        from unittest import mock
        self.guardada(self.b.TTL + 100)
        with mock.patch("builds.urllib.request.urlopen", side_effect=OSError("sin red")):
            d = self.b.load(self.d, GAREN, "top")
        self.assertTrue(d["stale"])
        self.assertEqual(d["patch"], "26.21")
        import ui_build
        self.assertIn("últimos datos guardados", ui_build.source_note(d))

    def test_sin_red_ni_guardado_el_error_es_claro(self):
        from unittest import mock
        with mock.patch("builds.urllib.request.urlopen", side_effect=OSError("sin red")):
            with self.assertRaises(RuntimeError) as cm:
                self.b.load(self.d, GAREN, "top")
        self.assertIn("No se pudo leer", str(cm.exception))

    def test_pagina_con_otro_formato_se_avisa(self):
        self.guardada(self.b.TTL + 100)
        with self.pagina("<html>" + "x" * 6000 + "</html>"):
            d = self.b.load(self.d, GAREN, "top")          # hay guardado: se usa, pero marcado
        self.assertTrue(d.get("stale"))
        import shutil, tempfile
        vacio = tempfile.mkdtemp()
        with self.pagina("<html>" + "x" * 6000 + "</html>"):
            with self.assertRaises(RuntimeError) as cm:
                self.b.load(vacio, GAREN, "top")
        self.assertIn("cambiado el formato", str(cm.exception))


class Op_ggSinRed(unittest.TestCase):
    def test_sin_red_se_usa_lo_guardado_y_se_marca(self):
        import json, os, tempfile, time
        from unittest import mock
        import opgg_builds, aram_builds, trends, matchups
        d = tempfile.mkdtemp()
        champ = {"icon": "Garen", "name": "Garen"}
        os.makedirs(os.path.join(d, "builds"))
        for mod, nombre, arg in ((opgg_builds, f"opgg_{matchups.slug(champ)}_top.json", "top"), (aram_builds, f"mode_aram_{matchups.slug(champ)}.json", "aram")):
            json.dump({"ts": time.time() - 99 * 86400, "data": {"v": 1, "core": [1], "boots": [2]}}, open(os.path.join(d, "builds", nombre), "w"))
            with mock.patch.object(mod, "_fetch", side_effect=OSError("sin red")):
                r = mod.load(d, champ, arg)
            self.assertTrue(r["stale"])
            with mock.patch.object(mod, "_fetch", return_value="<html>otro formato</html>"):
                self.assertTrue(mod.load(d, champ, arg)["stale"])                 # la página cambió y ya no se sabe leer: también lo guardado
        vacio = tempfile.mkdtemp()
        with mock.patch.object(opgg_builds, "_fetch", side_effect=OSError("sin red")):
            with self.assertRaises(OSError):
                opgg_builds.load(vacio, champ, "top")                              # sin nada guardado sigue fallando
        json.dump({"v": trends.VERSION, "ts": time.time() - 99 * 3600, "patch": "16.20", "region": "all", "lanes": {"top": {"1": {"g": 5}}}}, open(os.path.join(d, "trends.json"), "w"))
        with mock.patch.object(trends, "_fetch", return_value={}):
            self.assertTrue(trends.load(d, "16.21")["stale"])


class PuestoOpgg(unittest.TestCase):
    def test_si_la_pagina_pierde_el_puesto_se_conserva_el_ultimo(self):
        import json, tempfile, time
        from unittest import mock
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        tmp = tempfile.mkdtemp()
        conf = {"opgg_name": "N", "opgg_tag": "T", "opgg_region": "euw", "opgg_enabled": True, "opgg_update_hours": 0, "opgg_update_games": 0}
        champs = "".join('{"id":%d,"play":10,"win":5,"lose":5,"match_up_stats":[]}' % i for i in range(1, 7))
        con = champs + 'Ladder Rank <span class="x">1,000</span> (12.5% of top)'
        sin = champs
        old_cache, old_try = nucleo.CACHE, l._opgg_last_try
        nucleo.CACHE = tmp
        try:
            for html, esperado in ((con, {"rank": 1000, "top": 12.5}), (sin, {"rank": 1000, "top": 12.5})):
                l._opgg_last_try = 0
                with mock.patch.object(l, "fetch_opgg", return_value=html):
                    l.maybe_update_opgg(conf, {}, {"games": 5}, force=True)
                self.assertEqual(json.load(open(l.opgg_path(conf)))["ladder"], esperado)
        finally:
            nucleo.CACHE, l._opgg_last_try = old_cache, old_try


class ReservaSoloSiEncaja(unittest.TestCase):
    def test_tendencias_de_otra_region_y_meta_de_otro_rango_no_sirven_de_reserva(self):
        import json, os, tempfile, time
        from unittest import mock
        import meta, trends
        d = tempfile.mkdtemp()
        json.dump({"v": trends.VERSION, "ts": time.time() - 99 * 3600, "patch": "16.20", "region": "euw", "lanes": {"top": {"1": {"g": 5}}}}, open(os.path.join(d, "trends.json"), "w"))
        with mock.patch.object(trends, "_fetch", return_value={}):
            with self.assertRaises(RuntimeError):
                trends.load(d, "16.21", region="na")                 # lo guardado es de euw: no se enseña como si fuera de na
            self.assertTrue(trends.load(d, "16.21", region="euw")["stale"])
        json.dump({"ts": time.time() - 99 * 3600, "patch": "16.20", "current": "16.20", "tier": "silver_plus", "avg": {"top": 50},
                   "lanes": {"top": {"10": {"wr": 51.0, "pr": 1, "br": 1, "games": 500, "d": 0}}}}, open(os.path.join(d, "meta.json"), "w"))
        with mock.patch("meta.urllib.request.urlopen", side_effect=OSError("sin red")):
            with self.assertRaises(RuntimeError):
                meta.load(d, "16.21.1", "gold_plus")                 # lo guardado es de Plata+: no sirve para Oro+

    def test_build_obsoleta_se_reintenta_pasado_un_rato(self):
        import time
        from unittest import mock
        import builds
        llamadas = []
        def load(*a, **k):
            llamadas.append(1)
            return {"stale": True} if len(llamadas) == 1 else {"ok": 1}
        champ = {"icon": "Zed", "name": "Zed"}
        with mock.patch.object(builds, "load", load):
            key = builds.request("x", champ, "mid")
            for _ in range(50):
                if builds.peek(key)[0] != "loading": break
                time.sleep(.02)
            self.assertTrue(builds.peek(key)[1]["stale"])
            builds.request("x", champ, "mid")                          # antes de 5 min: no se vuelve a pedir
            time.sleep(.1); self.assertEqual(len(llamadas), 1)
            builds._stale_at[key] = time.time() - builds.STALE_RETRY - 1
            builds.request("x", champ, "mid")                          # pasado el plazo: se reintenta y llega lo bueno
            for _ in range(50):
                if not builds.peek(key)[1].get("stale"): break
                time.sleep(.02)
            self.assertEqual(builds.peek(key)[1], {"ok": 1})

    def test_un_cero_real_cuenta_en_la_media_por_minuto(self):
        import analysis
        g = lambda i, v: {"id": str(i), "c": 1, "q": 420, "k": 1, "de": 1, "a": 1, "cs": 10, "d": 1800, "dm": 1000, "v": v, "w": True}
        r = analysis.vs_average(g(100, 30), [g(1, 0), g(2, 0), g(3, 30)])
        self.assertAlmostEqual(r["vpm"][1], 30 / 90)                  # (0+0+30) puntos en 90 minutos: los ceros cuentan


class PaginasDeRunas(unittest.TestCase):
    D = {"header": {"n": 1000}, "summary": {"runes": {
        "pick": {"wr": 52.5, "n": 600, "set": {"pri": [8010, 9111, 9105, 8299], "sec": [8451, 8444], "mod": [5008, 5008, 5001]}},
        "win": {"wr": 53.3, "n": 300, "set": {"pri": [8230, 8224, 8234, 8236], "sec": [8444, 8451], "mod": [5008, 5010, 5013]}}}}}

    def test_dos_paginas_con_su_porcentaje_y_uso(self):
        import builds
        r = builds.parse_rune_pages(self.D)
        self.assertEqual([p["label"] for p in r], ["Más usada", "Mayor % de victorias"])
        self.assertEqual((r[0]["wr"], r[0]["n"], r[0]["pr"]), (52.5, 600, 60.0))
        self.assertEqual(r[1]["runes"], {"keystone": 8230, "primary": [8224, 8234, 8236], "secondary": [8444, 8451], "shards": [5008, 5010, 5013]})

    def test_si_son_la_misma_pagina_queda_una_con_las_dos_etiquetas(self):
        import builds, copy
        d = copy.deepcopy(self.D)
        d["summary"]["runes"]["win"] = copy.deepcopy(d["summary"]["runes"]["pick"])
        r = builds.parse_rune_pages(d)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["label"], "Más usada y mayor % de victorias")

    def test_una_forma_distinta_no_pinta_datos_falsos(self):
        import builds, copy
        self.assertEqual(builds.parse_rune_pages({}), [])
        self.assertEqual(builds.parse_rune_pages({"summary": {"runes": {}}}), [])
        d = copy.deepcopy(self.D)
        d["summary"]["runes"]["pick"]["wr"] = 0.525                       # otra escala
        self.assertEqual([p["id"] for p in builds.parse_rune_pages(d)], ["win"])
        d["summary"]["runes"]["win"]["set"]["pri"] = [1, 2]               # y una página incompleta
        self.assertEqual(builds.parse_rune_pages(d), [])


class EnvioDeRunas(unittest.TestCase):
    RD = {"runes": {**{i: {"t": 8000} for i in (1, 2, 3, 4)}, 5: {"t": 8400}, 6: {"t": 8400}}}
    RN = {"keystone": 1, "primary": [2, 3, 4], "secondary": [5, 6], "shards": [5008, 5008, 5011]}

    class Cliente:
        """Cliente de mentira: guarda las páginas y apunta cada escritura."""
        def __init__(self, pages, libre=True):
            self.pages, self.libre, self.writes = {p["id"]: p for p in pages}, libre, []

        def get(self, path, *a, **k):
            if path.endswith("/inventory"):
                return {"canAddCustomPage": self.libre}
            if path.endswith("/pages"):
                return list(self.pages.values())
            return self.pages.get(int(path.rsplit("/", 1)[1]))

        def call(self, _lcu, method, path, body=None):
            self.writes.append((method, path))
            if method == "POST":
                self.pages[99] = {"id": 99, **body, "isEditable": True}
                return {"id": 99}
            if method == "PUT" and "currentpage" not in path:
                pid = int(path.rsplit("/", 1)[1])
                self.pages[pid] = {**self.pages[pid], **body}

    def pagina(self, i, name, **kw):
        return {"id": i, "name": name, "isEditable": True, "isTemporary": False, "selectedPerkIds": [], **kw}

    def enviar(self, cliente):
        import runesend
        with mock.patch("itemset._call", cliente.call):
            return runesend.apply(cliente, runesend.page_body("Urgot", self.RN, self.RD))

    def test_formato_y_datos_incompletos(self):
        import runesend
        b = runesend.page_body("Urgot", self.RN, self.RD)
        self.assertEqual((b["name"], b["primaryStyleId"], b["subStyleId"], b["selectedPerkIds"]),
                         ("LOL-E · Urgot", 8000, 8400, [1, 2, 3, 4, 5, 6, 5008, 5008, 5011]))
        self.assertIsNone(runesend.page_body("Urgot", {**self.RN, "shards": [5008]}, self.RD))
        self.assertIsNone(runesend.page_body("Urgot", self.RN, {"runes": {}}))
        self.assertIsNone(runesend.page_body("Urgot", {**self.RN, "secondary": [2, 3]}, self.RD))   # secundaria del mismo árbol

    def test_modifica_solo_la_suya_y_no_borra(self):
        c = self.Cliente([self.pagina(1, "Mi página"), self.pagina(2, "lol-e · Garen")], libre=False)
        self.assertTrue(self.enviar(c)[0])
        self.assertEqual(c.writes, [("PUT", "/lol-perks/v1/pages/2"), ("PUT", "/lol-perks/v1/currentpage")])
        self.assertEqual(c.pages[1]["selectedPerkIds"], [])

    def test_una_pagina_tuya_con_nombre_parecido_no_se_toca(self):
        import runesend
        for nombre in ("LOL-Evelynn", "LOL-ESPORTS", "Lol-Elo"):
            c = self.Cliente([self.pagina(1, nombre)], libre=False)
            ok, _msg = self.enviar(c)
            self.assertFalse(ok, nombre)                                                      # sin hueco y sin página propia: no toca nada
            self.assertEqual(c.writes, [], nombre)
        self.assertIsNotNone(runesend.own_page([self.pagina(1, "LOL-E")]))                      # la cedida con el nombre exacto sí
        self.assertIsNotNone(runesend.own_page([self.pagina(1, "lol-e mid")]))
        self.assertIsNotNone(runesend.own_page([self.pagina(1, "LOL-E · Urgot")]))

    def test_crea_si_hay_hueco(self):
        c = self.Cliente([self.pagina(1, "Mi página"), self.pagina(2, "LOL-E temporal", isTemporary=True)])
        self.assertTrue(self.enviar(c)[0])
        self.assertEqual([w[0] for w in c.writes], ["POST", "PUT"])

    def test_sin_hueco_no_toca_nada(self):
        c = self.Cliente([self.pagina(1, "Mi página")], libre=False)
        ok, msg = self.enviar(c)
        self.assertFalse(ok)
        self.assertIn("no borra", msg)
        self.assertEqual(c.writes, [])

    def test_la_demostracion_no_escribe(self):
        import runesend
        with mock.patch.object(runesend.core, "DEMO_MODE", True, create=True):
            self.assertFalse(runesend.send({}, "Urgot", self.RN, self.RD)[0])


class EnvioDeHechizos(unittest.TestCase):
    def test_destello_se_queda_en_su_tecla(self):
        from spellsend import arrange
        self.assertEqual(arrange([4, 12], [4, 14]), (4, 12))
        self.assertEqual(arrange([4, 12], [14, 4]), (12, 4))
        self.assertEqual(arrange([12, 4], [6, 7]), (12, 4))      # sin Destello ahora ni recordado: en la F
        self.assertEqual(arrange([12, 4], [6, 7], 0), (4, 12))   # recordado en la D
        self.assertEqual(arrange([6, 12], [12, 4]), (12, 6))     # sin Destello, lo que ya llevas no cambia de tecla
        self.assertIsNone(arrange([4], [4, 14]))
        self.assertIsNone(arrange([4, 4], [4, 14]))

    class Cliente:
        def __init__(self, spells, obedece=True):
            self.spells, self.obedece, self.writes = spells, obedece, []

        def get(self, path):
            if self.spells is None:
                return None
            return {"localPlayerCellId": 2, "myTeam": [{"cellId": 2, "spell1Id": self.spells[0], "spell2Id": self.spells[1]}]}

        def call(self, lcu, method, path, body=None):
            self.writes.append((method, path))
            if self.obedece:
                self.spells = [body["spell1Id"], body["spell2Id"]]

    def enviar(self, c, conf):
        import spellsend
        with mock.patch("itemset._call", c.call):
            return spellsend.apply(c, [4, 12], conf)

    def test_escribe_solo_tus_hechizos_y_lo_comprueba(self):
        c, conf = self.Cliente([4, 14]), {}
        self.assertTrue(self.enviar(c, conf)[0])
        self.assertEqual((c.spells, conf["flash_key"]), ([4, 12], 0))
        self.assertEqual(c.writes, [("PATCH", "/lol-champ-select/v1/session/my-selection")])
        self.assertFalse(self.enviar(self.Cliente([4, 14], obedece=False), {})[0])

    def test_fuera_de_la_seleccion_no_toca_nada(self):
        c = self.Cliente(None)
        self.assertFalse(self.enviar(c, {})[0])
        self.assertEqual(c.writes, [])

    def test_la_demostracion_no_escribe(self):
        import spellsend
        with mock.patch.object(spellsend.core, "DEMO_MODE", True, create=True):
            self.assertFalse(spellsend.send({}, [4, 12])[0])


class AvisoDeRunas(unittest.TestCase):
    def test_avisa_si_cambian_despues_de_enviar(self):
        from ui_build import rune_note
        a, b = [1, 2, 3], [1, 2, 4]
        self.assertEqual(rune_note(a, {}, None), ("", False))
        self.assertEqual(rune_note(a, {"state": "sending"}, b)[1], False)
        self.assertTrue(rune_note(b, {}, a)[1])                                                   # ves otras que las enviadas
        self.assertTrue(rune_note(a, {"state": "done", "ok": True, "msg": "ok"}, b)[1])           # el aviso viejo de «enviadas» ya no es verdad
        self.assertEqual(rune_note(a, {"state": "done", "ok": True, "msg": "ok"}, a), ("ok", False))
        self.assertTrue(rune_note(a, {"state": "done", "ok": False, "msg": "sin hueco"}, None)[1])
        self.assertEqual(rune_note(a, {}, [3, 2, 1])[0], "Estas son las que enviaste.")


class RunasPorSuNombre(unittest.TestCase):
    def test_grupos_completos(self):
        from ui_build import rune_names
        rd = {"runes": {1: {"n": "Triunfo"}, 2: {"n": "Valor"}, 3: {"n": "Revestimiento"}}}
        rn = {"primary": [1, 2], "secondary": [3, 99], "shards": []}
        self.assertEqual(rune_names(rn, rd), [("Principal", "Triunfo  ·  Valor")])   # con un nombre desconocido no se enseña el grupo a medias
        self.assertEqual(rune_names({}, {}), [])


class AvisoDeParcheConTusCampeones(unittest.TestCase):
    def test_solo_los_campeones_que_has_jugado(self):
        import ui_patch
        class V:
            played = lambda self: {1, 3}
            champ_id = lambda self, e: {"A": 1, "B": 2, "C": 3}.get(e["name"])
        notas = {"sections": [{"kind": "champions", "groups": [{"entries": [{"kind": "champion", "name": n} for n in ("A", "B", "C", "A")]}]},
                              {"kind": "classic", "groups": [{"entries": [{"kind": "champion", "name": "A"}]}]},
                              {"kind": "items", "groups": [{"entries": [{"kind": "item", "name": "C"}]}]}]}
        self.assertEqual(ui_patch.PatchView.touched_mine(V(), notas), ["A", "C"])          # sin repetir, sin Classic ni objetos, sin los que no juegas
        self.assertEqual(ui_patch.PatchView.touched_mine(V(), None), [])


class NotasDelParche(unittest.TestCase):
    HTML = (
        '<div id="patch-notes-container"><h2 id="patch-top">&nbsp;</h2><blockquote class="blockquote context"><p>Intro uno.<br><br>Intro dos. '
        '<a href="x">wiki de nuestra comunidad</a></p></blockquote>'
        '<h2 id="patch-champions">Campeones</h2>'
        '<div class="patch-change-block"><div><p><a class="reference-link" href="https://leagueoflegends.com/en-us/champions/corki/"><img src="c.png"></a></p>'
        '<h3 class="change-title" id="patch-corki"><a href="https://www.leagueoflegends.com/en-us/champions/corki/">Corki</a></h3>'
        '<blockquote class="blockquote context"><p>Nota de Corki.</p></blockquote><hr class="divider">'
        '<h4 class="change-detail-title ability-title"><img src="q.png">R - Andanada</h4>'
        '<ul><li><strong>Daño</strong>: 90/170/250 (+85&nbsp;% del DA) ⇒ <strong>100/190/280 (+90&nbsp;% del DA)</strong>.</li>'
        '<li><strong>Enfriamiento</strong>: 10/9/8 s</li><li style="list-style:none;">⇒ <strong>8/7/6 s</strong>.</li></ul>'
        '<p><strong>Coste de maná:</strong>: 60 ⇒ <strong>50</strong>.</p>'
        '<hr class="divider"><p><a class="reference-link" href="https://leagueoflegends.com/en-us/champions/yasuo/"><img src="y.png"></a></p>'
        '<h3 class="change-title" id="patch-yasuo"><a href="#">Yasuo</a></h3><ul><li>Daño: 105 ⇒ <strong>100</strong>.</li></ul></div></div>'
        '<h2 id="patch-aram:-mayhem">ARAM: Caos</h2><blockquote class="blockquote context"><p>Intro de Caos.</p></blockquote><hr class="divider">'
        '<h4 class="change-detail-title">Aumentos</h4><p>Impacto blindado</p><ul><li>Daño: 50 ⇒ 25.</li></ul>'
        '<p>¡ABEJAS!</p><ul><li>Tiempo: 0,75 s ⇒ 1,1 s.</li></ul>'
        '<hr class="divider"><h4 class="change-detail-title">Corrección de errores</h4><ul><li>Hemos corregido un error.</li></ul>'
        '<h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
        '<p><span><strong>&nbsp; NOVEDAD &nbsp;</strong></span>&nbsp;<strong>Fizz</strong></p><blockquote class="blockquote context"><p>Nota de Fizz.</p></blockquote>'
        '<p><br><strong>Q - Golpe de erizo</strong></p><ul><li>Se desliza.</li></ul>'
        '<h2 id="patch-bugfixes-and-qol-changes"><strong>Corrección de errores y mejoras de calidad</strong></h2><ul><li>Error uno.</li><li>Error dos.</li></ul>'
        '<h2 id="patch-tft-standalone-client">Cliente independiente de TFT</h2><blockquote class="blockquote context"><p>TFT.</p></blockquote></div>')

    def page(self):
        return {"url": "https://www.leagueoflegends.com/es-es/news/game-updates/league-of-legends-patch-26-22-notes", "title": "Notas de la versión 26.22 de League of Legends",
                "blades": [{"type": "articleMasthead", "title": "Notas de la versión 26.22 de League of Legends", "publishDate": "2026-11-03T19:00:00.000Z",
                            "description": {"body": "Resumen del <b>parche</b>."}, "banner": {"url": "b.jpg"}, "authors": [{"name": "Riot A"}]},
                           {"type": "patchNotesRichText", "fragmentId": "26.22", "richText": {"body": self.HTML}}]}

    def setUp(self):
        import parche
        self.p = parche
        self.d = parche.parse(self.page())

    def test_cabecera_y_versiones(self):
        d = self.d
        self.assertEqual((d["v"], d["date"][:10], d["summary"], d["authors"]), ("26.22", "2026-11-03", "Resumen del parche.", ["Riot A"]))
        self.assertEqual([s["kind"] for s in d["sections"]], ["champions", "aram", "classic", "bugs", "tft"])   # el h2 vacío no es una sección
        self.assertTrue(d["intro"][0].startswith("Intro uno"))
        self.assertFalse(any("wiki" in p for p in d["intro"]))                  # el enlace a la wiki no es contenido del parche
        self.assertEqual(self.p.list_versions('/league-of-legends-patch-26-9-notes /league-of-legends-patch-26-22-notes /league-of-legends-patch-26-10-notes'),
                         ["26.22", "26.10", "26.9"])

    def test_ficha_de_campeon(self):
        corki = self.d["sections"][0]["groups"][0]["entries"][0]
        self.assertEqual((corki["name"], corki["kind"], corki["verdict"]), ("Corki", "champion", "buff"))
        self.assertEqual(self.p.champion_slug(corki), "corki")
        self.assertEqual(corki["note"], ["Nota de Corki."])
        b = corki["blocks"][0]
        self.assertEqual(b["title"], "R - Andanada")
        lab = [(l["label"], l["trend"]) for l in b["lines"]]
        self.assertEqual(lab, [("Daño", 1), ("Enfriamiento", 1), ("Coste de maná", 1)])   # bajar enfriamiento y coste es mejorar; el «⇒» partido en dos <li> se une
        self.assertEqual(b["lines"][1]["before"], "10/9/8 s")
        self.assertEqual(b["lines"][1]["after"], "8/7/6 s")
        yasuo = self.d["sections"][0]["groups"][0]["entries"][1]
        self.assertEqual((yasuo["name"], yasuo["verdict"]), ("Yasuo", "nerf"))

    def test_aumentos_y_errores(self):
        aram = self.d["sections"][1]
        self.assertEqual(aram["intro"], ["Intro de Caos."])
        groups = {g["title"]: g for g in aram["groups"]}
        self.assertEqual([(e["name"], e["kind"]) for e in groups["Aumentos"]["entries"]], [("Impacto blindado", "augment"), ("¡ABEJAS!", "augment")])
        self.assertEqual(groups["Aumentos"]["entries"][0]["verdict"], "nerf")
        self.assertEqual([b["text"] for b in groups["Corrección de errores"]["bullets"]], ["Hemos corregido un error."])
        self.assertEqual(len(self.d["sections"][3]["groups"][0]["bullets"]), 2)

    def test_novedad_y_habilidades_en_parrafo(self):
        fizz = self.d["sections"][2]["groups"][0]["entries"][0]
        self.assertEqual((fizz["name"], fizz["tag"], fizz["verdict"]), ("Fizz", "NOVEDAD", "new"))
        self.assertEqual(fizz["blocks"][0]["title"], "Q - Golpe de erizo")          # no se parte en una ficha por habilidad

    def test_tendencia_de_un_cambio(self):
        t = self.p.trend
        self.assertEqual(t("Daño", "50/75/100", "50/80/110"), 1)
        self.assertEqual(t("Enfriamiento", "12/11/10", "10/9/8"), 1)
        self.assertEqual(t("Coste de maná", "50", "60"), -1)
        self.assertEqual(t("Daño", "640 + 99/nivel", "590 + 107/nivel"), 0)         # una cifra sube y otra baja: mixto
        self.assertEqual(t("Daño", "100 (+50 % del PH)", "100 (+60 % del PH)"), 1)  # misma serie principal: manda la relación
        self.assertEqual(t("Efecto", "visibles para todos", "visibles solo para quien lo tiene"), 0)   # sin números
        self.assertEqual(t("Daño", "(15+5 % de velocidad)", "17 % de vida que falte"), 0)              # otra fórmula: no se compara
        self.assertEqual(self.p.verdict([{"lines": [{"trend": 1}, {"trend": -1}]}])[0], "mixed")

    def test_casos_de_la_revision(self):
        t = self.p.trend
        self.assertEqual(t("Recuperación de enfriamiento", "70 %", "50 %"), -1)    # subir esa recuperación es bueno: bajarla es debilitar
        self.assertEqual(t("Reducción de enfriamiento de la E", "0,5", "0,75"), 1)
        self.assertEqual(t("Tiempo de acumulación", "10 s", "5 s"), 1)              # bajar el tiempo es mejorar
        self.assertEqual(t("Daño por segundo", "120/200/280 (+35 % del PH)", "(+40 % del PH)"), 1)   # solo cambia la relación
        self.assertEqual(t("Velocidad del proyectil", "3800", "3200 (tarda 0,047 s más en llegar)"), -1)   # la aclaración no cuenta como otra fórmula
        ln = self.p.make_line([["Oscuridad lacerante: Daño: 50 % del PH ⇒ 80 % del PH", False]])
        self.assertEqual((ln["label"], ln["before"], ln["after"], ln["trend"]), ("Oscuridad lacerante: Daño", "50 % del PH", "80 % del PH", 1))

    def test_nombre_de_campeon_como_h4_en_classic(self):
        html = ('<div id="patch-notes-container"><h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
                '<h4 class="change-detail-title">NOVEDAD - Akali</h4><blockquote class="blockquote context"><p>Nota de Akali.</p></blockquote>'
                '<h4 class="change-detail-title ability-title">Q - Marca</h4><ul><li>Daño: 10 ⇒ 20.</li></ul>'
                '<h4 class="change-detail-title">Kennen</h4><ul><li>Daño: 5 ⇒ 4.</li></ul></div>')
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": html}}]})
        es = d["sections"][0]["groups"][0]["entries"]
        self.assertEqual([(e["name"], e["tag"]) for e in es], [("Akali", "NOVEDAD"), ("Kennen", None)])
        self.assertEqual(es[0]["blocks"][0]["title"], "Q - Marca")
        self.assertEqual(es[1]["verdict"], "nerf")

    def test_habilidad_con_dos_formas_y_correccion_de_errores_en_classic(self):
        # parche 26.23 real: «Q - Bumerán» y en otro párrafo «/Peñascazo» (Gnar) no es otro campeón; «Corrección de errores» en negrita cierra Classic con viñetas
        html = ('<div id="patch-notes-container"><h2 id="patch-champions">Campeones</h2>'
                '<h3 class="change-title" id="patch-gnar"><a href="#">Gnar</a></h3><blockquote class="blockquote context"><p>Nota.</p></blockquote>'
                '<h4 class="change-detail-title ability-title">Q - Bumer\u00e1n</h4><p>/Pe\u00f1ascazo</p><ul><li>Da\u00f1o: 5 \u21d2 <strong>6</strong>.</li></ul>'
                '<h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
                '<h4 class="change-detail-title">NOVEDAD - Akali</h4><blockquote class="blockquote context"><p>Nota de Akali.</p></blockquote><ul><li>Hace cosas.</li></ul>'
                '<p><strong>Correcci\u00f3n de errores</strong></p><ul><li>Se arregl\u00f3 algo.</li></ul></div>')
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": html}}]})
        gnar = d["sections"][0]["groups"][0]["entries"]
        self.assertEqual([e["name"] for e in gnar], ["Gnar"])
        self.assertEqual(gnar[0]["blocks"][0]["title"], "Q - Bumer\u00e1n/Pe\u00f1ascazo")
        cl = d["sections"][1]["groups"]
        self.assertEqual([e["name"] for e in cl[0]["entries"]], ["Akali"])
        self.assertEqual(len(cl[1]["bullets"]), 1)

    def test_cambios_para_cruzar_con_estadisticas(self):
        ch = self.p.changes(self.d)
        self.assertEqual([(c["slug"], c["verdict"], c["section"]) for c in ch[:2]], [("corki", "buff", "champions"), ("yasuo", "nerf", "champions")])

    def test_aviso_de_campeon_tocado_sin_red(self):
        import tempfile, json as _j
        d = tempfile.mkdtemp()
        data = self.p.parse(self.page())
        data["fetched"] = 0
        os.makedirs(os.path.join(d, "parche"))
        _j.dump(data, open(os.path.join(d, "parche", "notas_26.22.json"), "w", encoding="utf-8"))
        _j.dump({"ts": 0, "schema": self.p.VERSION, "versions": ["26.22"]}, open(os.path.join(d, "parche", "lista.json"), "w", encoding="utf-8"))
        champs = {42: {"icon": "Corki", "name": "Corki"}, 157: {"icon": "Yasuo", "name": "Yasuo"}, 1: {"icon": "Annie", "name": "Annie"}}
        by = self.p.latest_effect(d, champs)
        self.assertEqual((by[42]["verdict"], by[157]["verdict"], by[42]["v"]), ("buff", "nerf", "26.22"))
        self.assertNotIn(1, by)
        self.assertIn("→", by[42]["text"])
        self.assertEqual(self.p.latest_effect(tempfile.mkdtemp(), champs), {})   # sin notas descargadas: nada, y sin errores

    def test_si_la_web_cambia_no_revienta(self):
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": "<div>nada reconocible</div>"}}]})
        self.assertEqual(d["sections"], [])
        d = self.p.parse({})
        self.assertEqual(d["sections"], [])
        with self.assertRaises(ValueError):
            self.p.next_data("<html>sin datos</html>")


class EstadisticasDelParche(unittest.TestCase):
    def snap(self, rows):
        lanes = {l: {} for l in ("top", "jungle", "middle", "bottom", "support")}
        for (lane, cid), (wr, pr, br, games, share) in rows.items():
            lanes[lane][cid] = {"wr": wr, "pr": pr, "br": br, "games": games, "share": share, "home": lane}
        return {"lanes": lanes}

    def setUp(self):
        import parche_stats
        self.s = parche_stats
        self.prev = self.snap({("top", 1): (50.0, 3.0, 5.0, 30000, 90), ("top", 2): (50.0, 3.0, 1.0, 30000, 80), ("middle", 2): (50.0, 1.0, 1.0, 10000, 20),
                               ("top", 3): (50.0, 0.1, 1.0, 400, 10)})
        self.cur = self.snap({("top", 1): (53.0, 5.0, 8.0, 30000, 90), ("top", 2): (49.0, 2.0, 1.0, 30000, 60), ("middle", 2): (50.0, 3.0, 1.0, 20000, 40),
                              ("top", 3): (58.0, 0.1, 1.0, 450, 10)})

    def test_versiones_y_numeracion(self):
        self.assertEqual((self.s.internal("26.22"), self.s.public("16.22"), self.s.prev_version("26.22"), self.s.prev_version("26.1")), ("16.22", "26.22", "26.21", None))

    def test_comparacion_y_listas(self):
        rows = self.s.compare(self.cur, self.prev)
        r1 = next(r for r in rows if r["cid"] == 1)
        self.assertEqual((r1["dwr"], r1["dpr"], r1["dbr"]), (3.0, 2.0, 3.0))
        rk = self.s.rankings(rows)
        self.assertEqual([r["cid"] for r in rk["wr_up"]], [1])                   # 3 es de poca muestra (450 partidas) y no pasa el margen de error
        self.assertEqual([r["cid"] for r in rk["wr_dn"]], [2])
        self.assertEqual({r["cid"] for r in rk["pr_up"]}, {1, 2})                 # el uso sube en los dos; primero el que más sube en proporción
        self.assertEqual([r["cid"] for r in rk["bans"]][:1], [1])
        self.assertEqual(len({r["cid"] for r in rk["bans"]}), len(rk["bans"]))   # el baneo es del campeón: una sola fila
        self.assertEqual([r["cid"] for r in self.s.rankings(rows, lane="middle")["pr_up"]], [2])
        self.assertEqual(self.s.rankings(rows, only={2})["wr_up"], [])

    def test_sin_parche_anterior_no_hay_cambios(self):
        rows = self.s.compare(self.cur, None)
        self.assertTrue(all(r["dwr"] is None for r in rows))
        self.assertEqual(self.s.rankings(rows)["wr_up"], [])

    def test_cambios_de_linea(self):
        rows = self.s.compare(self.cur, self.prev)
        sh = self.s.lane_shifts(rows)
        self.assertTrue(any(s["cid"] == 2 and s["lane"] == "middle" and s["dshare"] == 20 for s in sh))

    def test_efecto_de_las_notas(self):
        rows = self.s.compare(self.cur, self.prev)
        idx = self.s.champion_index({1: {"icon": "Corki", "name": "Corki"}, 2: {"icon": "Yasuo", "name": "Yasuo"}})
        ch = [{"slug": "corki", "name": "Corki", "verdict": "buff", "section": "champions"}, {"slug": "yasuo", "name": "Yasuo", "verdict": "buff", "section": "champions"},
              {"slug": "nadie", "name": "Nadie", "verdict": "nerf", "section": "champions"}]
        eff = {e["name"]: e for e in self.s.note_effects(ch, rows, idx)}
        self.assertTrue(eff["Corki"]["expected"])           # mejora y sube
        self.assertFalse(eff["Yasuo"]["expected"])          # mejora y baja: al revés
        self.assertNotIn("Nadie", eff)

    def test_evolucion_dentro_del_parche(self):
        d = {"2026-11-03": {"games": 1000, "rows": {"top:1": [50.0, 3.0, 3000], "top:2": [50.0, 3.0, 3000], "top:3": [50.0, 0.2, 300]}},
             "2026-11-10": {"games": 9000, "rows": {"top:1": [54.0, 3.0, 20000], "top:2": [50.4, 3.0, 20000], "top:3": [60.0, 0.2, 400]}}}
        mv, a, b = self.s.movers(d)
        self.assertEqual([(r["cid"], r["dwr"]) for r in mv], [(1, 4.0)])           # 2 es ruido y 3 tiene muy poca muestra
        self.assertEqual((a, b), ("2026-11-03", "2026-11-10"))
        self.assertEqual(self.s.movers({"2026-11-03": d["2026-11-03"]}), ([], None, None))   # con un solo día no hay con qué comparar

    def test_filtros_antes_de_recortar_y_baneos_por_linea(self):
        rows = self.s.compare(self.cur, self.prev)
        cur = self.snap({("top", 1): (50.0, 3.0, 8.0, 30000, 90), ("support", 1): (50.0, 0.1, 8.0, 500, 3)})   # el baneo es del campeón: con «Apoyo» elegido no entra si allí casi no se juega
        self.assertEqual(self.s.rankings(self.s.compare(cur, None), lane="support")["bans"], [])
        self.assertEqual([r["cid"] for r in self.s.rankings(self.s.compare(cur, None), lane="top")["bans"]], [1])
        d = {"2026-11-03": {"games": 1, "rows": {"top:1": [50.0, 3.0, 3000], "jungle:1": [50.0, 3.0, 3000]}},
             "2026-11-10": {"games": 1, "rows": {"top:1": [54.0, 3.0, 20000], "jungle:1": [45.0, 3.0, 20000]}}}
        self.assertEqual([r["lane"] for r in self.s.movers(d, lane="jungle")[0]], ["jungle"])
        self.assertEqual(len(self.s.movers(d, n=1)[0]), 1)
        self.assertEqual([s["cid"] for s in self.s.lane_shifts(self.s.compare(self.cur, self.prev), only={1})], [])

    def test_parche_provisional(self):
        cur = self.snap({("top", 1): (50, 3, 5, 3000, 90)})
        prev = self.snap({("top", 1): (50, 3, 5, 30000, 90)})
        r, warn = self.s.reliability(cur, prev)
        self.assertLess(r, 0.35)
        self.assertIn("provisionales", warn)
        self.assertEqual(self.s.reliability(prev, prev)[1], "")


class FotosDePLdeOpgg(unittest.TestCase):
    def test_se_leen_del_perfil_y_se_acumulan(self):
        import json, tempfile
        from unittest import mock
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        lista = [{"created_at": "2026-11-04T00:00:32+09:00", "tier_info": {"lp": 40, "tier": "GOLD", "label": "G 2"}, "elo_point": 1},
                 {"created_at": "2026-11-05T00:00:29+09:00", "tier_info": {"lp": 61, "tier": "GOLD", "label": "G 2"}, "elo_point": 2}]
        crudo = '<script>self.__next_f.push([1,"x:{@@lpHistories@@:' + json.dumps(lista).replace('"', '@@') + ',@@otra@@:1}"])</script>'
        html = crudo.replace("@@", chr(92) + chr(34))          # como viene en la página: el JSON escapado dentro de una cadena de JavaScript
        self.assertEqual(l.parse_lp_histories(html), lista)
        self.assertEqual(l.parse_lp_histories("<html>sin datos</html>"), [])
        self.assertEqual(l.parse_lp_histories('"lpHistories":"$62:props"'), [])        # la referencia (cadena) no es la lista
        old = nucleo.CACHE
        nucleo.CACHE = tempfile.mkdtemp()
        try:
            with mock.patch.object(l, "fetch_opgg", return_value=html):
                self.assertEqual(l.save_lp_snapshots({}), 2)
                self.assertEqual(l.save_lp_snapshots({}), 0)                              # la segunda vez no hay nada nuevo
        finally:
            nucleo.CACHE = old


class ParcheDeLaBuild(unittest.TestCase):
    def test_el_parche_se_lee_de_la_pagina(self):
        import builds
        self.assertEqual(builds.patch_of("<head>... Patch 16.22 are found on LoLalytics.</head>"), "26.22")
        self.assertEqual(builds.patch_of("<!-- Patch 15.1 -->sin parche visible"), "")        # un comentario no cuenta
        self.assertEqual(builds.patch_of("Patch 16.3 más texto"), "26.3")
        self.assertEqual(builds.patch_of("nada"), "")

    def test_nota_de_procedencia(self):
        import ui_build
        ahora = 1_800_000_000
        d = {"patch": "26.22", "read": ahora - 3 * 86400}
        self.assertEqual(ui_build.source_note(d, "26.22", ahora), "Fuente: Lolalytics (build más jugada, parche 26.22, leída hace 3 días).")
        self.assertIn("parche anterior al actual (26.23)", ui_build.source_note(d, "26.23", ahora))
        self.assertIn("leída hoy", ui_build.source_note({"patch": "26.22", "read": ahora - 600}, "26.22", ahora))
        self.assertIn("leída ayer", ui_build.source_note({"read": ahora - 90000}, "", ahora))
        # una build guardada por una versión anterior (sin parche ni fecha) sigue mostrando solo la fuente, sin inventar nada
        self.assertEqual(ui_build.source_note({}, "26.22", ahora), "Fuente: Lolalytics (build más jugada).")
        antes, nucleo.DD_VERSION = nucleo.DD_VERSION, "16.22.1"
        try:
            self.assertEqual(ui_build.current_patch(), "26.22")
            nucleo.DD_VERSION = ""
            self.assertEqual(ui_build.current_patch(), "")
        finally:
            nucleo.DD_VERSION = antes


class DuoAntesDeElegirYRunasSolas(unittest.TestCase):
    def test_detalle_del_duo(self):
        import duo, history
        tmp = tempfile.mkdtemp()
        old, history.ACCOUNT = history.ACCOUNT, ""
        try:
            def g(c, theirs, w, role="SUPPORT"):
                return {"c": c, "q": 420, "w": w, "r": role, "t": 1, "p": ["d", "x"], "a": [theirs, 99]}
            rows = [g(147, 119, True), g(147, 119, True), g(147, 119, False), g(89, 119, False), g(89, 22, True), g(89, 22, True),
                    g(86, 22, True, "TOP"), {"c": 147, "q": 420, "w": False, "r": "SUPPORT", "t": 1, "p": ["x"], "a": [1]}]
            with open(history.gpath(tmp), "w", encoding="utf-8") as f:
                json.dump({str(i): e for i, e in enumerate(rows)}, f)
            r = duo.detail(tmp, "d", "SUPPORT", 119)
            self.assertEqual(r["theirs"], [(119, 2, 4), (22, 3, 3)])
            self.assertEqual((r["mine"], r["mine_role"]), ([(147, 2, 3), (89, 2, 3)], True))    # solo tu línea
            self.assertEqual(r["pairs"], [(147, 119, 2, 3)])
            self.assertEqual((r["with_theirs"]["n"], r["with_theirs"]["wins"], r["with_theirs"]["mine"]), (4, 2, [(147, 2, 3), (89, 0, 1)]))
            self.assertFalse(duo.detail(tmp, "d", "MIDDLE")["mine_role"])                       # sin partidas en esa línea: todas
            self.assertIsNone(duo.detail(tmp, "nadie"))
        finally:
            history.ACCOUNT = old

    def test_el_envio_solo_no_depende_de_la_pantalla_y_solo_con_campeon_bloqueado(self):
        import builds, gui, ui_build
        sent, later = [], []
        old = builds.request, builds.peek, ui_build.auto_send
        builds.request = lambda *a, **k: ("k",)
        estado = [("loading",)]
        builds.peek = lambda key: estado[0]
        ui_build.auto_send = lambda ui, w, champs, cid, d, key: sent.append((cid, key))

        class Ventana:
            conf, advisor, champs = {"auto_runes": True}, "select", {86: {"name": "Garen"}}
            kit = type("K", (), {"runedata": {"runes": {1: {}}}})()
            root = type("R", (), {"after": staticmethod(lambda ms, f: later.append(f))})()
            watch_auto_runes = gui.GUI.watch_auto_runes
        r = {"mine": 86, "mine_locked": True, "role": "TOP", "lane_opp": 0, "mode": {"kind": "sr"}}
        try:
            v = Ventana()
            v.watch_auto_runes(r)
            self.assertEqual((sent, len(later)), ([], 1))              # la build aún no ha llegado: vuelve a mirar
            estado[0] = ("ok", {})
            later.pop()()
            self.assertEqual(sent, [(86, (86, "top", None))])
            v.watch_auto_runes({**r, "mine_locked": False})
            v.conf = {}
            v.watch_auto_runes(r)
            v.conf, v.advisor = {"auto_runes": True}, "idle"
            v.watch_auto_runes(r)
            self.assertEqual(len(sent), 1)                              # sin bloquear, apagado o fuera de la selección: nada
        finally:
            builds.request, builds.peek, ui_build.auto_send = old

    def test_los_objetos_solos_no_se_repiten_y_se_reintentan_si_fallan(self):
        import itemset, ui_build
        sent, later = [], []
        old = itemset.send_async

        def fake(conf, uid, title, cid, blocks, result, key=None):
            sent.append(title)
            result.update(state="done", ok=len(sent) > 1, msg="")
        itemset.send_async = fake
        ui_build._SENT.clear()
        ui = type("U", (), {"conf": {"auto_itemset": True}})()
        w = type("W", (), {"after": staticmethod(lambda ms, f: later.append(f))})()
        champs = {86: {"name": "Garen"}}
        try:
            for _ in range(3):
                ui_build.auto_items(ui, w, champs, {}, 86, None, "top", [("Inicio", [1055])])
                while later:
                    later.pop()()
            self.assertEqual(len(sent), 2)                      # el primero falló y se reintentó una vez; ya enviado, no se repite
            ui.conf = {}
            ui_build.auto_items(ui, w, champs, {}, 86, None, "jungle", [("Inicio", [1055])])
            self.assertEqual(len(sent), 2)
        finally:
            itemset.send_async = old
            ui_build._SENT.clear()

    def test_las_runas_solas_solo_con_el_interruptor_y_sin_repetir(self):
        import ui_build
        ui_build._RUNE_AUTO.clear()
        self.assertFalse(nucleo.DEFAULT_CONF["auto_runes"])
        self.assertFalse(ui_build.auto_due({}, 86, [1, 2]))
        self.assertTrue(ui_build.auto_due({"auto_runes": True}, 86, [1, 2]))
        ui_build._RUNE_AUTO["sent"] = (86, (1, 2))
        self.assertFalse(ui_build.auto_due({"auto_runes": True}, 86, [2, 1]))
        self.assertTrue(ui_build.auto_due({"auto_runes": True}, 86, [1, 3]))
        ui_build._RUNE_AUTO.clear()


class SubenEsteParcheOtrasLineas(unittest.TestCase):
    """La tarjeta «Suben este parche» deja mirar las demás líneas sin salir de Inicio."""

    def test_elegir_otra_linea_y_volver_a_la_tuya(self):
        import ui_sections as us
        card = us.PatchRisers.__new__(us.PatchRisers)
        card.sel, card.ctx = None, None
        orig = us.PatchRisers.usual
        us.PatchRisers.usual = staticmethod(lambda: "support")
        try:
            self.assertEqual(card.lane(), "support")
            card.choose("top")
            self.assertEqual((card.sel, card.lane()), ("top", "top"))
            card.choose("support")                 # volver a la tuya: sin elegir
            self.assertEqual((card.sel, card.lane()), (None, "support"))
        finally:
            us.PatchRisers.usual = orig

    def test_la_lista_de_lineas_cubre_las_cinco(self):
        import ui_sections as us, parche_stats
        self.assertEqual([k for k, _n in us.PatchRisers.LANES], list(parche_stats.LANE_ES))
        self.assertEqual([n for _k, n in us.PatchRisers.LANES], list(parche_stats.LANE_ES.values()))


class ConjuntoDeObjetosSolo(unittest.TestCase):
    """El envío automático de objetos: solo tu campeón y sin ir y venir entre «contra X» y el genérico."""

    def setUp(self):
        import ui_build
        self.b = ui_build
        self.b._SENT.clear()
        self.b._VS.clear()

    def test_no_repite_ni_pisa_el_contra_x(self):
        b = self.b
        self.assertTrue(b.toca_enviar("u", "LOL-E · A · Apoyo vs B", "v1", 12))
        self.assertFalse(b.toca_enviar("u", "LOL-E · A · Apoyo vs B", "v1", 12))   # lo mismo
        self.assertFalse(b.toca_enviar("u", "LOL-E · A · Apoyo", "g", None))       # rival en duda: no se pisa
        self.assertFalse(b.toca_enviar("u", "LOL-E · A · Apoyo", "g", 12))         # sin datos del mismo rival: no se pisa
        self.assertTrue(b.toca_enviar("u", "LOL-E · A · Apoyo", "g", 99))          # el rival es otro: el «contra B» ya no vale
        self.assertTrue(b.toca_enviar("u", "LOL-E · A · Apoyo vs C", "v2", 99))

    def test_solo_la_build_de_tu_campeon_se_envia_sola(self):
        """Mirar la build de otro campeón (Enfrentamiento, Campeones, recomendaciones) no manda nada al cliente."""
        import inspect
        self.assertIn("auto=False", str(inspect.signature(self.b.export_row)))
        fuente = inspect.getsource(self.b.export_row)
        self.assertIn('if auto and ui.conf.get("auto_itemset"):', fuente)
        self.assertIn("auto=auto)", inspect.getsource(self.b.build_panel))
        quien_pide = []
        for f in os.listdir(ROOT):
            if f.startswith("ui_") and f.endswith(".py"):
                with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                    if "auto_runes=bool" in fh.read():
                        quien_pide.append(f)
        self.assertEqual(quien_pide, ["ui_seleccion.py"])

class OpggSeRefresca(unittest.TestCase):
    def test_un_ok_antiguo_o_desfasado_se_vuelve_a_pedir(self):
        import opgg_builds as o, time
        from unittest import mock
        champ = {"icon": "Zed"}
        key = ("opgg", "zed", "middle")
        llamadas = []
        def falso(*a, **k):
            llamadas.append(1)
            return {"core": []}
        try:
            with mock.patch.object(o, "load", falso):
                o._state[key] = ("ok", {"core": []}); o._at[key] = time.time()
                o.request("x", champ, "middle")
                self.assertEqual(o.peek(key)[0], "ok")                                   # reciente: no se vuelve a pedir
                o._at[key] = time.time() - o.REFRESH - 5
                o.request("x", champ, "middle")                                           # de hace más de 6 h: sí
                o._state[key] = ("ok", {"stale": True}); o._at[key] = time.time() - o.RETRY_ERR - 5
                o.request("x", champ, "middle")                                           # copia desfasada: a los 5 min
                for _ in range(50):
                    if len(llamadas) >= 2:
                        break
                    time.sleep(0.05)
                self.assertEqual(len(llamadas), 2)
        finally:
            o._state.pop(key, None); o._at.pop(key, None)

