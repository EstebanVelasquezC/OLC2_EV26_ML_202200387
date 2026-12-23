"""Verificacion de la persistencia de tablas Q y del protocolo de carga."""

import os
import shutil
import sys
import pathlib
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import persistence
from core.agents import QLearning, Sarsa
from core.persistence import ESQUEMA_ESTADO, cargar_agente, guardar_agente
from core.protocol import evaluar, promedios
from core.state import N_ACCIONES, N_ESTADOS
from experiments.train import LIMITE_SEMILLA_ENTRENAMIENTO, entrenar


class GuardarYCargar(unittest.TestCase):
    """Escribe en un directorio temporal: data/ es carpeta de entregables."""

    @classmethod
    def setUpClass(cls):
        cls._dir_real = persistence.DIR_DATOS
        cls._temporal = tempfile.mkdtemp()
        persistence.DIR_DATOS = pathlib.Path(cls._temporal)

    @classmethod
    def tearDownClass(cls):
        persistence.DIR_DATOS = cls._dir_real
        shutil.rmtree(cls._temporal, ignore_errors=True)

    def _entrenar(self, clase, episodios=200):
        a = clase(semilla=0)
        entrenar(a, episodios, etiqueta="prueba")
        return a

    def test_la_tabla_sobrevive_el_viaje(self):
        for clase in (QLearning, Sarsa):
            a = self._entrenar(clase)
            guardar_agente(a, f"_prueba_{clase.clave}", extra={"episodios": 200})
            b, cfg = cargar_agente(f"_prueba_{clase.clave}")
            self.assertTrue((a.Q == b.Q).all())
            self.assertEqual(cfg["clave"], clase.clave)
            self.assertEqual(cfg["episodios"], 200)

    def test_el_agente_cargado_reproduce_la_evaluacion(self):
        a = self._entrenar(QLearning)
        guardar_agente(a, "_prueba_eval", extra={"episodios": 200})
        semillas = list(range(200000, 200030))
        a.evaluar_modo(True)
        esperado = promedios(evaluar(a, semillas))
        b, _ = cargar_agente("_prueba_eval")
        self.assertEqual(promedios(evaluar(b, semillas)), esperado)

    def test_el_agente_cargado_llega_listo_para_evaluar(self):
        a = self._entrenar(QLearning)
        guardar_agente(a, "_prueba_modo", extra={"episodios": 200})
        b, _ = cargar_agente("_prueba_modo")
        self.assertTrue(b.modo_evaluacion)

    def test_esquema_de_estados_completo(self):
        self.assertEqual(ESQUEMA_ESTADO["n_estados"], N_ESTADOS)
        self.assertEqual(ESQUEMA_ESTADO["n_acciones"], N_ACCIONES)
        for campo, cantidad in [("fase", 3), ("h_nivel", 5), ("clima", 4), ("s_nivel", 4)]:
            self.assertEqual(len(ESQUEMA_ESTADO[campo]), cantidad, campo)


class LimiteDeSemillas(unittest.TestCase):

    def test_rechaza_episodios_que_chocan_con_validacion(self):
        with self.assertRaises(ValueError):
            entrenar(QLearning(), LIMITE_SEMILLA_ENTRENAMIENTO + 1)

    def test_la_semilla_es_el_indice_del_episodio(self):
        filas = entrenar(QLearning(semilla=0), 25)
        self.assertEqual([f["semilla"] for f in filas], list(range(25)))

    def test_el_csv_registra_el_epsilon_usado_en_cada_episodio(self):
        a = QLearning(epsilon=1.0, decaimiento=0.995, epsilon_min=0.0)
        filas = entrenar(a, 10)
        self.assertEqual(filas[0]["epsilon"], 1.0)
        self.assertAlmostEqual(filas[-1]["epsilon"], round(0.995 ** 9, 5))
        self.assertAlmostEqual(a.epsilon, 0.995 ** 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
