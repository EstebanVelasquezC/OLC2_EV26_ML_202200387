const $ = (id) => document.getElementById(id);
const CLASES_CIELO = ["soleado", "nublado", "lluvia-ligera", "lluvia-fuerte"];

async function pedir(url, cuerpo) {
  const opciones = cuerpo === undefined
    ? {}
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo) };
  const respuesta = await fetch(url, opciones);
  const datos = await respuesta.json();
  if (!respuesta.ok) throw new Error(datos.error || "error en la peticion");
  return datos;
}

// --- pestanas ---
document.querySelectorAll(".pestana").forEach((boton) => {
  boton.addEventListener("click", () => {
    document.querySelectorAll(".pestana").forEach((b) => b.classList.remove("activa"));
    document.querySelectorAll(".vista").forEach((v) => v.classList.remove("activa"));
    boton.classList.add("activa");
    $("vista-" + boton.dataset.vista).classList.add("activa");
  });
});

// --- catalogo de agentes ---
let catalogo = { baselines: [], tablas: [] };

async function cargarCatalogo() {
  catalogo = await pedir("/api/agentes");
  const todos = [...catalogo.baselines, ...catalogo.tablas];

  const seleccionado = $("sim-agente").value;
  $("sim-agente").innerHTML = todos
    .map((a) => `<option value="${a.clave}">${a.nombre}</option>`).join("");
  if (todos.some((a) => a.clave === seleccionado)) $("sim-agente").value = seleccionado;

  const marcados = new Set([...document.querySelectorAll("#cmp-agentes input:checked")]
    .map((i) => i.value));
  const porDefecto = marcados.size === 0;
  $("cmp-agentes").innerHTML = "<legend>Agentes</legend>" + todos.map((a) => {
    const activo = porDefecto
      ? (a.clave.startsWith("baseline:") || a.clave.endsWith("_c1"))
      : marcados.has(a.clave);
    return `<label><input type="checkbox" value="${a.clave}" ${activo ? "checked" : ""}>${a.nombre}</label>`;
  }).join("");
}

// --- simulacion ---
function claseHumedad(h) {
  if (h >= 45 && h <= 75) return "humedad-optima";
  if ((h >= 30 && h <= 44) || (h >= 76 && h <= 85)) return "";
  if ((h >= 20 && h <= 29) || (h >= 86 && h <= 95)) return "humedad-riesgo";
  return "humedad-critica";
}

function mezclar(a, b, t) {
  const c = (i) => Math.round(a[i] + (b[i] - a[i]) * t);
  return `rgb(${c(0)},${c(1)},${c(2)})`;
}

function dibujarParcela(e) {
  const cielo = $("cielo");
  CLASES_CIELO.forEach((c) => cielo.classList.remove(c));
  cielo.classList.add(CLASES_CIELO[e.clima_codigo]);
  $("etiqueta-clima").textContent = `${e.clima.toUpperCase()}  ·  LLUVIA ${e.lluvia} MM  ·  PERDIDA ${e.perdida}`;

  const gotas = e.clima_codigo === 2 ? 16 : e.clima_codigo === 3 ? 34 : 0;
  $("lluvia").innerHTML = Array.from({ length: gotas }, () =>
    `<i style="left:${Math.random() * 98}%;top:${Math.random() * 90}%"></i>`).join("");

  // El tamano del cultivo refleja el crecimiento acumulado, no el dia.
  const segmentos = Math.max(1, Math.round((e.crecimiento_pct / 100) * 8));
  const planta = $("planta");
  planta.className = "planta" + (e.salud === 0 ? " muerta" : e.salud < 40 ? " marchita" : "");
  planta.innerHTML = '<div class="tuberculo"></div>' +
    '<div class="segmento"></div>'.repeat(segmentos);

  const seco = [201, 168, 111], humedo = [74, 52, 24];
  const t = Math.min(1, e.humedad / 100);
  $("suelo").innerHTML = Array.from({ length: 6 }, (_, i) =>
    `<i style="background:${mezclar(seco, humedo, Math.min(1, t + (i % 2) * 0.05))}"></i>`).join("");

  $("pie-dia").textContent = `Dia ${e.dia} de ${e.dias_totales}`;
  const pill = $("pie-condicion");
  pill.textContent = e.condicion;
  pill.className = "estado-pill" + (e.sobrevivio ? " completo" : e.terminado ? " muerto" : "");
}

function dibujarIndicadores(e) {
  $("barra-humedad").style.width = e.humedad + "%";
  $("barra-humedad").className = claseHumedad(e.humedad);
  $("val-humedad").textContent = e.humedad + " %";
  $("barra-salud").style.width = e.salud + "%";
  $("barra-salud").className = e.salud >= 70 ? "humedad-optima" : e.salud >= 40 ? "" : "humedad-critica";
  $("val-salud").textContent = e.salud + " %";
  $("barra-crecimiento").style.width = e.crecimiento_pct + "%";
  $("val-crecimiento").textContent = e.crecimiento_pct + " %";

  $("val-fase").textContent = e.fase;
  $("val-clima").textContent = e.clima;
  $("val-estado").textContent = e.estado_discreto;
  $("val-accion").textContent = e.accion ? `${e.accion} (${e.riego_mm} mm)` : "-";
  $("val-recompensa").textContent = e.recompensa === null ? "-" : e.recompensa;
  $("val-acumulada").textContent = e.acumulada;
  $("val-agua").textContent = e.agua + " mm";
  $("val-optimos").textContent = `${e.dias_optimos} de ${e.dia}`;
}

function dibujarTraza(filas) {
  $("tabla-traza").tBodies[0].innerHTML = filas.slice().reverse().map((f) =>
    `<tr class="${f.terminado ? "terminal" : ""}">
      <td>${f.dia}</td><td>${f.clima}</td><td>${f.estado}</td>
      <td>${f.nombre_accion} (${f.riego_mm} mm)</td>
      <td>${f.humedad}</td><td>${f.salud}</td><td>${f.crecimiento}</td>
      <td>${f.agua}</td><td>${f.recompensa}</td><td>${f.acumulada}</td>
    </tr>`).join("");
}

function pintar(e) {
  $("sim-vacio").classList.add("oculto");
  $("sim-panel").classList.remove("oculto");
  dibujarParcela(e);
  dibujarIndicadores(e);
  dibujarTraza(e.traza);
  $("btn-dia").disabled = e.terminado;
  $("btn-temporada").disabled = e.terminado;
  $("btn-reiniciar").disabled = false;
  $("btn-exportar").classList.toggle("deshabilitado", e.traza.length === 0);
}

async function iniciarTemporada() {
  const cuerpo = { agente: $("sim-agente").value, semilla: Number($("sim-semilla").value) };
  pintar(await pedir("/api/simulacion/iniciar", cuerpo));
}

$("btn-iniciar").addEventListener("click", () => iniciarTemporada().catch(mostrarError));
$("btn-reiniciar").addEventListener("click", () => iniciarTemporada().catch(mostrarError));
$("btn-dia").addEventListener("click", async () => {
  try { pintar(await pedir("/api/simulacion/paso", {})); } catch (e) { mostrarError(e); }
});
$("btn-temporada").addEventListener("click", async () => {
  try { pintar(await pedir("/api/simulacion/temporada", {})); } catch (e) { mostrarError(e); }
});

function mostrarError(error) { alert(error.message); }

// --- entrenamiento ---
$("form-entrenar").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const cuerpo = {
    algoritmo: $("ent-algoritmo").value,
    episodios: Number($("ent-episodios").value),
    alfa: Number($("ent-alfa").value),
    gamma: Number($("ent-gamma").value),
    epsilon: Number($("ent-epsilon").value),
    epsilon_min: Number($("ent-epsilon-min").value),
    decaimiento: Number($("ent-decaimiento").value),
    semilla: Number($("ent-semilla").value),
    nombre: $("ent-nombre").value.trim(),
  };
  try {
    await pedir("/api/entrenar", cuerpo);
    $("ent-progreso").classList.remove("oculto");
    seguirProgreso();
  } catch (e) { mostrarError(e); }
});

async function seguirProgreso() {
  const p = await pedir("/api/entrenamiento");
  const pct = p.total ? Math.round((p.episodio / p.total) * 100) : 0;
  $("barra-entrenamiento").style.width = pct + "%";
  if (p.estado === "corriendo") {
    $("ent-texto").textContent = `Entrenando ${p.nombre}: episodio ${p.episodio} de ${p.total} (${pct} %)`;
    setTimeout(seguirProgreso, 250);
  } else if (p.estado === "terminado") {
    $("ent-texto").textContent = `${p.mensaje}. ${p.total} episodios completados.`;
    cargarCatalogo();
  } else if (p.estado === "error") {
    $("ent-texto").textContent = "Error: " + p.mensaje;
  }
}

// --- comparacion ---
let filasComparacion = [];

$("btn-comparar").addEventListener("click", async () => {
  const agentes = [...document.querySelectorAll("#cmp-agentes input:checked")].map((i) => i.value);
  if (agentes.length === 0) return mostrarError(new Error("selecciona al menos un agente"));
  $("btn-comparar").disabled = true;
  $("btn-comparar").textContent = "Evaluando...";
  try {
    const r = await pedir("/api/comparar", { conjunto: $("cmp-conjunto").value, agentes });
    filasComparacion = r.filas;
    $("tabla-comparacion").tBodies[0].innerHTML = r.filas.map((f) =>
      `<tr><td>${f.agente}</td><td>${f.recompensa}</td><td>${f.crecimiento}</td>
       <td>${f.salud}</td><td>${f.agua}</td><td>${f.supervivencia_pct} %</td>
       <td>${f.dias_optimos}</td></tr>`).join("");
    $("cmp-resultado").classList.remove("oculto");
    $("btn-exportar-cmp").disabled = r.filas.length === 0;
  } catch (e) { mostrarError(e); }
  $("btn-comparar").disabled = false;
  $("btn-comparar").textContent = "Evaluar";
});

$("btn-exportar-cmp").addEventListener("click", async () => {
  const respuesta = await fetch("/api/exportar/comparacion", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filas: filasComparacion }),
  });
  const blob = await respuesta.blob();
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(blob);
  enlace.download = "comparacion.csv";
  enlace.click();
  URL.revokeObjectURL(enlace.href);
});

cargarCatalogo();
