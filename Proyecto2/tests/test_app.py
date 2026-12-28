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
from core.agents import QLearning, Sarsa
from core.env import DIAS_TEMPORADA
from experiments.train import entrenar

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HAY_TABLAS_ENTRENADAS = (RAIZ / "data" / "qlearning_c1.npz").exists()


class ClienteBase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        server.app.config["TESTING"] = True
        cls.cliente = server.app.test_client()

    def setUp(self):
        server.simulacion.__init__()


class ConTablasPropias(ClienteBase):
    """Entrena tablas pequenas en un directorio temporal.

    Las pruebas no deben depender de que ya se haya ejecutado la experimentacion:
    un repositorio recien clonado no tiene nada en data/.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._dir_real = persistence.DIR_DATOS
        cls._temporal = tempfile.mkdtemp()
        persistence.DIR_DATOS = pathlib.Path(cls._temporal)
        for nombre, clase in (("qlearning_c1", QLearning), ("sarsa_c1", Sarsa)):
            agente = clase(semilla=0)
            entrenar(agente, 150, etiqueta=nombre)
            persistence.guardar_agente(agente, nombre, extra={"episodios": 150})

    @classmethod
    def tearDownClass(cls):
        persistence.DIR_DATOS = cls._dir_real
        shutil.rmtree(cls._temporal, ignore_errors=True)


class Paginas(ConTablasPropias):

    def test_la_pagina_carga(self):
        r = self.cliente.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"AgroMind", r.data)

    def test_catalogo_lista_los_tres_baselines(self):
        d = self.cliente.get("/api/agentes").get_json()
        self.assertEqual(len(d["baselines"]), 3)
        self.assertIn("tabla:qlearning_c1", [t["clave"] for t in d["tablas"]])


class Simulacion(ConTablasPropias):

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

    def test_la_traza_llega_completa_y_en_orden(self):
        """La interfaz debe poder mostrar del dia 1 al 90, no solo los ultimos."""
        self._iniciar()
        d = self.cliente.post("/api/simulacion/temporada", json={}).get_json()
        self.assertEqual(len(d["traza"]), DIAS_TEMPORADA)
        self.assertEqual([f["dia"] for f in d["traza"]],
                         list(range(1, DIAS_TEMPORADA + 1)))
        self.assertEqual(d["traza"][-1]["terminado"], 1)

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


class Comparacion(ConTablasPropias):

    def test_compara_los_cinco_agentes(self):
        claves = ["baseline:aleatorio", "baseline:fijo", "baseline:umbral",
                  "tabla:qlearning_c1", "tabla:sarsa_c1"]
        d = self.cliente.post("/api/comparar",
                              json={"conjunto": "prueba", "agentes": claves}).get_json()
        self.assertEqual(len(d["filas"]), 5)
        self.assertEqual(d["temporadas"], 100)
        por_nombre = {f["agente"]: f for f in d["filas"]}
        self.assertEqual(por_nombre["Riego por umbral"]["supervivencia_pct"], 100.0)
        self.assertEqual(por_nombre["Aleatorio"]["supervivencia_pct"], 0.0)

    def test_la_comparacion_no_modifica_la_tabla_q(self):
        from core.persistence import cargar_agente
        antes, _ = cargar_agente("qlearning_c1")
        copia = antes.Q.copy()
        self.cliente.post("/api/comparar",
                          json={"conjunto": "prueba", "agentes": ["tabla:qlearning_c1"]})
        despues, _ = cargar_agente("qlearning_c1")
        self.assertTrue((copia == despues.Q).all())

    def test_rango_personalizado(self):
        """El enunciado permite evaluar con temporadas adicionales."""
        d = self.cliente.post("/api/comparar", json={
            "conjunto": "personalizado", "semilla_inicial": 555000,
            "temporadas": 25, "agentes": ["baseline:umbral"]}).get_json()
        self.assertEqual(d["temporadas"], 25)
        self.assertEqual(d["semilla_inicial"], 555000)
        self.assertEqual(len(d["filas"]), 1)

    def test_rango_personalizado_rechaza_cantidades_invalidas(self):
        for cantidad in (0, -5, 501):
            r = self.cliente.post("/api/comparar", json={
                "conjunto": "personalizado", "semilla_inicial": 1,
                "temporadas": cantidad, "agentes": ["baseline:umbral"]})
            self.assertEqual(r.status_code, 400, f"cantidad={cantidad}")

    def test_rango_personalizado_rechaza_valores_no_numericos(self):
        r = self.cliente.post("/api/comparar", json={
            "conjunto": "personalizado", "semilla_inicial": "x",
            "temporadas": 10, "agentes": ["baseline:umbral"]})
        self.assertEqual(r.status_code, 400)

    def test_exportar_comparacion_devuelve_csv(self):
        filas = [{"agente": "X", "recompensa": 1.0}]
        r = self.cliente.post("/api/exportar/comparacion", json={"filas": filas})
        self.assertEqual(r.status_code, 200)
        self.assertIn("agente,recompensa", r.data.decode())


class TablaQ(ConTablasPropias):

    def test_devuelve_los_240_estados_decodificados(self):
        d = self.cliente.get("/api/tabla-q/qlearning_c1").get_json()
        self.assertEqual(d["estados"], 240)
        self.assertEqual(d["acciones"], 4)
        self.assertEqual(len(d["filas"]), 240)
        self.assertEqual(len(d["acciones_nombres"]), 4)

    def test_el_estado_decodificado_corresponde_al_indice(self):
        from core.state import desde_indice
        filas = self.cliente.get("/api/tabla-q/qlearning_c1").get_json()["filas"]
        for fila in (filas[0], filas[35], filas[239]):
            f, hn, c, sn = desde_indice(fila["indice"])
            self.assertEqual(fila["tupla"], f"({f}, {hn}, {c}, {sn})")
            self.assertEqual(len(fila["q"]), 4)

    def test_marca_los_estados_sin_visitar(self):
        filas = self.cliente.get("/api/tabla-q/qlearning_c1").get_json()["filas"]
        for fila in filas:
            if not fila["visitado"]:
                self.assertEqual(fila["q"], [0.0, 0.0, 0.0, 0.0])
                self.assertIsNone(fila["mejor"])

    def test_la_mejor_accion_desempata_por_menor_codigo(self):
        filas = self.cliente.get("/api/tabla-q/qlearning_c1").get_json()["filas"]
        for fila in filas:
            if fila["visitado"]:
                maximo = max(fila["q"])
                self.assertEqual(fila["mejor"], fila["q"].index(maximo))

    def test_tabla_inexistente_es_404(self):
        self.assertEqual(self.cliente.get("/api/tabla-q/no_existe").status_code, 404)

    def test_no_permite_salir_del_directorio(self):
        r = self.cliente.get("/api/tabla-q/..%2F..%2Fetc%2Fpasswd")
        self.assertIn(r.status_code, (404, 308))


class Reportes(ClienteBase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._real = server.DIR_REPORTES
        cls._temporal = tempfile.mkdtemp()
        server.DIR_REPORTES = pathlib.Path(cls._temporal)
        (server.DIR_REPORTES / "demo.csv").write_text(
            "a,b\n1,2\n3,4\n", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        server.DIR_REPORTES = cls._real
        shutil.rmtree(cls._temporal, ignore_errors=True)

    def test_lista_los_reportes_con_filas_y_tamano(self):
        d = self.cliente.get("/api/reportes").get_json()
        demo = next(a for a in d["archivos"] if a["nombre"] == "demo.csv")
        self.assertEqual(demo["filas"], 2)
        self.assertEqual(demo["tipo"], "CSV")
        self.assertGreater(demo["kb"], 0)

    def test_descarga_un_reporte(self):
        # send_file mantiene abierto el archivo hasta que se cierra la respuesta
        with self.cliente.get("/api/reportes/demo.csv") as r:
            self.assertEqual(r.status_code, 200)
            self.assertIn("a,b", r.data.decode())

    def test_reporte_inexistente_es_404(self):
        self.assertEqual(self.cliente.get("/api/reportes/otro.csv").status_code, 404)

    def test_no_permite_salir_del_directorio(self):
        for intento in ("..%2F..%2Fetc%2Fpasswd", "....//etc//passwd"):
            r = self.cliente.get(f"/api/reportes/{intento}")
            self.assertIn(r.status_code, (404, 308), intento)


@unittest.skipUnless(HAY_TABLAS_ENTRENADAS,
                     "requiere ejecutar primero: python3 -m experiments.tune")
class RegresionDeResultados(ClienteBase):
    """Con las tablas entrenadas presentes, la interfaz debe dar los numeros
    publicados en el manual tecnico."""

    def test_reproduce_la_prueba_final(self):
        claves = ["baseline:umbral", "tabla:qlearning_c1", "tabla:sarsa_c1"]
        d = self.cliente.post("/api/comparar",
                              json={"conjunto": "prueba", "agentes": claves}).get_json()
        por_nombre = {f["agente"]: f["recompensa"] for f in d["filas"]}
        self.assertAlmostEqual(por_nombre["Riego por umbral"], 378.30, places=2)
        self.assertAlmostEqual(por_nombre["Q-Learning (qlearning_c1)"], 472.29, places=2)
        self.assertAlmostEqual(por_nombre["SARSA (sarsa_c1)"], 456.81, places=2)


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
