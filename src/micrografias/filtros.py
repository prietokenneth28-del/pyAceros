"""
Explorador de micrografías de aceros.

Uso:  python src/micrografias/filtros.py

Las imágenes se leen de data/micrografias_aceros/ (o de la carpeta indicada en
la variable de entorno MICROGRAFIAS_DIR). Cada subcarpeta se trata como una
base de datos (ej. "Cambrige"). Los nombres de archivo siguen el formato:

    IM-0001-<composicion>-<tratamiento>-<ataque>-<microscopio>-<escala>.jpg

Los metadatos adicionales se leen de cualquier CSV con columna "archivo"
(ej. metadatos_micrografias.csv, registro_uhcsdb.csv), tanto dentro de la
carpeta de la base de datos como en data/micrografias_aceros/.

El botón "Panel estadístico" genera panel_estadistico.html con gráficos
interactivos del resumen de las imágenes (ver panel_estadistico.py).
"""
from __future__ import annotations

import csv
import os
import re
import sys
import tkinter as tk
from dataclasses import dataclass, field
from datetime import datetime
from functools import cached_property
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from PIL import Image, ImageTk
except ImportError:
    print("Falta Pillow. Instálalo con:  pip install pillow")
    sys.exit(1)

def ruta_larga(p: Path) -> Path:
    """En Windows, las rutas de más de 260 caracteres solo se abren con el prefijo \\\\?\\ ."""
    s = str(p.resolve())
    if sys.platform == "win32" and not s.startswith("\\\\?\\"):
        s = "\\\\?\\UNC\\" + s[2:] if s.startswith("\\\\") else "\\\\?\\" + s
    return Path(s)


def ruta_corta(p: Path) -> str:
    """Ruta sin el prefijo \\\\?\\ (para mostrar o pasar a otros programas)."""
    s = str(p)
    if s.startswith("\\\\?\\UNC\\"):
        return "\\\\" + s[8:]
    return s[4:] if s.startswith("\\\\?\\") else s


RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
BASE_DIR = ruta_larga(Path(os.getenv("MICROGRAFIAS_DIR") or RAIZ_PROYECTO / "data" / "micrografias_aceros"))
EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
TODAS = "(Todas)"

# --------------------------------------------------------------------------
# Clasificación
# --------------------------------------------------------------------------
MICROSCOPIOS_EXACTOS = {
    "sem_se": "SEM - electrones secundarios (SE)",
    "sem_bse": "SEM - electrones retrodispersados (BSE)",
    "sem": "SEM - Electrónico de barrido",
    "tem": "TEM - Electrónico de transmisión",
    "afm": "AFM - Fuerza atómica",
}
MICROSCOPIOS = {
    "mo_reflejada": "Óptico - luz reflejada",
    "mo_transmitida": "Óptico - luz transmitida",
    "optical_microscopy_nomarski": "Óptico - Nomarski (DIC)",
    "scanning_electron": "SEM - Electrónico de barrido",
    "transmission_electron": "TEM - Electrónico de transmisión",
    "atomic_force": "AFM - Fuerza atómica",
}

# (categoría, palabras clave buscadas en el texto del tratamiento)
CATEGORIAS_TRATAMIENTO = [
    ("Normalizado", ["normalis", "normaliz"]),
    ("Temple", ["quench"]),
    ("Revenido", ["temper"]),
    ("Recocido", ["anneal", "furnace_cooled"]),
    ("Esferoidizado", ["spheroid"]),
    ("Austenizado / solubilizado", ["austenit", "solution_treated"]),
    ("Transformación isotérmica", ["isothermal"]),
    ("Cementación / termoquímico", ["carburis", "carburiz", "case_harden", "chromitis"]),
    ("Descarburado", ["decarburis", "decarburiz"]),
    ("Enfriamiento lento", ["slow_cool", "slowly_cooled"]),
    ("Enfriamiento rápido", ["rapidly_cooled", "fast_cool"]),
    ("Trabajado / deformado", ["hot_worked", "rolled", "drawn", "deformed", "forg"]),
    ("Fundición (as-cast)", ["cast"]),
]
# Códigos abreviados (ej. UHCSDB: "970C_24H_WQ"); se comparan como palabra completa
CODIGOS_TRATAMIENTO = {
    "q": "Temple",                  # quenched
    "wq": "Temple",                 # water quenched
    "fc": "Enfriamiento lento",     # furnace cooled
    "ar": "Enfriamiento al aire",   # air cooled (UHCSDB)
}
SIN_INFO = "Sin información (NA)"
OTRO = "Otro"

# Microconstituyentes (columna microconstituyente_principal de los CSV)
MICROCONSTITUYENTES = {
    "spheroidite": "Esferoidita", "pearlite": "Perlita", "martensite": "Martensita",
    "network": "Red de cementita", "widmanstatten": "Widmanstätten", "ferrite": "Ferrita",
    "bainite": "Bainita", "austenite": "Austenita", "cementite": "Cementita",
}
SIN_DATO = "Sin dato"

ETIQUETAS_METADATOS = {
    "numero_IM": "Número IM", "micrograph_id_uhcsdb": "ID UHCSDB", "micrografia_doitpoms": "ID DoITPoMS",
    "composicion": "Composición", "descripcion": "Descripción", "tratamiento_termico": "Tratamiento térmico",
    "etiqueta_original": "Etiqueta original", "ataque_quimico": "Ataque químico", "microscopio": "Microscopio",
    "magnificacion": "Magnificación", "barra_escala": "Barra de escala", "barra_escala_px": "Barra de escala (px)",
    "microconstituyente_principal": "Microconstituyente principal", "muestra": "Muestra", "norma": "Norma",
    "autor": "Autor", "organizacion": "Organización", "licencia": "Licencia", "cita": "Cita",
    "url_ficha": "URL ficha", "url_registro": "URL registro", "estado": "Estado de descarga",
}

# Técnica general (agrupa las variantes de cada microscopio)
TECNICAS = [("Óptico", "Óptico"), ("SEM", "SEM"), ("TEM", "TEM"), ("AFM", "AFM")]

# Elementos que hacen que un acero se considere aleado
ELEMENTOS_ALEANTES = {"Cr", "Ni", "Mo", "V", "W", "Ti", "Nb", "Ta", "Co", "Cu", "B", "Al"}
CARBONO_TEXTO = {"very_low": 0.01, "low": 0.1, "medium": 0.4, "high": 0.8}


def categorias_tratamiento(texto: str) -> list[str]:
    t = texto.lower()
    if t in ("na", ""):
        return [SIN_INFO]
    cats = [c for c, claves in CATEGORIAS_TRATAMIENTO if any(k in t for k in claves)]
    # "decarburised" contiene "carburis": no es cementación
    if "Descarburado" in cats and "Cementación / termoquímico" in cats \
            and not re.search(r"(?<!de)carburi", t):
        cats.remove("Cementación / termoquímico")
    tokens = re.split(r"[_\s-]+", t)
    for tok in tokens:
        cat = CODIGOS_TRATAMIENTO.get(tok)
        if cat and cat not in cats:
            cats.append(cat)
    # "650_1H" tras otro tratamiento = segunda permanencia a 650 °C (revenido)
    if re.search(r"\d+c_\d+[hm]_\d{3}_\d+[hm]", t) and "Revenido" not in cats:
        cats.append("Revenido")
    return cats or [OTRO]


def nombre_microscopio(texto: str) -> str:
    t = texto.lower()
    if t in MICROSCOPIOS_EXACTOS:
        return MICROSCOPIOS_EXACTOS[t]
    for clave, nombre in MICROSCOPIOS.items():
        if clave in t:
            return nombre
    return texto.replace("_", " ")


def tecnica_microscopio(nombre: str) -> str:
    for prefijo, tecnica in TECNICAS:
        if nombre.startswith(prefijo):
            return tecnica
    return "Otra"


def nombre_microconstituyente(texto: str) -> str:
    if not texto or not texto.strip():
        return SIN_DATO
    partes = [p.strip().lower() for p in texto.split("+")]
    return " + ".join(MICROCONSTITUYENTES.get(p, p.capitalize()) for p in partes)


def elementos_composicion(composicion: str) -> dict[str, float]:
    tokens = composicion.split("_")
    elementos = {}
    for i, tok in enumerate(tokens[:-1]):
        if re.fullmatch(r"[A-Z][a-z]?", tok) and re.fullmatch(r"\d+(\.\d+)?", tokens[i + 1]):
            elementos[tok] = float(tokens[i + 1])
    return elementos


def carbono_acero(composicion: str) -> float | None:
    """% C en peso. Para 'low', 'medium', etc. devuelve un valor aproximado."""
    carbono = elementos_composicion(composicion).get("C")
    if carbono is None:
        m = re.search(r"C_(very_low|low|medium|high)", composicion)
        carbono = CARBONO_TEXTO[m.group(1)] if m else None
    return carbono


def escala_en_um(escala: str) -> float | None:
    m = re.match(r"([\d.]+)\s*(µm|um|nm|mm)", escala)
    if not m:
        return None
    try:
        valor = float(m.group(1))
    except ValueError:
        return None
    return valor * {"µm": 1, "um": 1, "nm": 0.001, "mm": 1000}[m.group(2)]


def familia_acero(composicion: str) -> str:
    """Clasifica por contenido de carbono y presencia de aleantes."""
    elementos = elementos_composicion(composicion)
    carbono = carbono_acero(composicion)

    aleado = (
        any(e in ELEMENTOS_ALEANTES for e in elementos)
        or elementos.get("Mn", 0) > 1.65
        or elementos.get("Si", 0) > 0.6
        or "alloy" in composicion.lower()
    )

    if carbono is None:
        nivel = "C desconocido"
    elif carbono < 0.3:
        nivel = "bajo C (<0.3%)"
    elif carbono <= 0.6:
        nivel = "medio C (0.3-0.6%)"
    elif carbono <= 1.0:
        nivel = "alto C (0.6-1.0%)"
    elif carbono <= 2.14:
        nivel = "ultra alto C (1.0-2.14%)"
    else:
        nivel = "fundición (>2.14% C)"
    return f"{'Aleado' if aleado else 'Al carbono'} - {nivel}"


# --------------------------------------------------------------------------
# Lectura de imágenes
# --------------------------------------------------------------------------
@dataclass
class Micrografia:
    ruta: Path
    carpeta: str
    id: str
    acero: str
    tratamiento: str
    ataque: str
    microscopio_raw: str
    escala: str
    metadatos: dict = field(default_factory=dict)

    # cached_property: se calculan una sola vez (los filtros los consultan miles de veces)
    @cached_property
    def microscopio(self) -> str:
        return nombre_microscopio(self.microscopio_raw)

    @cached_property
    def tecnica(self) -> str:
        return tecnica_microscopio(self.microscopio)

    @cached_property
    def categorias(self) -> list[str]:
        return categorias_tratamiento(self.tratamiento)

    @cached_property
    def familia(self) -> str:
        return familia_acero(self.acero)

    @cached_property
    def carbono(self) -> float | None:
        return carbono_acero(self.acero)

    @cached_property
    def escala_um(self) -> float | None:
        return escala_en_um(self.escala)

    @cached_property
    def microconstituyente(self) -> str:
        return nombre_microconstituyente(self.metadatos.get("microconstituyente_principal", ""))

    @cached_property
    def fecha(self) -> str:
        """Fecha en que el archivo llegó a la carpeta (fecha de modificación)."""
        try:
            return datetime.fromtimestamp(self.ruta.stat().st_mtime).strftime("%Y-%m-%d")
        except OSError:
            return ""

    @cached_property
    def busqueda(self) -> str:
        extra = " ".join(str(v) for v in self.metadatos.values())
        return f"{self.ruta.name} {self.microconstituyente} {extra}".lower().replace("_", " ")


def legible(texto: str) -> str:
    return texto.replace("_", " ")


def parsear_nombre(ruta: Path, carpeta: str) -> Micrografia:
    partes = ruta.stem.split("-")
    if len(partes) >= 7:
        # Si hubiera guiones de más, se asumen dentro del tratamiento
        id_ = f"{partes[0]}-{partes[1]}"
        acero = partes[2]
        escala = partes[-1]
        microscopio = partes[-2]
        ataque = partes[-3]
        tratamiento = "-".join(partes[3:-3])
    else:
        id_, acero, tratamiento, ataque, microscopio, escala = (
            ruta.stem, "Desconocido", "NA", "NA", "Desconocido", "")
    escala = escala.replace("_um", " µm").replace("_nm", " nm").replace("_mm", " mm")
    return Micrografia(ruta, carpeta, id_, acero, tratamiento, ataque, microscopio, escala)


def leer_csv_metadatos(archivo: Path) -> dict[str, dict]:
    """Lee un CSV de metadatos. Solo sirve si tiene la columna 'archivo'."""
    try:
        with archivo.open(encoding="utf-8-sig", newline="") as f:
            lector = csv.DictReader(f)
            if not lector.fieldnames or "archivo" not in lector.fieldnames:
                return {}
            return {fila["archivo"].strip(): fila for fila in lector if fila.get("archivo")}
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        print(f"Aviso: no se pudo leer {ruta_corta(archivo)}: {e}")
        return {}


def leer_metadatos(carpeta: Path, extra: dict[str, dict] | None = None) -> dict[str, dict]:
    """
    Junta los metadatos de todos los CSV de la carpeta con columna 'archivo'
    (ej. metadatos_micrografias.csv, registro_uhcsdb.csv). 'extra' son los
    CSV de la carpeta principal; los de la propia carpeta tienen prioridad.
    """
    meta: dict[str, dict] = {}
    for nombre, fila in (extra or {}).items():
        meta[nombre] = dict(fila)
    for archivo in sorted(carpeta.glob("*.csv")):
        for nombre, fila in leer_csv_metadatos(archivo).items():
            meta.setdefault(nombre, {}).update({k: v for k, v in fila.items() if k and v})
    return meta


def metadatos_raiz(base: Path) -> dict[str, dict]:
    meta: dict[str, dict] = {}
    for archivo in sorted(base.glob("*.csv")):
        meta.update(leer_csv_metadatos(archivo))
    return meta


def cargar_carpeta(carpeta: Path, extra: dict[str, dict] | None = None) -> list[Micrografia]:
    meta = leer_metadatos(carpeta, extra)
    imagenes = []
    with os.scandir(carpeta) as it:
        entradas = sorted((e for e in it if e.is_file()), key=lambda e: e.name)
    for e in entradas:
        p = carpeta / e.name
        if p.suffix.lower() in EXTENSIONES:
            m = parsear_nombre(p, carpeta.name)
            m.metadatos = meta.get(p.name, {})
            imagenes.append(m)
    return imagenes


def cargar_todo(base: Path) -> tuple[list[str], list[Micrografia]]:
    carpetas = sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith((".", "__")))
    extra = metadatos_raiz(base)
    imagenes = [m for c in carpetas for m in cargar_carpeta(c, extra)]
    return [c.name for c in carpetas], imagenes


def abrir_imagen(ruta: Path) -> Image.Image:
    """Abre la imagen y la pasa a un modo que Tk y LANCZOS soporten (TIFF 16 bits, paletas...)."""
    img = Image.open(ruta)
    if img.mode in ("I;16", "I;16B", "I;16L", "I"):
        img = img.convert("I").point(lambda v: v / 256).convert("L")
    elif img.mode not in ("L", "RGB", "RGBA"):
        img = img.convert("RGBA" if "transparency" in img.info or img.mode in ("LA", "PA") else "RGB")
    return img


# --------------------------------------------------------------------------
# Visor de imagen con zoom
# --------------------------------------------------------------------------
class Visor(tk.Toplevel):
    def __init__(self, master, micro: Micrografia):
        super().__init__(master)
        self.title(micro.ruta.name)
        self.geometry("1000x750")
        self.original = abrir_imagen(micro.ruta)
        self.zoom = None
        self.tk_img = None

        barra = ttk.Frame(self)
        barra.pack(fill="x")
        ttk.Button(barra, text="Ajustar", command=self.ajustar).pack(side="left", padx=2, pady=2)
        ttk.Button(barra, text="100 %", command=lambda: self.set_zoom(1.0)).pack(side="left", padx=2)
        ttk.Button(barra, text="+", width=3, command=lambda: self.set_zoom(self.zoom * 1.25)).pack(side="left")
        ttk.Button(barra, text="-", width=3, command=lambda: self.set_zoom(self.zoom / 1.25)).pack(side="left")
        self.lbl_zoom = ttk.Label(barra)
        self.lbl_zoom.pack(side="left", padx=8)
        ttk.Label(barra, text=f"{micro.acero} | {legible(micro.tratamiento)} | "
                              f"{micro.microscopio} | {micro.escala}").pack(side="left", padx=8)

        self.canvas = tk.Canvas(self, bg="#202020", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<MouseWheel>", self._rueda)
        self.canvas.bind("<ButtonPress-1>", lambda e: self.canvas.scan_mark(e.x, e.y))
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        self.after(50, self.ajustar)

    def ajustar(self):
        w = max(self.canvas.winfo_width(), 100)
        h = max(self.canvas.winfo_height(), 100)
        self.set_zoom(min(w / self.original.width, h / self.original.height))

    def set_zoom(self, z: float):
        self.zoom = max(0.05, min(z, 8.0))
        tam = (max(1, int(self.original.width * self.zoom)), max(1, int(self.original.height * self.zoom)))
        self.tk_img = ImageTk.PhotoImage(self.original.resize(tam, Image.LANCZOS))
        self.canvas.delete("all")
        cx = max(self.canvas.winfo_width(), tam[0]) // 2
        cy = max(self.canvas.winfo_height(), tam[1]) // 2
        self.canvas.create_image(cx, cy, image=self.tk_img)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.lbl_zoom.configure(text=f"Zoom: {self.zoom * 100:.0f} %")

    def _rueda(self, e):
        self.set_zoom(self.zoom * (1.15 if e.delta > 0 else 1 / 1.15))


# --------------------------------------------------------------------------
# Aplicación principal
# --------------------------------------------------------------------------
class App(tk.Tk):
    COLUMNAS = [("id", "ID", 80), ("acero", "Tipo de acero", 200), ("trat", "Tratamiento", 260),
                ("micro", "Microscopio", 190), ("escala", "Escala", 70), ("carpeta", "Base de datos", 100)]

    def __init__(self, base: Path):
        super().__init__()
        self.title("Micrografías de aceros - Filtros")
        self.geometry("1400x800")
        self.base = base
        self.imagenes: list[Micrografia] = []
        self.filtradas: list[Micrografia] = []
        self.preview_img = None

        self._construir_ui()
        self.cargar_carpetas()

    # ---------------- UI ----------------
    def _construir_ui(self):
        filtros = ttk.LabelFrame(self, text="Filtros")
        filtros.pack(fill="x", padx=8, pady=6)

        self.vars = {}
        campos = [("carpeta", "Base de datos"), ("familia", "Familia de acero"),
                  ("acero", "Tipo de acero"), ("categoria", "Tratamiento (categoría)"),
                  ("tratamiento", "Tratamiento (exacto)"), ("micro", "Microscopio"),
                  ("constituyente", "Microconstituyente")]
        self.combos = {}
        for i, (clave, texto) in enumerate(campos):
            fila, col = divmod(i, 3)
            ttk.Label(filtros, text=texto + ":").grid(row=fila, column=col * 2, sticky="e", padx=4, pady=3)
            var = tk.StringVar(value=TODAS)
            cb = ttk.Combobox(filtros, textvariable=var, state="readonly", width=42)
            cb.grid(row=fila, column=col * 2 + 1, sticky="we", padx=4, pady=3)
            cb.bind("<<ComboboxSelected>>", self._on_filtro)
            self.vars[clave], self.combos[clave] = var, cb

        ttk.Label(filtros, text="Buscar texto:").grid(row=2, column=2, sticky="e", padx=4, pady=3)
        self.var_buscar = tk.StringVar()
        self.var_buscar.trace_add("write", lambda *_: self.aplicar_filtros())
        ttk.Entry(filtros, textvariable=self.var_buscar).grid(row=2, column=3, columnspan=3, sticky="we", padx=4)
        botones = ttk.Frame(filtros)
        botones.grid(row=3, column=0, columnspan=6, sticky="e", pady=(2, 4))
        ttk.Button(botones, text="Panel estadístico", command=self.panel_estadistico).pack(side="left", padx=3)
        ttk.Button(botones, text="Limpiar filtros", command=self.limpiar).pack(side="left", padx=3)
        ttk.Button(botones, text="Recargar carpetas", command=self.cargar_carpetas).pack(side="left", padx=3)
        ttk.Button(botones, text="Exportar lista (CSV)", command=self.exportar).pack(side="left", padx=3)
        for c in (1, 3, 5):
            filtros.columnconfigure(c, weight=1)

        cuerpo = ttk.PanedWindow(self, orient="horizontal")
        cuerpo.pack(fill="both", expand=True, padx=8, pady=(0, 4))

        izq = ttk.Frame(cuerpo)
        self.tree = ttk.Treeview(izq, columns=[c[0] for c in self.COLUMNAS], show="headings", selectmode="browse")
        for clave, texto, ancho in self.COLUMNAS:
            self.tree.heading(clave, text=texto, command=lambda c=clave: self.ordenar(c))
            self.tree.column(clave, width=ancho, anchor="w")
        sb = ttk.Scrollbar(izq, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self.abrir_visor())
        self.tree.bind("<Return>", lambda e: self.abrir_visor())
        cuerpo.add(izq, weight=3)

        der = ttk.Frame(cuerpo)
        self.lbl_preview = ttk.Label(der, anchor="center", text="Selecciona una imagen")
        self.lbl_preview.pack(fill="both", expand=True)
        acciones = ttk.Frame(der)
        acciones.pack(fill="x", pady=4)
        ttk.Button(acciones, text="Abrir en visor (zoom)", command=self.abrir_visor).pack(side="left", padx=3)
        ttk.Button(acciones, text="Abrir con programa del sistema", command=self.abrir_sistema).pack(side="left", padx=3)
        ttk.Button(acciones, text="Mostrar en carpeta", command=self.mostrar_carpeta).pack(side="left", padx=3)
        info = ttk.Frame(der)
        info.pack(fill="x")
        self.txt_info = tk.Text(info, height=14, wrap="word", state="disabled", font=("Segoe UI", 9))
        sb_info = ttk.Scrollbar(info, orient="vertical", command=self.txt_info.yview)
        self.txt_info.configure(yscrollcommand=sb_info.set)
        self.txt_info.pack(side="left", fill="x", expand=True)
        sb_info.pack(side="right", fill="y")
        cuerpo.add(der, weight=2)

        self.var_estado = tk.StringVar()
        ttk.Label(self, textvariable=self.var_estado, relief="sunken", anchor="w").pack(fill="x", side="bottom")

    # ---------------- Datos ----------------
    def cargar_carpetas(self):
        carpetas, self.imagenes = cargar_todo(self.base)
        self.combos["carpeta"]["values"] = [TODAS] + carpetas
        if self.vars["carpeta"].get() not in self.combos["carpeta"]["values"]:
            self.vars["carpeta"].set(TODAS)
        self.aplicar_filtros()

    EXTRACTORES = {
        "carpeta": lambda m: [m.carpeta],
        "familia": lambda m: [m.familia],
        "acero": lambda m: [m.acero],
        "categoria": lambda m: m.categorias,
        "tratamiento": lambda m: [legible(m.tratamiento)],
        "micro": lambda m: [m.microscopio],
        "constituyente": lambda m: [m.microconstituyente],
    }

    def _cumple(self, m: Micrografia, sel: dict[str, str], palabras: list[str],
                excluir: str | None = None) -> bool:
        for clave, valor in sel.items():
            if clave != excluir and valor != TODAS and valor not in self.EXTRACTORES[clave](m):
                return False
        return all(p in m.busqueda for p in palabras)

    def _actualizar_opciones(self, sel: dict[str, str], palabras: list[str]):
        """Cada lista solo muestra valores que existen con los demás filtros aplicados."""
        for clave, extraer in self.EXTRACTORES.items():
            if clave == "carpeta":
                continue
            conteo: dict[str, int] = {}
            for m in self.imagenes:
                if self._cumple(m, sel, palabras, excluir=clave):
                    for valor in extraer(m):
                        conteo[valor] = conteo.get(valor, 0) + 1
            self.combos[clave]["values"] = [TODAS] + sorted(conteo, key=str.lower)
            if sel[clave] not in conteo and sel[clave] != TODAS:
                self.vars[clave].set(TODAS)
                sel[clave] = TODAS

    def _on_filtro(self, _evento=None):
        self.aplicar_filtros()

    def aplicar_filtros(self):
        sel = {k: var.get() for k, var in self.vars.items()}
        palabras = self.var_buscar.get().lower().split()
        self._actualizar_opciones(sel, palabras)
        self.filtradas = [m for m in self.imagenes if self._cumple(m, sel, palabras)]
        self.tree.delete(*self.tree.get_children())
        for i, m in enumerate(self.filtradas):
            self.tree.insert("", "end", iid=str(i), values=(
                m.id, legible(m.acero), legible(m.tratamiento), m.microscopio, m.escala, m.carpeta))
        self.var_estado.set(f"{len(self.filtradas)} de {len(self.imagenes)} imágenes  |  "
                            f"Doble clic o Enter para abrir  |  Carpeta base: {ruta_corta(self.base)}")

    def limpiar(self):
        for clave, var in self.vars.items():
            var.set(TODAS)
        self.var_buscar.set("")
        self.aplicar_filtros()

    def ordenar(self, columna: str):
        claves = {"id": lambda m: m.id, "acero": lambda m: m.acero, "trat": lambda m: m.tratamiento,
                  "micro": lambda m: m.microscopio, "escala": lambda m: m.escala, "carpeta": lambda m: m.carpeta}
        invertir = getattr(self, "_orden", None) == columna
        self._orden = None if invertir else columna
        self.filtradas.sort(key=claves[columna], reverse=invertir)
        self.tree.delete(*self.tree.get_children())
        for i, m in enumerate(self.filtradas):
            self.tree.insert("", "end", iid=str(i), values=(
                m.id, legible(m.acero), legible(m.tratamiento), m.microscopio, m.escala, m.carpeta))

    def exportar(self):
        if not self.filtradas:
            messagebox.showinfo("Exportar", "No hay imágenes en la lista.")
            return
        destino = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="seleccion_micrografias.csv",
                                               filetypes=[("CSV", "*.csv")])
        if not destino:
            return
        with open(destino, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "base_datos", "tipo_acero", "familia", "tratamiento", "categorias_tratamiento",
                        "ataque", "microscopio", "microconstituyente", "escala", "ruta"])
            for m in self.filtradas:
                w.writerow([m.id, m.carpeta, m.acero, m.familia, legible(m.tratamiento), "; ".join(m.categorias),
                            legible(m.ataque), m.microscopio, m.microconstituyente, m.escala, ruta_corta(m.ruta)])
        messagebox.showinfo("Exportar", f"Se exportaron {len(self.filtradas)} filas a:\n{destino}")

    # ---------------- Selección y apertura ----------------
    def seleccionada(self) -> Micrografia | None:
        sel = self.tree.selection()
        return self.filtradas[int(sel[0])] if sel else None

    def _on_select(self, _evento=None):
        m = self.seleccionada()
        if not m:
            return
        try:
            img = abrir_imagen(m.ruta)
            img.thumbnail((520, 420))
            self.preview_img = ImageTk.PhotoImage(img)
            self.lbl_preview.configure(image=self.preview_img, text="")
        except OSError as e:
            self.lbl_preview.configure(image="", text=f"No se pudo abrir la imagen:\n{e}")

        lineas = [f"Archivo: {m.ruta.name}", f"Tipo de acero: {legible(m.acero)}  ({m.familia})",
                  f"Tratamiento: {legible(m.tratamiento)}", f"Categorías: {', '.join(m.categorias)}",
                  f"Ataque químico: {legible(m.ataque)}", f"Microscopio: {m.microscopio}",
                  f"Escala: {m.escala}", f"Microconstituyente: {m.microconstituyente}"]
        if m.metadatos:
            lineas.append("\n--- Metadatos del registro (CSV) ---")
            for clave, valor in m.metadatos.items():
                if clave and clave != "archivo" and valor and str(valor).strip():
                    lineas.append(f"{ETIQUETAS_METADATOS.get(clave, clave.replace('_', ' ').capitalize())}: {valor}")
        else:
            lineas.append("\n(Sin registro en los CSV de metadatos)")
        self.txt_info.configure(state="normal")
        self.txt_info.delete("1.0", "end")
        self.txt_info.insert("1.0", "\n".join(lineas))
        self.txt_info.configure(state="disabled")

    def panel_estadistico(self):
        import webbrowser
        import panel_estadistico
        try:
            destino = panel_estadistico.generar_panel(self.imagenes, self.base)
        except Exception as e:  # noqa: BLE001 - se informa al usuario
            messagebox.showerror("Panel estadístico", f"No se pudo generar el panel:\n{e}")
            return
        webbrowser.open(Path(ruta_corta(destino)).as_uri())
        self.var_estado.set(f"Panel generado: {ruta_corta(destino)}")

    def abrir_visor(self):
        m = self.seleccionada()
        if m:
            try:
                Visor(self, m)
            except OSError as e:
                messagebox.showerror("Error", f"No se pudo abrir la imagen:\n{e}")

    def abrir_sistema(self):
        m = self.seleccionada()
        if not m:
            return
        if sys.platform != "win32":
            os.system(f'xdg-open "{m.ruta}"')
            return
        for ruta in (ruta_corta(m.ruta), str(m.ruta)):
            try:
                os.startfile(ruta)
                return
            except OSError:
                continue
        messagebox.showerror("Error", "Windows no pudo abrir la imagen con el programa predeterminado.\n"
                                      "Usa 'Abrir en visor (zoom)'.")

    def mostrar_carpeta(self):
        m = self.seleccionada()
        if m and sys.platform == "win32":
            import subprocess
            subprocess.run(["explorer", "/select,", ruta_corta(m.ruta)])


if __name__ == "__main__":
    App(BASE_DIR).mainloop()
