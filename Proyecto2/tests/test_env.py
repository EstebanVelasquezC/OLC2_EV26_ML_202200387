"""Verificacion del entorno contra los ejemplos y tablas del enunciado."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.env import (
    Entorno, banda_humedad, clip, delta_crecimiento, fase, generar_climas, riego_mm,
)
from core.state import (
    N_ESTADOS, desde_indice, discretizar, indice, nivel_humedad, nivel_salud,
)


def entorno_fijo(climas, **estado):
    """Entorno con climas prescritos, para comprobar ecuaciones sin azar."""
    climas = list(climas)
    climas += [climas[-1]] * (90 - len(climas))
    e = Entorno(0)
    e.climas = climas
    for k, v in estado.items():
        setattr(e, k, v)
    return e


class TablasDelEnunciado(unittest.TestCase):

    def test_riego_por_accion(self):
        self.assertEqual([riego_mm(a) for a in range(4)], [0, 5, 10, 15])

    def test_fase_por_dia(self):
        for dia, esperado in [(1, 0), (15, 0), (30, 0), (31, 1), (45, 1),
                              (60, 1), (61, 2), (75, 2), (90, 2)]:
            self.assertEqual(fase(dia), esperado, f"dia {dia}")

    def test_fronteras_banda_humedad(self):
        casos = [(0, 3), (19, 3), (20, 2), (29, 2), (30, 1), (44, 1), (45, 0),
                 (75, 0), (76, 1), (85, 1), (86, 2), (95, 2), (96, 3), (100, 3)]
        for h, banda in casos:
            self.assertEqual(banda_humedad(h), banda, f"H={h}")

    def test_fronteras_nivel_humedad(self):
        casos = [(0, 0), (29, 0), (30, 1), (44, 1), (45, 2), (75, 2),
                 (76, 3), (85, 3), (86, 4), (100, 4)]
        for h, nivel in casos:
            self.assertEqual(nivel_humedad(h), nivel, f"H={h}")

    def test_fronteras_nivel_salud(self):
        casos = [(1, 0), (24, 0), (25, 1), (49, 1), (50, 2), (69, 2), (70, 3), (100, 3)]
        for s, nivel in casos:
            self.assertEqual(nivel_salud(s), nivel, f"S={s}")

    def test_prioridades_crecimiento(self):
        self.assertEqual(delta_crecimiento(62, 0), 0.0)    # muerta
        self.assertEqual(delta_crecimiento(62, 83), 2.0)   # optima
        self.assertEqual(delta_crecimiento(40, 50), 1.0)   # aceptable
        self.assertEqual(delta_crecimiento(15, 25), 0.2)   # viva pero fuera de rango

    def test_clip(self):
        self.assertEqual(clip(108), 100)
        self.assertEqual(clip(-4), 0)
        self.assertEqual(clip(62), 62)


class EjemploTresDias(unittest.TestCase):
    """Seccion D: soleado/a=0, nublado/a=2, lluvia ligera/a=0 desde H=50, S=80."""

    def setUp(self):
        self.e = entorno_fijo([0, 1, 2])

    def test_tabla_de_calculos(self):
        esperado = [
            # (H, S, G, W, R_acum)
            (42, 81, 1.0, 0, 4.0),
            (47, 84, 3.0, 10, 9.0),
            (49, 87, 5.0, 10, 16.0),
        ]
        for accion, (h, s, g, w, acum) in zip([0, 2, 0], esperado):
            self.e.paso(accion)
            self.assertEqual(self.e.humedad, h)
            self.assertEqual(self.e.salud, s)
            self.assertAlmostEqual(self.e.crecimiento, g)
            self.assertEqual(self.e.agua, w)
            self.assertAlmostEqual(self.e.recompensa_acumulada, acum)

    def test_recompensas_diarias(self):
        for accion, r in zip([0, 2, 0], [4.0, 5.0, 7.0]):
            _, recompensa, _ = self.e.paso(accion)
            self.assertAlmostEqual(recompensa, r)

    def test_episodio_continua(self):
        for accion in [0, 2, 0]:
            self.e.paso(accion)
        self.assertFalse(self.e.terminado)
        self.assertEqual(self.e.dia, 4)


class EjemploInterfaz(unittest.TestCase):
    """Seccion H.1: H=54, S=86, G=4, W=20, acum=10; nublado, accion 2."""

    def test_un_paso(self):
        e = entorno_fijo([1], dia=3, humedad=54, salud=86, crecimiento=4.0,
                         agua=20, recompensa_acumulada=10.0)
        _, recompensa, terminado = e.paso(2)
        self.assertEqual(e.humedad, 59)
        self.assertEqual(e.salud, 89)
        self.assertAlmostEqual(e.crecimiento, 6.0)
        self.assertEqual(e.agua, 30)
        self.assertAlmostEqual(recompensa, 5.0)
        self.assertAlmostEqual(e.recompensa_acumulada, 15.0)
        self.assertFalse(terminado)
        self.assertEqual(e.dia, 4)


class ReglasDeBorde(unittest.TestCase):

    def test_humedad_no_pasa_de_100(self):
        e = entorno_fijo([3], humedad=100)  # lluvia fuerte +10, accion 3 +15, -2
        e.paso(3)
        self.assertEqual(e.humedad, 100)

    def test_humedad_no_baja_de_0(self):
        e = entorno_fijo([0], humedad=5)  # soleado -8
        e.paso(0)
        self.assertEqual(e.humedad, 0)

    def test_salud_no_pasa_de_100(self):
        e = entorno_fijo([1], humedad=50, salud=99)  # H queda en 50 -> +3
        e.paso(1)
        self.assertEqual(e.salud, 100)

    def test_salud_tope_no_da_recompensa(self):
        """Si S ya era 100 y sigue en 100, R_S = 0 aunque la regla indique +3."""
        e = entorno_fijo([1], humedad=50, salud=100)
        _, recompensa, _ = e.paso(1)
        self.assertEqual(e.salud, 100)
        self.assertAlmostEqual(recompensa, 4.0)  # 5 + 0 - 1


class CondicionesTerminales(unittest.TestCase):

    def test_muerte_aplica_bono_negativo(self):
        """Seccion C.1: R diaria = -10, B = -30, R del paso = -40."""
        e = entorno_fijo([0], humedad=10, salud=6)
        _, recompensa, terminado = e.paso(0)
        self.assertEqual(e.salud, 0)
        self.assertAlmostEqual(recompensa, -40.0)
        self.assertTrue(terminado)
        self.assertFalse(e.sobrevivio)

    def test_supervivencia_dia_90(self):
        """Seccion C.1: G final = 150 -> B = 95, R del paso = 100."""
        e = entorno_fijo([1] * 90, dia=90, humedad=50, salud=80, crecimiento=148.0)
        _, recompensa, terminado = e.paso(2)
        self.assertAlmostEqual(e.crecimiento, 150.0)
        self.assertAlmostEqual(recompensa, 100.0)
        self.assertTrue(terminado)
        self.assertTrue(e.sobrevivio)

    def test_muerte_en_dia_90_no_da_bono(self):
        e = entorno_fijo([0] * 90, dia=90, humedad=10, salud=6, crecimiento=100.0)
        _, recompensa, _ = e.paso(0)
        self.assertEqual(e.salud, 0)
        self.assertAlmostEqual(recompensa, -40.0)
        self.assertFalse(e.sobrevivio)

    def test_no_existe_dia_91(self):
        e = entorno_fijo([1] * 90, dia=90, humedad=50, salud=80)
        e.paso(2)
        self.assertEqual(e.dia, 90)
        with self.assertRaises(RuntimeError):
            e.paso(0)

    def test_temporada_completa_tiene_90_pasos(self):
        e = Entorno(100000)
        pasos = 0
        while not e.terminado:
            e.paso(2)
            pasos += 1
        self.assertLessEqual(pasos, 90)
        if e.sobrevivio:
            self.assertEqual(pasos, 90)


class Reproducibilidad(unittest.TestCase):

    def test_misma_semilla_misma_secuencia(self):
        self.assertEqual(generar_climas(100000), generar_climas(100000))

    def test_semillas_distintas_difieren(self):
        self.assertNotEqual(generar_climas(0), generar_climas(1))

    def test_longitud_y_codigos(self):
        climas = generar_climas(42)
        self.assertEqual(len(climas), 90)
        self.assertTrue(set(climas) <= {0, 1, 2, 3})

    def test_distribucion_aproximada(self):
        conteo = [0, 0, 0, 0]
        for semilla in range(2000):
            for c in generar_climas(semilla):
                conteo[c] += 1
        total = sum(conteo)
        for c, esperado in zip(range(4), [0.45, 0.30, 0.15, 0.10]):
            self.assertAlmostEqual(conteo[c] / total, esperado, delta=0.01)

    def test_reinicio_restaura_estado_inicial(self):
        e = Entorno(7)
        for _ in range(5):
            e.paso(3)
        e.reiniciar()
        self.assertEqual((e.dia, e.humedad, e.salud, e.crecimiento, e.agua),
                         (1, 50, 80, 0.0, 0))


class Discretizacion(unittest.TestCase):
    """Seccion E: ejemplos de codificacion del estado."""

    def test_estado_dia_1(self):
        self.assertEqual(discretizar((0, 50, 0, 80)), (0, 2, 0, 3))

    def test_estado_siguiente(self):
        self.assertEqual(discretizar((0, 42, 1, 81)), (0, 1, 1, 3))

    def test_valores_internos_distintos_mismo_nivel(self):
        self.assertEqual(nivel_humedad(42), nivel_humedad(40))

    def test_indice_del_primer_estado(self):
        self.assertEqual(indice((0, 2, 0, 3)), 35)

    def test_el_indice_es_reversible(self):
        for i in range(N_ESTADOS):
            self.assertEqual(indice(desde_indice(i)), i)
        self.assertEqual(desde_indice(35), (0, 2, 0, 3))


if __name__ == "__main__":
    unittest.main(verbosity=2)
