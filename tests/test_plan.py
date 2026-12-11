"""Las reglas del plan de partida (`plan_partida`): cuándo se crea, se afina, se guarda y se olvida."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402

import plan_partida as pp  # noqa: E402

CHAMPS = {86: GAREN, 157: {"name": "Yasuo"}, 23: {"name": "Tryndamere"}, 64: {"name": "Lee Sin"}}


def lectura(**cambios):
    r = {"mine": 86, "role": "TOP", "lane_opp": 157, "lane_opp_auto": 157, "lane_opp_guess": True, "enemies": [157, 23], "allies": [64],
         "mine_locked": False, "mode": {"kind": "sr", "group": "Clasificatoria", "id": 420}}
    r.update(cambios)
    return r


def jugador(cid, team, role="", me=False):
    return {"cid": cid, "team": team, "role": role, "me": me}


def guardado():
    return nucleo.read_json(nucleo.ruta(pp.ARCHIVO), None)


class PlanDesdeLaSeleccion(unittest.TestCase):
    def setUp(self):
        pp.borrar()

    def test_con_campeon_se_crea_y_se_guarda(self):
        plan = pp.al_leer_seleccion(None, lectura(), CHAMPS)
        self.assertEqual((plan["cid"], plan["opp"], plan["state"], plan["opp_guess"]), (86, 157, "select", True))
        self.assertEqual(guardado(), plan)

    def test_fuera_de_la_grieta_solo_el_campeon(self):
        plan = pp.al_leer_seleccion(None, lectura(mode={"kind": "aram", "id": 450}), CHAMPS)
        self.assertEqual((plan["role"], plan["opp"], plan["enemies"], plan["allies"]), ("", 0, [], []))

    def test_si_nada_cambia_es_el_mismo_objeto(self):
        plan = pp.al_leer_seleccion(None, lectura(), CHAMPS)
        self.assertIs(pp.al_leer_seleccion(plan, lectura(), CHAMPS), plan)

    def test_sin_campeon_se_olvida_la_partida_anterior(self):
        viejo = {"cid": 86, "state": "done"}
        pp.guardar(viejo)
        self.assertIsNone(pp.al_leer_seleccion(viejo, lectura(mine=0), CHAMPS))
        self.assertIsNone(guardado())

    def test_sin_campeon_en_la_misma_seleccion_se_conserva(self):
        plan = pp.al_leer_seleccion(None, lectura(), CHAMPS)
        self.assertIs(pp.al_leer_seleccion(plan, lectura(mine=0), CHAMPS), plan)

    def test_al_abrir_la_app_vuelve_como_terminado(self):
        pp.guardar({"cid": 86, "state": "game", "locked": False})
        self.assertEqual(pp.cargar(CHAMPS), {"cid": 86, "state": "done", "locked": True})
        pp.guardar({"cid": 999, "state": "game"})
        self.assertIsNone(pp.cargar(CHAMPS))


class PlanConLosDiez(unittest.TestCase):
    def ros(self):
        return [jugador(86, "ally", "TOP", me=True), jugador(64, "ally", "JUNGLE"), jugador(157, "enemy", "MIDDLE"), jugador(23, "enemy", "TOP")]

    def test_el_rival_de_tu_linea_deja_de_adivinarse(self):
        plan = pp.desde_seleccion(lectura())
        self.assertEqual(pp.con_jugadores(plan, self.ros(), 0), 0)
        self.assertEqual((plan["opp"], plan["opp_auto"], plan["opp_guess"], plan["allies"]), (23, 23, False, [64]))

    def test_el_rival_elegido_a_mano_manda_mientras_juegue(self):
        plan = pp.desde_seleccion(lectura())
        self.assertEqual(pp.con_jugadores(plan, self.ros(), 157), 157)
        self.assertEqual(plan["opp"], 157)
        self.assertEqual(pp.con_jugadores(plan, self.ros(), 999), 0)
        self.assertEqual(plan["opp"], 23)

    def test_plan_hecho_en_la_pantalla_de_carga(self):
        plan = pp.desde_jugadores(self.ros()[0], {})
        self.assertEqual((plan["cid"], plan["role"], plan["kind"], plan["state"]), (86, "TOP", "sr", "game"))
        self.assertFalse(pp.es_grieta(pp.desde_jugadores(self.ros()[0], {"kind": "arena"})))

    def test_partida_ya_empezada_usa_el_modo_del_marcador_en_vivo(self):
        yo = self.ros()[0]
        for gm, kind, mayhem in (("CLASSIC", "sr", False), ("ARAM", "aram", False), ("KIWI", "aram", True), ("CHERRY", "other", False)):
            plan = pp.desde_jugadores(yo, {}, gm)
            self.assertEqual((plan["kind"], plan["mayhem"]), (kind, mayhem), gm)
        self.assertEqual(pp.desde_jugadores(yo, {"kind": "aram", "id": 450}, "CLASSIC")["kind"], "aram")     # si se vio la selección, manda ella
        self.assertEqual(pp.desde_jugadores(yo, {})["kind"], "sr")                                           # sin ningún dato, como siempre

    def test_rival_real_de_la_partida(self):
        plan = pp.desde_seleccion(lectura())
        self.assertTrue(pp.admite_rival_real(plan))
        self.assertEqual(pp.con_rival_real(plan, 64), 157)
        self.assertEqual((plan["opp"], plan["enemies"]), (64, [157, 23, 64]))
        plan["state"] = "done"
        self.assertFalse(pp.admite_rival_real(plan))

    def test_soltar_el_rival_elegido_vuelve_al_deducido(self):
        plan = pp.desde_seleccion(lectura())
        pp.con_rival_elegido(plan, 23)
        self.assertEqual(plan["opp"], 23)
        pp.con_rival_elegido(plan, 0)
        self.assertEqual(plan["opp"], 157)


class FasesDelPlan(unittest.TestCase):
    def test_de_la_seleccion_a_terminada(self):
        plan = {"state": "select"}
        self.assertEqual(pp.avanzar(plan, "GameStart"), "empieza")
        self.assertIsNone(pp.avanzar(plan, "InProgress"))
        self.assertTrue(pp.en_marcha(plan))
        self.assertEqual(pp.avanzar(plan, "EndOfGame"), "termina")
        self.assertIsNone(pp.avanzar(plan, "Lobby"))
        self.assertFalse(pp.en_marcha(plan))

    def test_esquivar_no_es_una_partida(self):
        self.assertTrue(pp.seleccion_abandonada({"state": "select"}, "Lobby"))
        self.assertFalse(pp.seleccion_abandonada({"state": "select"}, "GameStart"))
        self.assertFalse(pp.seleccion_abandonada({"state": "game"}, "Lobby"))
        self.assertFalse(pp.seleccion_abandonada(None, "Lobby"))

    def test_otra_cola_da_por_terminada_la_anterior(self):
        plan = {"state": "game"}
        pp.cerrar_si_hay_otra_cola(plan, "InProgress")
        self.assertEqual(plan["state"], "game")
        pp.cerrar_si_hay_otra_cola(plan, "Matchmaking")
        self.assertEqual(plan["state"], "done")

    def test_cliente_cerrado_en_la_seleccion(self):
        plan = {"state": "select"}
        pp.cerrar_seleccion(plan)
        self.assertEqual(plan["state"], "done")
        pp.cerrar_seleccion(None)


if __name__ == "__main__":
    unittest.main()
