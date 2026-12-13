"""Ficha de campeón: líneas donde se juega y tipo de daño de la build (deducido de los objetos, sin adivinar)."""
import unittest
import ui_ficha

ITEMS = {1: {"t": ["SpellDamage"]}, 2: {"t": ["SpellDamage", "Health"]}, 3: {"t": ["Damage"]}, 4: {"t": ["CriticalStrike", "AttackSpeed"]},
         5: {"t": ["Health", "Armor"]}, 6: {"t": ["Boots", "SpellDamage"]}}


class Ficha(unittest.TestCase):
    def test_tipo_de_build(self):
        self.assertEqual(ui_ficha.clase_de_build([1, 2], ITEMS), "AP")
        self.assertEqual(ui_ficha.clase_de_build([3, 4], ITEMS), "AD")
        self.assertEqual(ui_ficha.clase_de_build([1, 3], ITEMS), "Mixto")
        self.assertEqual(ui_ficha.clase_de_build([5], ITEMS), "Tanque")
        self.assertEqual(ui_ficha.clase_de_build([6], ITEMS), "")        # las botas no cuentan
        self.assertEqual(ui_ficha.clase_de_build([99], ITEMS), "")       # objeto desconocido: no se adivina

    def test_lineas_de_mas_a_menos_usadas(self):
        filas = [{"cid": 85, "lane": "top", "share": 40.0}, {"cid": 85, "lane": "bottom", "share": 58.0},
                 {"cid": 85, "lane": "support", "share": 2.0}, {"cid": 1, "lane": "top", "share": 90.0}]
        self.assertEqual([r["lane"] for r in ui_ficha.lineas_del_campeon(filas, 85)], ["bottom", "top"])

    def test_el_buscador_ignora_apostrofos_y_tildes(self):
        champs = {145: {"name": "Kai'Sa"}, 85: {"name": "Kennen"}, 7: {"name": "LeBlanc"}, 9: {"name": "Akali"}}
        self.assertEqual(ui_ficha.buscar_campeones(champs, "kaisa"), [145])
        self.assertEqual(ui_ficha.buscar_campeones(champs, "k"), [145, 85, 9])   # primero los que empiezan así
        self.assertEqual(ui_ficha.buscar_campeones(champs, ""), [])


if __name__ == "__main__":
    unittest.main()
