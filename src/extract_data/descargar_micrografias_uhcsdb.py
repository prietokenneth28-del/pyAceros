#!/usr/bin/env python3
"""
Descarga las micrografías del UHCSDB (UltraHigh Carbon Steel micrograph DataBase,
Carnegie Mellon University) y las nombra igual que las de DoITPoMS:

    IM-####-[COMPOSICION]-[TRATAMIENTO TERMICO]-[ATAQUE QUIMICO]-[MICROSCOPIO]-[BARRA DE ESCALA].ext

La numeración CONTINÚA la que ya tienes: el script busca el IM-#### más alto en la
carpeta de salida (y en las carpetas que indiques con --continuar-desde) y sigue
desde el siguiente número.

De dónde sale cada dato
-----------------------
* Imágenes y metadatos por micrografía (tratamiento, detector, barra de escala):
  espejo en GitHub del dataset original de NIST (hdl.handle.net/11256/940, que ya no
  responde). Son las imágenes a resolución completa (645x522 px).
  Con --fuente web se bajan en cambio de materialscommons.org/uhcsdb, pero allí solo
  hay miniaturas de 323x261 px.
* Composición y ataque químico: no vienen por imagen; son iguales para todo el
  dataset y salen del artículo (DeCost et al., IMMI 2017, Tabla 1 y Sección 2):
  Fe, C 2.02, Si 0.65, Mn 0.72, Cr 3.86, Ni 1.45, Mo 0.33 (wt%), atacado con Nital 4-5 %,
  SEM Philips XL-30.

Uso:
    pip install requests            (y pillow si usas --formato png)
    python descargar_micrografias_uhcsdb.py --salida C:\\micrografias_aceros
    python descargar_micrografias_uhcsdb.py --salida C:\\uhcs --continuar-desde C:\\micrografias_aceros
    python descargar_micrografias_uhcsdb.py --inicio 200       # fija tú el primer número
    python descargar_micrografias_uhcsdb.py --solo-listar      # ver los nombres sin descargar

Licencia de los datos: CC BY 3.0 US. Cita:
  B. L. DeCost, M. D. Hecht, T. Francis, B. A. Webler, Y. N. Picard, E. A. Holm,
  UHCSDB: UltraHigh Carbon Steel Micrograph DataBase, Integrating Materials and
  Manufacturing Innovation 6, 197-205 (2017). doi:10.1007/s40192-017-0097-0
"""

import argparse
import csv
import io
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import requests

ESPEJO = "https://raw.githubusercontent.com/rydia001/UHCS_micrographs_mirror/main/"
URL_METADATOS = ESPEJO + "metadata.csv"
URL_IMAGEN_ESPEJO = ESPEJO + "micrographs/{path}"
URL_IMAGEN_WEB = "https://materialscommons.org/uhcsdb/static/micrographs/micrograph{id}.png"
URL_FICHA_WEB = "https://materialscommons.org/uhcsdb/micrograph/{id}"

COMPOSICION = "Fe, C 2.02, Si 0.65, Mn 0.72, Cr 3.86, Ni 1.45, Mo 0.33 (wt%)"
ATAQUE = "Nital 4-5%"
LICENCIA = "CC BY 3.0 US"
CITA = ("DeCost, Hecht, Francis, Webler, Picard, Holm. UHCSDB. Integr. Mater. Manuf. "
        "Innov. 6, 197-205 (2017). doi:10.1007/s40192-017-0097-0")

HEADERS = {"User-Agent": "Mozilla/5.0 (descarga academica de micrografias; uso educativo)"}
REGISTRO = "registro_uhcsdb.csv"  # recuerda qué número se le dio a cada micrografía

# Carpeta de imágenes del proyecto: <raíz>/data/micrografias_aceros
DIR_DATOS = Path(__file__).resolve().parents[2] / "data" / "micrografias_aceros"

# ---------------------------------------------------------------- utilidades
def obtener(sesion, url, pausa, intentos=3):
    for i in range(intentos):
        try:
            r = sesion.get(url, timeout=60)
            r.raise_for_status()
            time.sleep(pausa)
            return r
        except requests.RequestException as e:
            if i == intentos - 1:
                raise
            print(f"   reintentando ({e})")
            time.sleep(3 * (i + 1))


def limpiar(texto, max_len=60):
    """Igual que en el script de DoITPoMS, para que los nombres sean consistentes."""
    if not texto or not str(texto).strip():
        return "NA"
    t = str(texto).strip()
    t = t.replace("μ", "u").replace("µ", "u")
    t = re.sub(r"[°º˚]", "", t)
    t = re.sub(r"(?<![\w.])[-−–](?=\d)", "neg", t)
    t = re.sub(r"\(\s*wt\s*%\s*\)", "", t, flags=re.I)
    t = t.replace("%", "pct")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[<>:\"/\\|?*\n\r\t]", " ", t)
    t = t.replace(",", " ").replace("-", " ")
    t = re.sub(r"[^A-Za-z0-9._ +]", "", t)
    t = re.sub(r"\s+", "_", t.strip()).strip("._")
    return t[:max_len].rstrip("._") or "NA"


def ruta_larga(p: Path) -> str:
    """Evita el límite de 260 caracteres de Windows (OneDrive)."""
    ruta = str(p.resolve())
    if os.name == "nt" and not ruta.startswith("\\\\?\\"):
        ruta = "\\\\?\\UNC\\" + ruta[2:] if ruta.startswith("\\\\") else "\\\\?\\" + ruta
    return ruta


def numero_mas_alto(carpetas):
    patron = re.compile(r"^IM-(\d{4,})-")
    maximo = 0
    for c in carpetas:
        c = Path(c)
        if not c.is_dir():
            continue
        for nombre in os.listdir(ruta_larga(c)):
            m = patron.match(nombre)
            if m:
                maximo = max(maximo, int(m.group(1)))
    return maximo


def num(x):
    """'800.0' -> '800', '1.5' -> '1.5', '' -> ''"""
    try:
        f = float(x)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return ""


# ------------------------------------------------------------- campos nombre
def tratamiento(fila):
    temp = num(fila["anneal_temperature"])
    if not temp:
        return ""  # 363 imágenes no tienen recocido registrado -> NA
    partes = [temp + (fila["anneal_temp_unit"] or "C")]
    if num(fila["anneal_time"]):
        partes.append(num(fila["anneal_time"]) + fila["anneal_time_unit"])
    if fila["cool_method"]:
        partes.append(fila["cool_method"])  # Q, WQ, FC, AR, WC, WQ-2C, 650-1H (códigos del dataset)
    return " ".join(partes)


def microscopio(fila):
    det = (fila["detector"] or "").strip().upper()
    return f"SEM_{det}" if det else "SEM"


def barra(fila):
    valor = num(fila["micron_bar"])
    return f"{valor} {fila['micron_bar_units'] or 'um'}" if valor else ""


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default=str(DIR_DATOS / "UHCSDB (NISTCarnegie Mellon)"), help="carpeta de destino")
    ap.add_argument("--continuar-desde", nargs="*", default=[],
                    help="otras carpetas con imágenes IM-#### de las que seguir la numeración")
    ap.add_argument("--inicio", type=int, help="primer número a usar (ignora la búsqueda automática)")
    ap.add_argument("--fuente", choices=["github", "web"], default="github",
                    help="github = resolución completa (por defecto); web = miniaturas de materialscommons")
    ap.add_argument("--formato", choices=["original", "png"], default="original",
                    help="original = TIF/PNG tal cual; png = convierte todo a PNG (sin pérdida, requiere pillow)")
    ap.add_argument("--metadatos", help="ruta a un metadata.csv local, si ya lo tienes")
    ap.add_argument("--pausa", type=float, default=0.3, help="segundos entre descargas")
    ap.add_argument("--solo-listar", action="store_true", help="genera el CSV sin descargar imágenes")
    args = ap.parse_args()

    if args.formato == "png":
        try:
            from PIL import Image  # noqa: F401
        except ImportError:
            sys.exit("Para --formato png instala pillow:  pip install pillow")

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    sesion = requests.Session()
    sesion.headers.update(HEADERS)

    # 1) Metadatos
    if args.metadatos:
        texto = Path(args.metadatos).read_text(encoding="utf-8")
    else:
        print("Descargando metadatos del dataset...")
        texto = obtener(sesion, URL_METADATOS, 0).text
    filas = sorted(csv.DictReader(io.StringIO(texto)), key=lambda f: int(f["micrograph_id"]))
    print(f"  {len(filas)} micrografías en el dataset")

    # 2) Numeración: reusar la del registro si ya se ejecutó antes; si no, seguir la más alta
    registro_path = salida / REGISTRO
    asignados = {}
    if os.path.exists(ruta_larga(registro_path)):
        with open(ruta_larga(registro_path), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                asignados[r["micrograph_id_uhcsdb"]] = int(r["numero_IM"])
    if args.inicio:
        siguiente = args.inicio
    else:
        siguiente = max([numero_mas_alto([salida, *args.continuar_desde]), *asignados.values(), 0]) + 1
    nuevos = sum(1 for f in filas if f["micrograph_id"] not in asignados)
    if nuevos:
        print(f"  Numeración: las {nuevos} imágenes nuevas irán de IM-{siguiente:04d} a IM-{siguiente + nuevos - 1:04d}")
    if not asignados and siguiente == 1 and not args.inicio:
        print("  OJO: no encontré imágenes IM-#### previas. Si las tienes en otra carpeta, usa "
              "--continuar-desde <carpeta> o --inicio <número>.")
    print()

    # 3) Descarga
    salida_csv, conteo = [], {"descargada": 0, "ya existía": 0, "ERROR": 0}
    for f in filas:
        mid = f["micrograph_id"]
        if mid not in asignados:
            asignados[mid] = siguiente
            siguiente += 1
        numero = asignados[mid]

        if args.formato == "png" or args.fuente == "web":
            ext = ".png"
        else:
            ext = Path(f["path"]).suffix.lower() or ".tif"

        nombre = "-".join([
            f"IM-{numero:04d}",
            limpiar(COMPOSICION, 50),
            limpiar(tratamiento(f), 50),
            limpiar(ATAQUE, 40),
            microscopio(f),
            limpiar(barra(f), 15),
        ]) + ext
        ruta = ruta_larga(salida / nombre)

        estado = "listado"
        if not args.solo_listar:
            if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
                estado = "ya existía"
            else:
                try:
                    if args.fuente == "web":
                        datos = obtener(sesion, URL_IMAGEN_WEB.format(id=mid), args.pausa).content
                    else:
                        datos = obtener(sesion, URL_IMAGEN_ESPEJO.format(path=f["path"]), args.pausa).content
                    if args.formato == "png" and not f["path"].lower().endswith(".png") and args.fuente != "web":
                        from PIL import Image
                        buf = io.BytesIO()
                        Image.open(io.BytesIO(datos)).save(buf, format="PNG")
                        datos = buf.getvalue()
                    with open(ruta, "wb") as out:
                        out.write(datos)
                    estado = "descargada"
                except Exception as e:  # sigue con las demás
                    estado = "ERROR"
                    print(f"   ERROR en micrografía {mid}: {e}")
            conteo[estado] = conteo.get(estado, 0) + 1
        print(f"   {estado:11s} {nombre}")

        salida_csv.append({
            "archivo": nombre,
            "numero_IM": numero,
            "micrograph_id_uhcsdb": mid,
            "composicion": COMPOSICION,
            "tratamiento_termico": tratamiento(f),
            "etiqueta_original": f["label"],
            "ataque_quimico": ATAQUE,
            "microscopio": microscopio(f),
            "magnificacion": f["magnification"],
            "barra_escala": barra(f),
            "barra_escala_px": f["micron_bar_px"],
            "microconstituyente_principal": f["primary_microconstituent"],
            "muestra": f["sample_key"],
            "licencia": LICENCIA,
            "cita": CITA,
            "url_ficha": URL_FICHA_WEB.format(id=mid),
            "estado": estado,
        })

        # se guarda el registro sobre la marcha: si se corta, al reanudar no se renumera
        if estado != "listado":
            guardar(registro_path, salida_csv)

    guardar(registro_path, salida_csv)
    print(f"\nListo: {len(salida_csv)} micrografías "
          f"(descargadas {conteo['descargada']}, ya existían {conteo['ya existía']}, errores {conteo['ERROR']}).")
    print(f"Metadatos y numeración en {registro_path}")
    if conteo["ERROR"]:
        print("Vuelve a ejecutar el script para reintentar las que fallaron: conservan su número.")


def guardar(path, filas):
    with open(ruta_larga(path), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrumpido. Vuelve a ejecutarlo y seguirá donde quedó, con la misma numeración.")