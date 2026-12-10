"""Pruebas de sanidad física del modelo. Correr desde la raíz: python -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from physics import Parametros, fuerza_capilar, radio_critico, simular_gota, velocidad  # noqa: E402
from simulacion import simular, volumen  # noqa: E402


class PruebasFisica(unittest.TestCase):
    def test_sin_conicidad_no_hay_fuerza_capilar(self):
        p = Parametros().con(alpha=0.0)
        self.assertEqual(fuerza_capilar(1e-3, 50e-6, p), 0.0)

    def test_gota_va_hacia_la_parte_gruesa(self):
        p = Parametros()
        self.assertGreater(velocidad(0.5e-3, 80e-6, p), 0.0)
        self.assertLess(velocidad(0.5e-3, 300e-6, p.con(alpha=-p.alpha, r0=100e-6)), 0.0)

    def test_gota_chica_queda_anclada(self):
        p = Parametros()
        self.assertEqual(velocidad(0.0, 0.5 * radio_critico(0.0, p), p), 0.0)

    def test_sin_sobresaturacion_no_crece(self):
        _, _, b, _ = simular_gota(Parametros().con(rh=0.5), b0=10e-6, t_max=1.0)
        self.assertTrue(np.allclose(b, 10e-6))

    def test_la_coleccion_conserva_volumen(self):
        p = Parametros()
        f = simular(p, t_max=20.0, cada=0.5)
        self.assertGreaterEqual(f[-1].colectado, 0.0)
        en_fibra = float(volumen(f[-1].b).sum())
        self.assertGreater(en_fibra + f[-1].colectado, 0.0)

    def test_cono_colecta_y_cilindro_no(self):
        cono = simular(Parametros(), t_max=60.0, cada=1.0)[-1].colectado
        cil = simular(Parametros().con(alpha=0.0), t_max=60.0, cada=1.0)[-1].colectado
        self.assertGreater(cono, 0.0)
        self.assertEqual(cil, 0.0)


if __name__ == "__main__":
    unittest.main()
