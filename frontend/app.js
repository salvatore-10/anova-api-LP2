const API_BASE = "";

let token = sessionStorage.getItem("anova_token") || "";
let rolActual = sessionStorage.getItem("anova_rol") || "";
let usuarioActual = sessionStorage.getItem("anova_usuario") || "";

const elAlerta = document.getElementById("alerta");
const elLogin = document.getElementById("seccion-login");
const elApp = document.getElementById("seccion-app");
const elSesionInfo = document.getElementById("sesion-info");
const elUsuarioBadge = document.getElementById("usuario-badge");
const elTabAdmin = document.getElementById("tab-admin");
const elPanelResultados = document.getElementById("panel-resultados");
const elConclusion = document.getElementById("res-conclusion");
const elMetricas = document.getElementById("res-metricas");
const elExtra = document.getElementById("res-extra");
const elTablaBody = document.getElementById("res-tabla-body");
const elResJson = document.getElementById("res-json");
const elBtnJson = document.getElementById("btn-toggle-json");

elBtnJson.addEventListener("click", () => {
  elResJson.classList.toggle("oculto");
  elBtnJson.textContent = elResJson.classList.contains("oculto") ? "Ver JSON tecnico" : "Ocultar JSON tecnico";
});

function mostrarAlerta(texto, tipo = "exito") {
  elAlerta.textContent = texto;
  elAlerta.className = `alerta alerta-${tipo === "error" ? "error" : "exito"}`;
  elAlerta.classList.remove("oculto");
}

function ocultarAlerta() {
  elAlerta.classList.add("oculto");
}

async function apiFetch(ruta, opciones = {}) {
  const headers = { "Content-Type": "application/json", ...(opciones.headers || {}) };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const resp = await fetch(`${API_BASE}${ruta}`, { ...opciones, headers });
  const data = await resp.json();
  if (!resp.ok || data.estado === "error") {
    const detalle = data.errores && data.errores.length ? data.errores.map(e => `${e.campo}: ${e.detalle}`).join(" | ") : data.mensaje;
    throw new Error(detalle || "Error en la solicitud");
  }
  return data;
}

function fmtNum(v) {
  return v === null || v === undefined ? "-" : String(v);
}

function renderizarResultadoVisual(res) {
  elPanelResultados.classList.remove("oculto");
  elConclusion.textContent = res.conclusion || "";
  elResJson.textContent = JSON.stringify(res, null, 2);
  elResJson.classList.add("oculto");
  elBtnJson.textContent = "Ver JSON tecnico";

  const cards = [];
  if (res.id_historial !== undefined) cards.push(["Registro #", res.id_historial]);
  cards.push(["Alfa (nivel de significancia)", res.alfa]);
  if (res.tipo === "uno_factor") {
    cards.push(["Estadistico F (razon de varianzas)", fmtNum(res.estadistico_f)]);
    cards.push(["p-valor (probabilidad de significancia)", fmtNum(res.p_valor)]);
    cards.push(["Rechaza H0 (hipotesis nula)", res.rechaza_h0 ? "Si" : "No"]);
  } else {
    cards.push(["Observaciones", fmtNum(res.total_observaciones)]);
  }

  elMetricas.innerHTML = cards.map(([label, val]) => `
    <div class="metrica-card">
      <div class="metrica-label">${label}</div>
      <div class="metrica-valor">${val}</div>
    </div>
  `).join("");

  if (res.tipo === "uno_factor" && res.resumen_grupos) {
    const filasGrupos = Object.entries(res.resumen_grupos).map(([nombre, info]) => `
      <tr>
        <td>${nombre}</td>
        <td>${info.n}</td>
        <td>${info.media}</td>
        <td>${info.desviacion_std}</td>
      </tr>
    `).join("");
    elExtra.innerHTML = `
      <h3>Resumen por grupos</h3>
      <div class="tabla-wrap espacio-arriba">
        <table class="tabla-anova">
          <thead>
            <tr><th>Grupo</th><th>n (cantidad de datos)</th><th>Media (promedio)</th><th>Desv. Std (desviacion estandar)</th></tr>
          </thead>
          <tbody>${filasGrupos}</tbody>
        </table>
      </div>
    `;
  } else if (res.tipo === "dos_factores" && res.efectos) {
    const filasEfectos = Object.entries(res.efectos).map(([efecto, info]) => `
      <tr>
        <td>${efecto}</td>
        <td>${fmtNum(info.estadistico_f)}</td>
        <td>${fmtNum(info.p_valor)}</td>
        <td><span class="badge-sig ${info.significativo ? "badge-si" : "badge-no"}">${info.significativo ? "Significativo" : "No significativo"}</span></td>
      </tr>
    `).join("");
    elExtra.innerHTML = `
      <h3>Evaluacion de efectos</h3>
      <div class="tabla-wrap espacio-arriba">
        <table class="tabla-anova">
          <thead>
            <tr><th>Fuente</th><th>Estadistico F (razon de varianzas)</th><th>p-valor (probabilidad de significancia)</th><th>Resultado</th></tr>
          </thead>
          <tbody>${filasEfectos}</tbody>
        </table>
      </div>
    `;
  } else {
    elExtra.innerHTML = "";
  }

  const filasAnova = (res.tabla_anova || []).map(f => `
    <tr>
      <td>${f.fuente}</td>
      <td>${fmtNum(f.sc)}</td>
      <td>${fmtNum(f.gl)}</td>
      <td>${fmtNum(f.mc)}</td>
      <td>${fmtNum(f.f)}</td>
      <td>${fmtNum(f.p_valor)}</td>
    </tr>
  `).join("");
  elTablaBody.innerHTML = filasAnova;
}

function actualizarEstadoSesion() {
  if (token) {
    elLogin.classList.add("oculto");
    elApp.classList.remove("oculto");
    elSesionInfo.classList.remove("oculto");
    elUsuarioBadge.textContent = `${usuarioActual} (${rolActual})`;
    if (rolActual === "admin") {
      elTabAdmin.classList.remove("oculto");
    } else {
      elTabAdmin.classList.add("oculto");
    }
  } else {
    elLogin.classList.remove("oculto");
    elApp.classList.add("oculto");
    elSesionInfo.classList.add("oculto");
    elPanelResultados.classList.add("oculto");
  }
}

document.getElementById("form-login").addEventListener("submit", async (e) => {
  e.preventDefault();
  ocultarAlerta();
  const usuario = document.getElementById("login-usuario").value.trim();
  const password = document.getElementById("login-password").value;
  try {
    const data = await apiFetch("/login", {
      method: "POST",
      body: JSON.stringify({ usuario, password }),
    });
    token = data.resultados.access_token;
    rolActual = data.resultados.rol;
    usuarioActual = data.resultados.usuario;
    sessionStorage.setItem("anova_token", token);
    sessionStorage.setItem("anova_rol", rolActual);
    sessionStorage.setItem("anova_usuario", usuarioActual);
    actualizarEstadoSesion();
    mostrarAlerta(data.mensaje, "exito");
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
});

document.getElementById("btn-logout").addEventListener("click", () => {
  token = "";
  rolActual = "";
  usuarioActual = "";
  sessionStorage.clear();
  actualizarEstadoSesion();
  mostrarAlerta("Sesion cerrada", "exito");
});

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("activa"));
    btn.classList.add("activa");
    const destino = btn.dataset.tab;
    document.querySelectorAll(".panel").forEach((p) => p.classList.add("oculto"));
    document.getElementById(`panel-${destino}`).classList.remove("oculto");
    if (destino === "historial") cargarHistorial();
    if (destino === "admin") cargarUsuarios();
  });
});

function parsearGruposUnoFactor(texto) {
  const grupos = {};
  const lineas = texto.split("\n").map(l => l.trim()).filter(Boolean);
  for (const linea of lineas) {
    const partes = linea.split(":");
    if (partes.length !== 2) throw new Error(`Formato invalido en linea: "${linea}". Use Grupo: 1, 2, 3`);
    const nombre = partes[0].trim();
    const nums = partes[1].split(",").map(v => Number(v.trim()));
    if (!nombre || nums.length === 0 || nums.some(n => Number.isNaN(n))) {
      throw new Error(`Valores numericos invalidos en "${linea}"`);
    }
    grupos[nombre] = nums;
  }
  return grupos;
}

document.getElementById("form-uno-factor").addEventListener("submit", async (e) => {
  e.preventDefault();
  ocultarAlerta();
  try {
    const grupos = parsearGruposUnoFactor(document.getElementById("uf-grupos").value);
    const alfa = Number(document.getElementById("uf-alfa").value);
    const data = await apiFetch("/anova/uno-factor", {
      method: "POST",
      body: JSON.stringify({ grupos, alfa }),
    });
    renderizarResultadoVisual(data.resultados);
    mostrarAlerta(data.mensaje, "exito");
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
});

function parsearDosFactores(texto) {
  const observaciones = [];
  const lineas = texto.split("\n").map(l => l.trim()).filter(Boolean);
  for (const linea of lineas) {
    const partes = linea.split(",").map(p => p.trim());
    if (partes.length !== 3) throw new Error(`Formato invalido en: "${linea}". Use FactorA, FactorB, Valor`);
    const valor = Number(partes[2]);
    if (!partes[0] || !partes[1] || Number.isNaN(valor)) {
      throw new Error(`Datos invalidos en: "${linea}"`);
    }
    observaciones.push({ factor_a: partes[0], factor_b: partes[1], valor });
  }
  return observaciones;
}

document.getElementById("form-dos-factores").addEventListener("submit", async (e) => {
  e.preventDefault();
  ocultarAlerta();
  try {
    const observaciones = parsearDosFactores(document.getElementById("df-obs").value);
    const alfa = Number(document.getElementById("df-alfa").value);
    const data = await apiFetch("/anova/dos-factores", {
      method: "POST",
      body: JSON.stringify({ observaciones, alfa }),
    });
    renderizarResultadoVisual(data.resultados);
    mostrarAlerta(data.mensaje, "exito");
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
});

async function cargarHistorial() {
  try {
    const data = await apiFetch("/historial");
    const cont = document.getElementById("lista-historial");
    const registros = data.resultados.registros || [];
    if (!registros.length) {
      cont.innerHTML = "<p class='ayuda'>No hay analisis registrados todavia.</p>";
      return;
    }
    cont.innerHTML = registros.map(r => `
      <div class="item-historial">
        <div>
          <strong>#${r.id} - ${r.tipo_anova}</strong>
          <div class="ayuda">Usuario: ${r.nombre_usuario} | Fecha: ${r.creado_en}</div>
          <div class="ayuda">${(r.resultados_json && r.resultados_json.conclusion) || ""}</div>
        </div>
        <button class="btn btn-peligro" onclick="borrarHistorial(${r.id})">Eliminar</button>
      </div>
    `).join("");
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
}

async function borrarHistorial(id) {
  try {
    const data = await apiFetch(`/historial/${id}`, { method: "DELETE" });
    mostrarAlerta(data.mensaje, "exito");
    cargarHistorial();
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
}

document.getElementById("btn-refrescar-historial").addEventListener("click", cargarHistorial);

async function cargarUsuarios() {
  if (rolActual !== "admin") return;
  try {
    const data = await apiFetch("/usuarios");
    const cont = document.getElementById("lista-usuarios");
    const usuarios = data.resultados.usuarios || [];
    cont.innerHTML = usuarios.map(u => `
      <div class="item-historial">
        <div><strong>${u.nombre_usuario}</strong> <span class="ayuda">(rol: ${u.rol}, id: ${u.id})</span></div>
      </div>
    `).join("");
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
}

document.getElementById("form-crear-usuario").addEventListener("submit", async (e) => {
  e.preventDefault();
  ocultarAlerta();
  try {
    const nombre_usuario = document.getElementById("nuevo-usuario").value.trim();
    const password = document.getElementById("nuevo-password").value;
    const rol = document.getElementById("nuevo-rol").value;
    const data = await apiFetch("/usuarios", {
      method: "POST",
      body: JSON.stringify({ nombre_usuario, password, rol }),
    });
    mostrarAlerta(data.mensaje, "exito");
    document.getElementById("form-crear-usuario").reset();
    cargarUsuarios();
  } catch (err) {
    mostrarAlerta(err.message, "error");
  }
});

actualizarEstadoSesion();
