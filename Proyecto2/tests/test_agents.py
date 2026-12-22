"""Verificacion de los agentes contra los ejemplos numericos del enunciado."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.agents import Aleatorio, QLearning, RiegoFijo, RiegoUmbral, Sarsa
from core.env import Entorno, generar_climas
from core.protocol import correr_temporada
from core.state import N_ACCIONES, N_ESTADOS, indice


class Baselines(unittest.TestCase):

    def test_riego_fijo_siempre_5mm(self):
        a = RiegoFijo()
        self.assertTrue(all(a.elegir((f, h, c, 80)) == 1
                            for f in range(3) for h in (0, 50, 100) for c in range(4)))

    def test_umbral_usa_humedad_exacta(self):
        a = RiegoUmbral()
        self.assertEqual(a.elegir((0, 44, 0, 80)), 2)
        self.assertEqual(a.elegir((0, 45, 0, 80)), 0)
        self.assertEqual(a.elegir((0, 0, 0, 80)), 2)
        self.assertEqual(a.elegir((0, 100, 0, 80)), 0)

    def test_aleatorio_usa_semilla_desplazada(self):
        a, b = Aleatorio(), Aleatorio()
        a.reiniciar_episodio(200000)
        b.reiniciar_episodio(200000)
        obs = (0, 50, 0, 80)
        self.assertEqual([a.elegir(obs) for _ in range(20)],
                         [b.elegir(obs) for _ in range(20)])

    def test_aleatorio_cubre_las_cuatro_acciones(self):
        a = Aleatorio()
        a.reiniciar_episodio(0)
        vistas = {a.elegir((0, 50, 0, 80)) for _ in range(500)}
        self.assertEqual(vistas, set(range(N_ACCIONES)))


class ActualizacionQLearning(unittest.TestCase):
    """Seccion F.1: alfa=0.1, gamma=0.95, r=5, Q(s,a)=2, Q(s')=[2,6,4,1] -> 2.87"""

    def test_usa_el_maximo_siguiente(self):
        a = QLearning(alfa=0.1, gamma=0.95)
        s, sp = (0, 2, 0, 3), (0, 1, 1, 3)
        a.Q[indice(s), 0] = 2.0
        a.Q[indice(sp)] = [2, 6, 4, 1]
        a.observar(s, 0, 5.0, sp, False)
        self.assertAlmostEqual(a.Q[indice(s), 0], 2.87)

    def test_paso_terminal_sin_valor_futuro(self):
        """r = -40 (R diaria -10 + B -30), Q = 2 -> -2.2"""
        a = QLearning(alfa=0.1, gamma=0.95)
        s = (0, 2, 0, 3)
        a.Q[indice(s), 0] = 2.0
        a.observar(s, 0, -40.0, None, True)
        self.assertAlmostEqual(a.Q[indice(s), 0], -2.2)


class ActualizacionSarsa(unittest.TestCase):
    """Seccion F.1: con a' = accion 2 (Q = 4) -> 2.68"""

    def test_usa_la_accion_seleccionada(self):
        a = Sarsa(alfa=0.1, gamma=0.95)
        s, sp = (0, 2, 0, 3), (0, 1, 1, 3)
        a.Q[indice(s), 0] = 2.0
        a.Q[indice(sp)] = [2, 6, 4, 1]
        a.politica = lambda idx: 2
        a.observar(s, 0, 5.0, sp, False)
        self.assertAlmostEqual(a.Q[indice(s), 0], 2.68)

    def test_paso_terminal_sin_valor_futuro(self):
        a = Sarsa(alfa=0.1, gamma=0.95)
        s = (0, 2, 0, 3)
        a.Q[indice(s), 0] = 2.0
        a.observar(s, 0, -40.0, None, True)
        self.assertAlmostEqual(a.Q[indice(s), 0], -2.2)

    def test_arrastra_la_accion_al_siguiente_paso(self):
        a = Sarsa(alfa=0.1, gamma=0.95)
        s, sp = (0, 2, 0, 3), (0, 1, 1, 3)
        a.politica = lambda idx: 3
        a.observar(s, 0, 5.0, sp, False)
        self.assertEqual(a.siguiente_accion, 3)
        self.assertEqual(a.elegir((0, 42, 1, 81)), 3)
        self.assertIsNone(a.siguiente_accion)

    def test_terminal_limpia_la_accion_arrastrada(self):
        a = Sarsa()
        a.siguiente_accion = 2
        a.observar((0, 2, 0, 3), 0, -40.0, None, True)
        self.assertIsNone(a.siguiente_accion)


class PoliticaEpsilonGreedy(unittest.TestCase):

    def test_tabla_inicia_en_cero(self):
        self.assertEqual(QLearning().Q.shape, (N_ESTADOS, N_ACCIONES))
        self.assertEqual(QLearning().Q.sum(), 0.0)

    def test_decaimiento_de_epsilon(self):
        a = QLearning(epsilon=1.0, epsilon_min=0.05, decaimiento=0.995)
        a.decaer_epsilon()
        self.assertAlmostEqual(a.epsilon, 0.995)
        a.epsilon = 0.05
        a.decaer_epsilon()
        self.assertAlmostEqual(a.epsilon, 0.05)

    def test_evaluacion_rompe_empates_por_menor_codigo(self):
        a = QLearning()
        a.evaluar_modo(True)
        s = (0, 2, 0, 3)
        a.Q[indice(s)] = [7, 7, 3, 7]
        self.assertEqual(a.mejor_accion(indice(s)), 0)

    def test_evaluacion_no_explora(self):
        a = QLearning(epsilon=1.0)
        a.evaluar_modo(True)
        s = (0, 2, 0, 3)
        a.Q[indice(s)] = [0, 0, 9, 0]
        self.assertTrue(all(a.politica(indice(s)) == 2 for _ in range(200)))

    def test_explotacion_elige_el_maximo(self):
        a = QLearning(epsilon=0.0)
        s = (0, 2, 0, 3)
        a.Q[indice(s)] = [1, 1, 5, 1]
        self.assertEqual(a.politica(indice(s)), 2)


class GeneradoresIndependientes(unittest.TestCase):

    def test_el_clima_no_depende_del_agente(self):
        esperado = generar_climas(100000)
        for agente in (QLearning(semilla=1), Sarsa(semilla=99), Aleatorio()):
            e = Entorno(0)
            correr_temporada(e, agente, 100000, aprender=agente.entrena)
            self.assertEqual(e.climas, esperado)

    def test_entrenamiento_reproducible(self):
        tablas = []
        for _ in range(2):
            a = QLearning(semilla=7)
            e = Entorno(0)
            for ep in range(50):
                correr_temporada(e, a, ep, aprender=True)
                a.decaer_epsilon()
            tablas.append(a.Q.copy())
        self.assertTrue((tablas[0] == tablas[1]).all())

    def test_evaluacion_no_modifica_la_tabla(self):
        a = QLearning(semilla=3)
        e = Entorno(0)
        for ep in range(100):
            correr_temporada(e, a, ep, aprender=True)
            a.decaer_epsilon()
        antes = a.Q.copy()
        a.evaluar_modo(True)
        for s in range(200000, 200010):
            correr_temporada(e, a, s, aprender=False)
        self.assertTrue((antes == a.Q).all())


class ProtocoloDeEvaluacion(unittest.TestCase):
    """evaluar() debe imponer epsilon=0 aunque el agente venga entrenando."""

    def _entrenado(self):
        a = QLearning(semilla=0)
        e = Entorno(0)
        for ep in range(300):
            correr_temporada(e, a, ep, aprender=True)
            a.decaer_epsilon()
        return a

    def test_evaluar_es_deterministico_sin_activar_modo(self):
        from core.protocol import evaluar, promedios
        a = self._entrenado()
        self.assertGreater(a.epsilon, 0.05)
        self.assertFalse(a.modo_evaluacion)
        semillas = list(range(200000, 200020))
        r1 = promedios(evaluar(a, semillas))["recompensa"]
        r2 = promedios(evaluar(a, semillas))["recompensa"]
        self.assertEqual(r1, r2)

    def test_evaluar_no_altera_la_tabla(self):
        from core.protocol import evaluar
        a = self._entrenado()
        antes = a.Q.copy()
        evaluar(a, list(range(200000, 200020)))
        self.assertTrue((antes == a.Q).all())

    def test_evaluar_restaura_el_modo_previo(self):
        from core.protocol import evaluar
        a = self._entrenado()
        epsilon_previo = a.epsilon
        evaluar(a, list(range(200000, 200005)))
        self.assertFalse(a.modo_evaluacion)
        self.assertEqual(a.epsilon, epsilon_previo)

    def test_evaluar_funciona_con_baselines(self):
        from core.protocol import evaluar, promedios
        filas = evaluar(RiegoUmbral(), list(range(200000, 200010)))
        self.assertEqual(len(filas), 10)
        self.assertEqual(promedios(filas)["supervivencia_pct"], 100.0)


class Aprendizaje(unittest.TestCase):

    def test_la_recompensa_mejora_con_el_entrenamiento(self):
        for clase in (QLearning, Sarsa):
            a = clase(semilla=0)
            e = Entorno(0)
            primeras, ultimas = [], []
            for ep in range(1500):
                r = correr_temporada(e, a, ep, aprender=True)["recompensa"]
                a.decaer_epsilon()
                if ep < 100:
                    primeras.append(r)
                elif ep >= 1400:
                    ultimas.append(r)
            media_ini = sum(primeras) / len(primeras)
            media_fin = sum(ultimas) / len(ultimas)
            self.assertGreater(media_fin, media_ini, f"{clase.nombre} no mejoro")


if __name__ == "__main__":
    unittest.main(verbosity=2)
