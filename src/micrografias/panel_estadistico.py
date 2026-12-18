"""
Panel estadístico de las micrografías.

Uso:
    python src/micrografias/panel_estadistico.py
        -> genera data/micrografias_aceros/panel_estadistico.html y lo abre
    (o desde filtros.py con el botón "Panel estadístico")

El HTML es autocontenido (incluye Plotly) y funciona sin internet. Los
gráficos se filtran entre sí: haz clic en una barra para filtrar por ese
valor; vuelve a hacer clic (o usa "Limpiar filtros") para quitarlo.
"""
from __future__ import annotations

import json
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

import plotly.offline

from filtros import BASE_DIR, Micrografia, cargar_todo, legible, ruta_corta

NOMBRE_SALIDA = "panel_estadistico.html"


def registros(imagenes: list[Micrografia]) -> list[dict]:
    return [{
        "id": m.id,
        "b": m.carpeta,
        "ac": legible(m.acero),
        "fa": m.familia,
        "te": m.tecnica,
        "mi": m.microscopio,
        "ca": m.categorias,
        "tr": legible(m.tratamiento),
        "mc": m.microconstituyente,
        "esc": m.escala,
        "eu": m.escala_um,
        "c": m.carbono,
        "f": m.fecha,
        "md": bool(m.metadatos),
    } for m in imagenes]


def generar_panel(imagenes: list[Micrografia], base: Path = BASE_DIR) -> Path:
    datos = json.dumps(registros(imagenes), ensure_ascii=False).replace("</", "<\\/")
    html = (PLANTILLA
            .replace("__PLOTLYJS__", plotly.offline.get_plotlyjs())
            .replace("__DATOS__", datos)
            .replace("__GENERADO__", datetime.now().strftime("%Y-%m-%d %H:%M")))
    destino = base / NOMBRE_SALIDA
    destino.write_text(html, encoding="utf-8")
    return destino


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Panel estadístico - Micrografías de aceros</title>
<script>__PLOTLYJS__</script>
<style>
:root {
  color-scheme: light;
  --page: #f9f9f9; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --border: rgba(11,11,11,0.10); --muted: #d9d9d9;
  --series-1: #257de0; --series-2: #f47230; --series-3: #00b894; --series-4: #f2a600;
  --series-5: #ee7fac; --series-6: #008a17; --series-7: #6a4ce2; --series-8: #ec4647;
  --seq-0: #cce3fd; --seq-1: #84b9f3; --seq-2: #338ced; --seq-3: #1b64be; --seq-4: #0e3d7e;
}
@media (prefers-color-scheme: dark) {
  :root {
    color-scheme: dark;
    --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10); --muted: #383838;
    --series-1: #338ced; --series-2: #e76624; --series-3: #00a888; --series-4: #d28e05;
    --series-5: #e24d8b; --series-6: #0aac23; --series-7: #9887ef; --series-8: #eb6263;
    --seq-0: #0e3d7e; --seq-1: #1757ac; --seq-2: #2370cd; --seq-3: #519ced; --seq-4: #b6d5f8;
  }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--text-primary);
       font-family: system-ui, -apple-system, "Segoe UI", sans-serif; font-size: 14px; }
header { padding: 20px 28px 8px; }
h1 { font-size: 20px; font-weight: 600; margin: 0 0 4px; }
.sub { color: var(--text-secondary); margin: 0; }
.filtros { position: sticky; top: 0; z-index: 5; background: var(--page); display: flex; flex-wrap: wrap;
           gap: 10px; align-items: end; padding: 10px 28px 12px; border-bottom: 1px solid var(--border); }
.filtros label { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--text-secondary); }
.filtros select { font: inherit; padding: 5px 8px; border-radius: 6px; border: 1px solid var(--axis);
                  background: var(--surface-1); color: var(--text-primary); max-width: 240px; }
.filtros button { font: inherit; padding: 6px 12px; border-radius: 6px; border: 1px solid var(--axis);
                  background: var(--surface-1); color: var(--text-primary); cursor: pointer; }
.filtros button:hover { background: var(--grid); }
#activos { color: var(--text-secondary); font-size: 12px; align-self: center; }
main { padding: 16px 28px 40px; }
.tiles { display: grid; grid-template-columns: 1.6fr repeat(5, 1fr); gap: 12px; margin-bottom: 16px; }
.tile { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; }
.tile .lab { color: var(--text-secondary); font-size: 12px; }
.tile .val { font-size: 26px; font-weight: 600; margin-top: 4px; }
.tile.hero .val { font-size: 48px; line-height: 1.1; }
.tile .det { color: var(--text-secondary); font-size: 12px; margin-top: 2px; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.card { background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px 8px; min-width: 0; }
.card.ancha { grid-column: 1 / -1; }
.card h2 { font-size: 15px; font-weight: 600; margin: 0; }
.card .nota { color: var(--text-secondary); font-size: 12px; margin: 2px 0 6px; }
details { margin: 4px 0 6px; font-size: 12px; color: var(--text-secondary); }
summary { cursor: pointer; }
table { border-collapse: collapse; width: 100%; margin-top: 6px; color: var(--text-primary); }
th, td { text-align: left; padding: 3px 8px; border-bottom: 1px solid var(--grid); }
td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
.tabla-scroll { max-height: 420px; overflow: auto; }
.vacio { color: var(--text-secondary); padding: 30px 0; text-align: center; }
@media (max-width: 1000px) { .grid { grid-template-columns: 1fr; } .tiles { grid-template-columns: repeat(2, 1fr); } }
</style>
</head>
<body>
<header>
  <h1>Panel estadístico de micrografías de aceros</h1>
  <p class="sub">Resumen de las imágenes en las carpetas de bases de datos · generado __GENERADO__ ·
     haz clic en una barra para filtrar todos los gráficos</p>
</header>
<div class="filtros" id="filtros"></div>
<main>
  <section class="tiles" id="tiles"></section>
  <section class="grid">
    <div class="card"><h2>Imágenes por base de datos</h2><p class="nota">Carpeta de origen</p><div id="g-base"></div><details><summary>Ver tabla</summary><div id="t-base"></div></details></div>
    <div class="card"><h2>Técnica de microscopía</h2><p class="nota">Óptico, SEM, TEM, AFM</p><div id="g-tecnica"></div><details><summary>Ver tabla</summary><div id="t-tecnica"></div></details></div>
    <div class="card"><h2>Tratamiento térmico</h2><p class="nota">Por categoría · una imagen puede tener varias (ej. temple + revenido)</p><div id="g-categoria"></div><details><summary>Ver tabla</summary><div id="t-categoria"></div></details></div>
    <div class="card"><h2>Familia de acero</h2><p class="nota">Contenido de carbono y presencia de aleantes</p><div id="g-familia"></div><details><summary>Ver tabla</summary><div id="t-familia"></div></details></div>
    <div class="card"><h2>Microconstituyente principal</h2><p class="nota">Según los CSV de metadatos</p><div id="g-constituyente"></div><details><summary>Ver tabla</summary><div id="t-constituyente"></div></details></div>
    <div class="card"><h2>Microscopio (detalle)</h2><p class="nota">Modo de observación</p><div id="g-microscopio"></div><details><summary>Ver tabla</summary><div id="t-microscopio"></div></details></div>
    <div class="card ancha"><h2>Tratamiento térmico × técnica de microscopía</h2><p class="nota">Número de imágenes en cada combinación</p><div id="g-cruce"></div><details><summary>Ver tabla</summary><div id="t-cruce"></div></details></div>
    <div class="card"><h2>Barra de escala</h2><p class="nota">Imágenes por tamaño de la barra de escala (indica el aumento)</p><div id="g-escala"></div><details><summary>Ver tabla</summary><div id="t-escala"></div></details></div>
    <div class="card"><h2>Contenido de carbono</h2><p class="nota">Imágenes por % C en peso (intervalos de 0.1 %)</p><div id="g-carbono"></div><details><summary>Ver tabla</summary><div id="t-carbono"></div></details></div>
    <div class="card ancha"><h2>Crecimiento de la base de imágenes</h2><p class="nota">Total acumulado según la fecha de cada archivo en la carpeta</p><div id="g-crecimiento"></div><details><summary>Ver tabla</summary><div id="t-crecimiento"></div></details></div>
    <div class="card ancha"><h2>Imágenes filtradas</h2><p class="nota" id="nota-tabla"></p><details><summary>Ver lista de imágenes</summary><div class="tabla-scroll" id="t-imagenes"></div></details></div>
  </section>
</main>
<script type="application/json" id="datos">__DATOS__</script>
<script>
const D = JSON.parse(document.getElementById("datos").textContent);
const DIMS = {
  base:          { label: "Base de datos",      get: r => [r.b] },
  tecnica:       { label: "Técnica",            get: r => [r.te] },
  categoria:     { label: "Tratamiento",        get: r => r.ca },
  familia:       { label: "Familia de acero",   get: r => [r.fa] },
  constituyente: { label: "Microconstituyente", get: r => [r.mc] },
  microscopio:   { label: "Microscopio",        get: r => [r.mi] },
};
const estado = Object.fromEntries(Object.keys(DIMS).map(k => [k, null]));
const BASES = [...new Set(D.map(r => r.b))].sort();   // color fijo por base de datos
const fmt = n => n.toLocaleString("es-CO");
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function pasa(r, excluir) {
  for (const [k, v] of Object.entries(estado)) {
    if (v !== null && k !== excluir && !DIMS[k].get(r).includes(v)) return false;
  }
  return true;
}
function contar(filas, get) {
  const c = new Map();
  for (const r of filas) for (const v of get(r)) c.set(v, (c.get(v) || 0) + 1);
  return c;
}

function tema() {
  return {
    paper_bgcolor: css("--surface-1"), plot_bgcolor: css("--surface-1"),
    font: { family: 'system-ui, -apple-system, "Segoe UI", sans-serif', size: 12, color: css("--text-secondary") },
    hoverlabel: { bgcolor: css("--surface-1"), bordercolor: css("--axis"),
                  font: { color: css("--text-primary"), size: 12 } },
  };
}
const CONFIG = { displaylogo: false, responsive: true,
                 modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"] };
function eje(extra) {
  return Object.assign({ gridcolor: css("--grid"), linecolor: css("--axis"), zerolinecolor: css("--axis"),
                         tickfont: { color: css("--text-secondary") }, automargin: true }, extra || {});
}

// ---------- Tabla de datos (vista accesible de cada gráfico) ----------
function tablaConteo(id, filas, cabeceras) {
  const el = document.getElementById(id);
  if (!filas.length) { el.innerHTML = '<p class="vacio">Sin datos</p>'; return; }
  el.innerHTML = "<table><thead><tr>" + cabeceras.map((h, i) => `<th class="${i ? "n" : ""}">${esc(h)}</th>`).join("") +
    "</tr></thead><tbody>" + filas.map(f => "<tr>" + f.map((v, i) =>
      `<td class="${i ? "n" : ""}">${esc(typeof v === "number" ? fmt(v) : v)}</td>`).join("") + "</tr>").join("") +
    "</tbody></table>";
}

// ---------- Barras horizontales ordenadas (filtro cruzado) ----------
function barras(dim) {
  const filas = D.filter(r => pasa(r, dim));
  const conteo = [...contar(filas, DIMS[dim].get)].sort((a, b) => a[1] - b[1]);  // mayor arriba
  const div = document.getElementById("g-" + dim);
  const total = filas.length || 1;
  if (!conteo.length) { Plotly.purge(div); div.innerHTML = '<p class="vacio">Sin datos con los filtros actuales</p>'; return; }
  div.innerHTML = "";
  const sel = estado[dim];
  const colores = conteo.map(([k]) => sel === null || sel === k ? css("--series-1") : css("--muted"));
  const alto = Math.max(150, conteo.length * 30 + 50);
  Plotly.react(div, [{
    type: "bar", orientation: "h", y: conteo.map(c => c[0]), x: conteo.map(c => c[1]),
    marker: { color: colores, cornerradius: 4 },
    text: conteo.map(c => fmt(c[1])), textposition: "outside", cliponaxis: false,
    textfont: { color: css("--text-primary"), size: 12 },
    customdata: conteo.map(c => 100 * c[1] / total),
    hovertemplate: "<b>%{y}</b><br>%{x:,} imágenes · %{customdata:.1f} %<br><i>clic para filtrar</i><extra></extra>",
  }], Object.assign(tema(), {
    height: alto, margin: { l: 10, r: 50, t: 6, b: 30 }, bargap: 0.38,
    xaxis: eje({ rangemode: "tozero", title: { text: "Imágenes", font: { size: 11 } } }),
    yaxis: eje({ gridcolor: "rgba(0,0,0,0)", ticksuffix: "  " }),
  }), CONFIG);
  if (!div._clic) {
    div.on("plotly_click", ev => {
      const v = ev.points[0].y;
      estado[dim] = estado[dim] === v ? null : v;
      render();
    });
    div._clic = true;
  }
  tablaConteo("t-" + dim, conteo.slice().reverse().map(([k, n]) => [k, n, (100 * n / total).toFixed(1) + " %"]),
              [DIMS[dim].label, "Imágenes", "%"]);
}

// ---------- Columnas simples (escala, carbono) ----------
function columnas(id, etiquetas, valores, tituloX, hoverX) {
  const div = document.getElementById("g-" + id);
  if (!valores.some(v => v > 0)) { Plotly.purge(div); div.innerHTML = '<p class="vacio">Sin datos con los filtros actuales</p>'; return; }
  div.innerHTML = "";
  Plotly.react(div, [{
    type: "bar", x: etiquetas, y: valores, marker: { color: css("--series-1"), cornerradius: 4 },
    hovertemplate: hoverX + " <b>%{x}</b><br>%{y:,} imágenes<extra></extra>",
  }], Object.assign(tema(), {
    height: 300, margin: { l: 10, r: 10, t: 10, b: 10 }, bargap: 0.3,
    xaxis: eje({ type: "category", title: { text: tituloX, font: { size: 11 } }, gridcolor: "rgba(0,0,0,0)" }),
    yaxis: eje({ rangemode: "tozero", title: { text: "Imágenes", font: { size: 11 } } }),
  }), CONFIG);
}

function escala(filas) {
  const c = new Map();
  for (const r of filas) if (r.eu !== null) {
    const k = r.eu;
    if (!c.has(k)) c.set(k, { lab: r.esc, n: 0 });
    c.get(k).n++;
  }
  const orden = [...c.entries()].sort((a, b) => a[0] - b[0]);
  columnas("escala", orden.map(e => e[1].lab), orden.map(e => e[1].n), "Barra de escala (de menor a mayor)", "Escala");
  tablaConteo("t-escala", orden.map(e => [e[1].lab, e[1].n]), ["Barra de escala", "Imágenes"]);
}

function carbono(filas) {
  const vals = filas.map(r => r.c).filter(v => v !== null);
  if (!vals.length) { columnas("carbono", [], [], "", ""); tablaConteo("t-carbono", [], []); return; }
  const max = Math.floor(Math.max(...vals) * 10);
  const n = new Array(max + 1).fill(0);
  for (const v of vals) n[Math.min(max, Math.floor(v * 10 + 1e-9))]++;
  const etiquetas = n.map((_, i) => `${(i / 10).toFixed(1)}–${((i + 1) / 10).toFixed(1)}`);
  columnas("carbono", etiquetas, n, "% C en peso", "Carbono");
  tablaConteo("t-carbono", etiquetas.map((e, i) => [e + " % C", n[i]]).filter(f => f[1] > 0), ["Intervalo", "Imágenes"]);
}

// ---------- Mapa de calor tratamiento × técnica ----------
function cruce(filas) {
  const div = document.getElementById("g-cruce");
  const cats = [...contar(filas, r => r.ca)].sort((a, b) => b[1] - a[1]).map(c => c[0]);
  const tecs = [...contar(filas, r => [r.te])].sort((a, b) => b[1] - a[1]).map(c => c[0]);
  if (!cats.length) { Plotly.purge(div); div.innerHTML = '<p class="vacio">Sin datos con los filtros actuales</p>'; tablaConteo("t-cruce", [], []); return; }
  div.innerHTML = "";
  const z = cats.map(cat => tecs.map(t => filas.filter(r => r.te === t && r.ca.includes(cat)).length));
  const zMostrar = z.map(f => f.map(v => v || null));   // 0 = celda vacía (superficie)
  Plotly.react(div, [{
    type: "heatmap", x: tecs, y: cats, z: zMostrar, xgap: 2, ygap: 2,
    colorscale: [[0, css("--seq-0")], [0.25, css("--seq-1")], [0.5, css("--seq-2")], [0.75, css("--seq-3")], [1, css("--seq-4")]],
    colorbar: { title: { text: "Imágenes", side: "right", font: { size: 11 } }, thickness: 10, outlinewidth: 0,
                tickfont: { color: css("--text-secondary") } },
    hovertemplate: "<b>%{y}</b> · %{x}<br>%{z:,} imágenes<extra></extra>", hoverongaps: false,
  }], Object.assign(tema(), {
    height: Math.max(220, cats.length * 28 + 70), margin: { l: 10, r: 10, t: 10, b: 30 },
    xaxis: eje({ side: "bottom", gridcolor: "rgba(0,0,0,0)" }),
    yaxis: eje({ autorange: "reversed", gridcolor: "rgba(0,0,0,0)", ticksuffix: "  " }),
  }), CONFIG);
  tablaConteo("t-cruce", cats.map((c, i) => [c, ...z[i]]), ["Tratamiento", ...tecs]);
}

// ---------- Crecimiento acumulado por base ----------
function rangoFechas(fechas) {
  // al menos 7 días visibles y medio día de margen, para que el eje muestre días y no horas
  const dia = 86400000, ini = Date.parse(fechas[0]), fin = Date.parse(fechas[fechas.length - 1]);
  const extra = Math.max(0, 7 * dia - (fin - ini)) / 2 + dia / 2;
  const iso = t => new Date(t).toISOString().slice(0, 10);
  return [iso(ini - extra), iso(fin + extra)];
}
function crecimiento(filas) {
  const div = document.getElementById("g-crecimiento");
  const fechas = [...new Set(filas.map(r => r.f).filter(Boolean))].sort();
  if (!fechas.length) { Plotly.purge(div); div.innerHTML = '<p class="vacio">Sin datos con los filtros actuales</p>'; tablaConteo("t-crecimiento", [], []); return; }
  div.innerHTML = "";
  const bases = BASES.filter(b => filas.some(r => r.b === b));
  const series = bases.map(b => {
    let acc = 0;
    return fechas.map(f => (acc += filas.filter(r => r.b === b && r.f === f).length));
  });
  const trazas = bases.map((b, i) => ({
    type: "scatter", mode: fechas.length > 1 ? "lines+markers" : "markers", name: b, x: fechas, y: series[i],
    line: { width: 2, shape: "hv", color: css("--series-" + (BASES.indexOf(b) % 8 + 1)) },
    marker: { size: 8, color: css("--series-" + (BASES.indexOf(b) % 8 + 1)), line: { width: 2, color: css("--surface-1") } },
    hovertemplate: "<b>" + esc(b) + "</b><br>%{x}<br>%{y:,} imágenes acumuladas<extra></extra>",
  }));
  Plotly.react(div, trazas, Object.assign(tema(), {
    height: 320, margin: { l: 10, r: 10, t: 10, b: 10 }, hovermode: "x unified", showlegend: true,
    legend: { orientation: "h", y: 1.12, font: { color: css("--text-primary") } },
    xaxis: eje({ type: "date", title: { text: "Fecha del archivo", font: { size: 11 } },
                 tickformat: "%d %b %Y", hoverformat: "%Y-%m-%d", range: rangoFechas(fechas) }),
    yaxis: eje({ rangemode: "tozero", title: { text: "Imágenes acumuladas", font: { size: 11 } } }),
  }), CONFIG);
  tablaConteo("t-crecimiento", fechas.map((f, j) => [f, ...series.map(s => s[j])]), ["Fecha", ...bases]);
}

// ---------- Indicadores ----------
function tiles(filas) {
  const unicos = get => new Set(filas.map(get)).size;
  const conMeta = filas.filter(r => r.md).length;
  const constit = filas.filter(r => r.mc !== "Sin dato").length;
  const pct = n => filas.length ? (Math.floor(1000 * n / filas.length) / 10).toLocaleString("es-CO") + " %" : "–";
  const t = [
    ["hero", "Imágenes", fmt(filas.length), filas.length === D.length ? "en todas las bases" : `de ${fmt(D.length)} en total`],
    ["", "Bases de datos", fmt(unicos(r => r.b)), ""],
    ["", "Composiciones de acero", fmt(unicos(r => r.ac)), ""],
    ["", "Tratamientos distintos", fmt(unicos(r => r.tr)), "texto exacto del nombre"],
    ["", "Con metadatos (CSV)", pct(conMeta), fmt(conMeta) + " imágenes"],
    ["", "Con microconstituyente", pct(constit), fmt(constit) + " imágenes"],
  ];
  document.getElementById("tiles").innerHTML = t.map(([c, lab, val, det]) =>
    `<div class="tile ${c}"><div class="lab">${lab}</div><div class="val">${val}</div><div class="det">${det}</div></div>`).join("");
}

function listaImagenes(filas) {
  document.getElementById("nota-tabla").textContent = `${fmt(filas.length)} imágenes con los filtros actuales`;
  const el = document.getElementById("t-imagenes");
  el.innerHTML = "<table><thead><tr><th>ID</th><th>Base</th><th>Acero</th><th>Tratamiento</th><th>Microscopio</th><th>Microconstituyente</th><th>Escala</th></tr></thead><tbody>" +
    filas.map(r => `<tr><td>${esc(r.id)}</td><td>${esc(r.b)}</td><td>${esc(r.ac)}</td><td>${esc(r.tr)}</td><td>${esc(r.mi)}</td><td>${esc(r.mc)}</td><td>${esc(r.esc)}</td></tr>`).join("") +
    "</tbody></table>";
}

// ---------- Barra de filtros ----------
function construirFiltros() {
  const cont = document.getElementById("filtros");
  cont.innerHTML = Object.entries(DIMS).map(([k, d]) => {
    const vals = [...contar(D, d.get).keys()].sort((a, b) => a.localeCompare(b, "es"));
    return `<label>${d.label}<select data-dim="${k}"><option value="">(Todas)</option>` +
      vals.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join("") + "</select></label>";
  }).join("") + '<button id="limpiar">Limpiar filtros</button><span id="activos"></span>';
  cont.querySelectorAll("select").forEach(s => s.addEventListener("change", () => {
    estado[s.dataset.dim] = s.value || null; render();
  }));
  document.getElementById("limpiar").addEventListener("click", () => {
    for (const k in estado) estado[k] = null; render();
  });
}

function render() {
  document.querySelectorAll("#filtros select").forEach(s => { s.value = estado[s.dataset.dim] ?? ""; });
  const n = Object.values(estado).filter(v => v !== null).length;
  document.getElementById("activos").textContent = n ? `${n} filtro${n > 1 ? "s" : ""} activo${n > 1 ? "s" : ""}` : "";
  const filas = D.filter(r => pasa(r));
  tiles(filas);
  Object.keys(DIMS).forEach(barras);
  cruce(filas); escala(filas); carbono(filas); crecimiento(filas); listaImagenes(filas);
}

construirFiltros();
render();
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
</script>
</body>
</html>
"""


if __name__ == "__main__":
    base = BASE_DIR
    _, imagenes = cargar_todo(base)
    if not imagenes:
        print("No se encontraron imágenes en las subcarpetas de", ruta_corta(base))
        sys.exit(1)
    destino = generar_panel(imagenes, base)
    print(f"Panel generado con {len(imagenes)} imágenes: {ruta_corta(destino)}")
    webbrowser.open(Path(ruta_corta(destino)).as_uri())
