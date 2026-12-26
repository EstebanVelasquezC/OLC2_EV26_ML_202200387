"""Verificacion de la aplicacion: rutas, simulacion, entrenamiento y comparacion."""

import os
import pathlib
import shutil
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import server
from core import persistence
from core.env import DIAS_TEMPORADA


class ClienteBase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        server.app.config["TESTING"] = True
        cls.cliente = server.app.test_client()

    def setUp(self):
        server.simulacion.__init__()


class Paginas(ClienteBase):

    def test_la_pagina_carga(self):
        r = self.cliente.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"AgroMind", r.data)

    def test_catalogo_lista_los_tres_baselines(self):
        d = self.cliente.get("/api/agentes").get_json()
        self.assertEqual(len(d["baselines"]), 3)
        self.assertIn("tabla:qlearning_c1", [t["clave"] for t in d["tablas"]])


class Simulacion(ClienteBase):

    def _iniciar(self, agente="baseline:umbral", semilla=200000):
        return self.cliente.post("/api/simulacion/iniciar",
                                 json={"agente": agente, "semilla": semilla}).get_json()

    def test_iniciar_devuelve_el_estado_inicial(self):
        d = self._iniciar()
        self.assertEqual((d["dia"], d["humedad"], d["salud"]), (1, 50, 80))
        self.assertEqual(d["crecimiento"], 0)
        self.assertEqual(d["agua"], 0)
        self.assertFalse(d["terminado"])

    def test_el_estado_muestra_todo_lo_que_pide_el_enunciado(self):
        self._iniciar()
        d = self.cliente.post("/api/simulacion/paso", json={}).get_json()
        for campo in ("clima", "fase", "humedad", "salud", "crecimiento",
                      "agua", "accion", "recompensa", "condicion"):
            self.assertIn(campo, d, campo)
            self.assertIsNotNone(d[campo], campo)

    def test_un_paso_avanza_un_dia(self):
        self._iniciar()
        d = self.cliente.post("/api/simulacion/paso", json={}).get_json()
        self.assertEqual(d["dia"], 2)
        self.assertEqual(len(d["traza"]), 1)

    def test_temporada_completa_termina(self):
        self._iniciar()
        d = self.cliente.post("/api/simulacion/temporada", json={}).get_json()
        self.assertTrue(d["terminado"])
        self.assertTrue(d["sobrevivio"])
        self.assertEqual(d["dia"], DIAS_TEMPORADA)
        self.assertEqual(d["condicion"], "Temporada completada")

    def test_el_agente_aleatorio_muere_y_lo_reporta(self):
        self._iniciar(agente="baseline:aleatorio", semilla=200000)
        d = self.cliente.post("/api/simulacion/temporada", json={}).get_json()
        self.assertTrue(d["terminado"])
        self.assertFalse(d["sobrevivio"])
        self.assertEqual(d["salud"], 0)
        self.assertEqual(d["condicion"], "Cultivo muerto")

    def test_no_avanza_despues_de_terminar(self):
        self._iniciar()
        self.cliente.post("/api/simulacion/temporada", json={})
        d = self.cliente.post("/api/simulacion/paso", json={}).get_json()
        self.assertEqual(d["dia"], DIAS_TEMPORADA)

    def test_reiniciar_repite_la_misma_temporada(self):
        primera = self._iniciar()
        self.cliente.post("/api/simulacion/temporada", json={})
        segunda = self._iniciar()
        self.assertEqual(segunda["dia"], 1)
        self.assertEqual(primera["clima"], segunda["clima"])

    def test_la_tabla_q_cargada_reproduce_la_evaluacion(self):
        self._iniciar(agente="tabla:qlearning_c1", semilla=200000)
        a = self.cliente.post("/api/simulacion/temporada", json={}).get_json()
        self._iniciar(agente="tabla:qlearning_c1", semilla=200000)
        b = self.cliente.post("/api/simulacion/temporada", json={}).get_json()
        self.assertEqual(a["acumulada"], b["acumulada"])

    def test_paso_sin_temporada_es_error(self):
        self.assertEqual(self.cliente.post("/api/simulacion/paso", json={}).status_code, 400)

    def test_agente_inexistente_es_error(self):
        r = self.cliente.post("/api/simulacion/iniciar",
                              json={"agente": "tabla:no_existe", "semilla": 1})
        self.assertEqual(r.status_code, 400)

    def test_exportar_traza_devuelve_csv(self):
        self._iniciar()
        self.cliente.post("/api/simulacion/temporada", json={})
        r = self.cliente.get("/api/exportar/traza")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r.headers["Content-Type"])
        self.assertEqual(len(r.data.decode().strip().splitlines()), DIAS_TEMPORADA + 1)


class Comparacion(ClienteBase):

    def test_compara_los_cinco_agentes(self):
        claves = ["baseline:aleatorio", "baseline:fijo", "baseline:umbral",
                  "tabla:qlearning_c1", "tabla:sarsa_c1"]
        d = self.cliente.post("/api/comparar",
                              json={"conjunto": "prueba", "agentes": claves}).get_json()
        self.assertEqual(len(d["filas"]), 5)
        self.assertEqual(d["temporadas"], 100)
        por_nombre = {f["agente"]: f for f in d["filas"]}
        self.assertAlmostEqual(por_nombre["Q-Learning (qlearning_c1)"]["recompensa"], 472.29, places=2)
        self.assertEqual(por_nombre["Riego por umbral"]["supervivencia_pct"], 100.0)

    def test_la_comparacion_no_modifica_la_tabla_q(self):
        from core.persistence import cargar_agente
        antes, _ = cargar_agente("qlearning_c1")
        copia = antes.Q.copy()
        self.cliente.post("/api/comparar",
                          json={"conjunto": "prueba", "agentes": ["tabla:qlearning_c1"]})
        despues, _ = cargar_agente("qlearning_c1")
        self.assertTrue((copia == despues.Q).all())

    def test_exportar_comparacion_devuelve_csv(self):
        filas = [{"agente": "X", "recompensa": 1.0}]
        r = self.cliente.post("/api/exportar/comparacion", json={"filas": filas})
        self.assertEqual(r.status_code, 200)
        self.assertIn("agente,recompensa", r.data.decode())


class Entrenamiento(ClienteBase):
    """Escribe en un directorio temporal: data/ es carpeta de entregables."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._dir_real = persistence.DIR_DATOS
        cls._reportes_real = server.DIR_REPORTES
        cls._temporal = tempfile.mkdtemp()
        persistence.DIR_DATOS = pathlib.Path(cls._temporal)
        server.DIR_REPORTES = pathlib.Path(cls._temporal)

    @classmethod
    def tearDownClass(cls):
        persistence.DIR_DATOS = cls._dir_real
        server.DIR_REPORTES = cls._reportes_real
        shutil.rmtree(cls._temporal, ignore_errors=True)

    def _esperar(self, limite=30):
        for _ in range(limite * 10):
            estado = self.cliente.get("/api/entrenamiento").get_json()
            if estado["estado"] in ("terminado", "error"):
                return estado
            time.sleep(0.1)
        self.fail("el entrenamiento no termino")

    def test_entrena_y_guarda_la_tabla(self):
        r = self.cliente.post("/api/entrenar", json={
            "algoritmo": "qlearning", "episodios": 150, "nombre": "_app_test"})
        self.assertEqual(r.status_code, 200)
        estado = self._esperar()
        self.assertEqual(estado["estado"], "terminado")
        self.assertEqual(estado["episodio"], 150)
        self.assertTrue((persistence.DIR_DATOS / "_app_test.npz").exists())
        self.assertTrue((persistence.DIR_DATOS / "_app_test.json").exists())

    def test_entrenar_escribe_el_reporte_por_episodio(self):
        """El reporte de entrenamiento es obligatorio tambien desde la interfaz."""
        self.cliente.post("/api/entrenar", json={
            "algoritmo": "sarsa", "episodios": 120, "nombre": "_app_reporte"})
        self.assertEqual(self._esperar()["estado"], "terminado")
        csv_salida = server.DIR_REPORTES / "entrenamiento__app_reporte.csv"
        self.assertTrue(csv_salida.exists())
        lineas = csv_salida.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lineas), 121)
        for campo in ("algoritmo", "configuracion", "semilla", "dias", "recompensa",
                      "crecimiento", "salud", "agua", "sobrevivio"):
            self.assertIn(campo, lineas[0])

    def test_algoritmo_desconocido_es_error(self):
        r = self.cliente.post("/api/entrenar", json={"algoritmo": "inventado"})
        self.assertEqual(r.status_code, 400)

    def test_hiperparametros_invalidos_son_error(self):
        r = self.cliente.post("/api/entrenar",
                              json={"algoritmo": "qlearning", "alfa": "mucho"})
        self.assertEqual(r.status_code, 400)

    def test_rechaza_demasiados_episodios(self):
        self.cliente.post("/api/entrenar", json={
            "algoritmo": "sarsa", "episodios": 100001, "nombre": "_app_limite"})
        self.assertEqual(self._esperar()["estado"], "error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
