"""La lista de recomendados no baila entre lecturas cuando la diferencia es mínima."""
import unittest
import estabilidad


def r_con(*pares, escala=10.0):
    cands = [{"cid": c, "score": s, "why": [], "off_role": False} for c, s in pares]
    return {"cands": cands, "top": [(c["score"], c["cid"], c["why"]) for c in cands][:3], "pct_scale": escala}


class Estabilizar(unittest.TestCase):
    def test_casi_empatados_mantienen_el_orden_anterior(self):
        r = r_con((2, 5.00), (1, 5.05), (3, 4.0))          # 0,05 de diferencia < 2 % de 10
        ids = estabilidad.estabilizar(r, [1, 2, 3])
        self.assertEqual(ids, [1, 2, 3])
        self.assertEqual([c["cid"] for c in r["cands"]], [2, 1, 3])   # lo exacto no se toca (la calibración lo lee)

    def test_una_diferencia_real_si_reordena(self):
        r = r_con((2, 6.0), (1, 5.0), (3, 4.0))
        self.assertEqual(estabilidad.estabilizar(r, [1, 2, 3]), [2, 1, 3])

    def test_sin_lectura_previa_no_toca_nada(self):
        r = r_con((2, 5.0), (1, 5.01))
        self.assertEqual(estabilidad.estabilizar(r, []), [2, 1])

    def test_un_campeon_nuevo_no_se_mueve(self):
        r = r_con((9, 5.0), (1, 5.01))                     # el 9 no estaba antes
        self.assertEqual(estabilidad.estabilizar(r, [1, 2]), [9, 1])


if __name__ == "__main__":
    unittest.main()
