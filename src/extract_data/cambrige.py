#!/usr/bin/env python3
"""
Descarga las micrografías de aceros (composiciones de la letra "F") de la
DoITPoMS Micrograph Library (Universidad de Cambridge) y las nombra así:

    IM-####-[COMPOSICION]-[TRATAMIENTO TERMICO]-[ATAQUE QUIMICO]-[MICROSCOPIO]-[BARRA DE ESCALA].jpg

Uso:
    pip install requests beautifulsoup4
    python descargar_micrografias_aceros.py                     # solo aceros (C < 2 %), carpeta ./micrografias_aceros
    python descargar_micrografias_aceros.py --incluir-fundiciones  # toda la letra F (aceros + fundiciones)
    python descargar_micrografias_aceros.py --numeracion secuencial  # IM-0001, IM-0002... en vez del nº DoITPoMS
    python descargar_micrografias_aceros.py --solo-listar          # no descarga imágenes, solo genera el CSV

Las imágenes tienen licencia CC BY-NC-SA 4.0: el CSV que se genera guarda el
autor y la organización de cada una para que puedas citarlas.
"""

import argparse
import csv
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

BASE = "https://www.doitpoms.ac.uk/miclib/"
URL_COMPOSICIONES = BASE + "compositions.php"
URL_REGISTRO = BASE + "full_record.php?id={}"
URL_VISOR = BASE + "micrograph.php?id={}"
URL_IMAGEN = "https://www.doitpoms.ac.uk/assets/miclib/micrographs/large/{:06d}.jpg"

HEADERS = {"User-Agent": "Mozilla/5.0 (descarga academica de micrografias; uso educativo)"}

# Abreviaturas para el tipo de microscopio (lo que no esté aquí se deja tal cual, limpio)
MICROSCOPIOS = {
    "reflected light microscopy": "MO_reflejada",
    "transmitted light microscopy": "MO_transmitida",
    "polarised light microscopy": "MO_polarizada",
    "polarized light microscopy": "MO_polarizada",
    "scanning electron microscopy": "SEM",
    "transmission electron microscopy": "TEM",
    "scanning transmission electron microscopy": "STEM",
}

# Más de ~2 % C ya es fundición, no acero
LIMITE_CARBONO_ACERO = 2.0
PALABRAS_FUNDICION = ("cast iron", "iron)", "silal", "ni-hard")

# Carpeta de imágenes del proyecto: <raíz>/data/micrografias_aceros
DIR_DATOS = Path(__file__).resolve().parents[2] / "data" / "micrografias_aceros"

# ---------------------------------------------------------------- utilidades
def obtener(sesion, url, pausa, intentos=3):
    for i in range(intentos):
        try:
            r = sesion.get(url, timeout=30)
            r.raise_for_status()
            r.encoding = "utf-8"  # el sitio es UTF-8; sin esto "º" salía como "Aº"
            time.sleep(pausa)
            return r
        except requests.RequestException as e:
            if i == intentos - 1:
                raise
            print(f"   reintentando ({e})")
            time.sleep(3 * (i + 1))


def limpiar(texto, max_len=60):
    """Convierte un campo en algo válido para un nombre de archivo (Windows/Mac/Linux)."""
    if not texto or not texto.strip():
        return "NA"
    t = texto.strip()
    t = t.replace("μ", "u").replace("µ", "u")
    t = re.sub(r"[°º˚]", "", t)                     # grados (°C -> C)
    t = re.sub(r"(?<![\w.])[-−–](?=\d)", "neg", t)  # -196 C -> neg196C (el guion es separador)
    t = re.sub(r"\(\s*wt\s*%\s*\)", "", t, flags=re.I)  # quita "(wt%)"
    t = t.replace("%", "pct")
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[<>:\"/\\|?*\n\r\t]", " ", t)  # caracteres prohibidos
    t = t.replace(",", " ").replace("-", " ")  # el guion se reserva como separador
    t = re.sub(r"[^A-Za-z0-9._ +]", "", t)
    t = re.sub(r"\s+", "_", t.strip()).strip("._")
    return (t[:max_len].rstrip("._") or "NA")


def ruta_larga(p: Path) -> str:
    """En Windows, el prefijo \\\\?\\ evita el límite de 260 caracteres en rutas
    (pasa mucho dentro de OneDrive, cuyas carpetas ya tienen rutas largas)."""
    ruta = str(p.resolve())
    if os.name == "nt" and not ruta.startswith("\\\\?\\"):
        ruta = "\\\\?\\UNC\\" + ruta[2:] if ruta.startswith("\\\\") else "\\\\?\\" + ruta
    return ruta


def es_acero(nombre):
    n = nombre.lower()
    if any(p in n for p in PALABRAS_FUNDICION):
        return False
    m = re.search(r"\bC\s+(\d+(?:\.\d+)?)", nombre)
    if m:
        return float(m.group(1)) < LIMITE_CARBONO_ACERO
    return True  # "Fe, C low", "Forging steel", "Fe, Mn 1, S 0.02"...


# ------------------------------------------------------------------ scraping
def composiciones_letra(sesion, letra, pausa):
    sopa = BeautifulSoup(obtener(sesion, URL_COMPOSICIONES, pausa).text, "html.parser")
    resultado = []
    for a in sopa.select('a[href*="compositions.php?id="]'):
        h3 = a.find_previous("h3")
        if h3 is None or h3.get_text(strip=True).upper() != letra.upper():
            continue
        cid = int(re.search(r"id=(\d+)", a["href"]).group(1))
        texto_li = a.find_parent("li").get_text(" ", strip=True) if a.find_parent("li") else ""
        cuenta = re.search(r"\[(\d+)\]", texto_li)
        resultado.append({
            "id": cid,
            "nombre": a.get_text("", strip=True),
            "n": int(cuenta.group(1)) if cuenta else None,
        })
    return resultado


def micrografias_de_composicion(sesion, cid, pausa):
    html = obtener(sesion, f"{URL_COMPOSICIONES}?id={cid}", pausa).text
    ids = re.findall(r"full_record\.php\?id=(\d+)", html)
    return sorted(set(int(i) for i in ids))


def registro_completo(sesion, mid, pausa):
    sopa = BeautifulSoup(obtener(sesion, URL_REGISTRO.format(mid), pausa).text, "html.parser")
    campos = {}
    for dt in sopa.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        campos[dt.get_text(" ", strip=True)] = dd.get_text(" ", strip=True) if dd else ""
    return campos


def url_imagen(sesion, mid, pausa):
    """Usa la ruta estándar; si no existe, la busca en la página del visor."""
    url = URL_IMAGEN.format(mid)
    try:
        if sesion.head(url, timeout=30).status_code == 200:
            return url
    except requests.RequestException:
        pass
    sopa = BeautifulSoup(obtener(sesion, URL_VISOR.format(mid), pausa).text, "html.parser")
    a = sopa.select_one('a[href*="/micrographs/"]')
    return urljoin(URL_VISOR.format(mid), a["href"]) if a else None


# ---------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default=str(DIR_DATOS / "Cambrige"), help="carpeta de destino")
    ap.add_argument("--letra", default="F", help="letra del índice de composiciones (por defecto F)")
    ap.add_argument("--incluir-fundiciones", action="store_true", help="no filtrar fundiciones (C >= 2 %%)")
    ap.add_argument("--numeracion", choices=["doitpoms", "secuencial"], default="doitpoms",
                    help="IM-#### con el nº de micrografía de DoITPoMS (por defecto) o 0001, 0002...")
    ap.add_argument("--pausa", type=float, default=1.0, help="segundos entre peticiones (sé amable con el servidor)")
    ap.add_argument("--solo-listar", action="store_true", help="genera el CSV sin descargar imágenes")
    args = ap.parse_args()

    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    sesion = requests.Session()
    sesion.headers.update(HEADERS)

    print(f"Leyendo índice de composiciones (letra {args.letra})...")
    comps = composiciones_letra(sesion, args.letra, args.pausa)
    if not args.incluir_fundiciones:
        descartadas = [c for c in comps if not es_acero(c["nombre"])]
        comps = [c for c in comps if es_acero(c["nombre"])]
        print(f"  {len(descartadas)} composiciones descartadas por ser fundiciones")
    total_esperado = sum(c["n"] or 0 for c in comps)
    print(f"  {len(comps)} composiciones, ~{total_esperado} micrografías\n")

    filas, vistos, contador = [], set(), 0
    for c in comps:
        print(f"[{c['nombre']}]")
        for mid in micrografias_de_composicion(sesion, c["id"], args.pausa):
            if mid in vistos:
                continue
            vistos.add(mid)
            contador += 1
            reg = registro_completo(sesion, mid, args.pausa)

            composicion = reg.get("Composition") or c["nombre"]
            proceso = reg.get("Processing", "")
            ataque = reg.get("Sample preparation", "")
            tecnica = reg.get("Technique", "")
            barra = reg.get("Length bar", "")
            micro = MICROSCOPIOS.get(tecnica.lower().strip(), None) or limpiar(tecnica, 30)

            numero = mid if args.numeracion == "doitpoms" else contador
            nombre = "-".join([
                f"IM-{numero:04d}",
                limpiar(composicion, 50),
                limpiar(proceso, 50),
                limpiar(ataque, 40),
                micro,
                limpiar(barra, 15),
            ]) + ".jpg"
            destino = salida / nombre

            estado = "listado"
            if not args.solo_listar:
                ruta = ruta_larga(destino)
                if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
                    estado = "ya existía"
                else:
                    url = url_imagen(sesion, mid, args.pausa)
                    if url:
                        with open(ruta, "wb") as f:
                            f.write(obtener(sesion, url, args.pausa).content)
                        estado = "descargada"
                    else:
                        estado = "SIN IMAGEN"
            print(f"   {estado:11s} {nombre}")

            filas.append({
                "archivo": nombre,
                "micrografia_doitpoms": mid,
                "composicion": composicion,
                "descripcion": reg.get("Brief description", ""),
                "tratamiento_termico": proceso,
                "ataque_quimico": ataque,
                "microscopio": tecnica,
                "barra_escala": barra,
                "norma": reg.get("Standard codes", ""),
                "autor": reg.get("Contributor", ""),
                "organizacion": reg.get("Organisation", ""),
                "licencia": reg.get("Licence for re-use", ""),
                "url_registro": URL_REGISTRO.format(mid),
                "estado": estado,
            })

    csv_path = salida / "metadatos_micrografias.csv"
    with open(ruta_larga(csv_path), "w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig: se abre bien en Excel
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()) if filas else ["archivo"])
        w.writeheader()
        w.writerows(filas)
    print(f"\nListo: {len(filas)} micrografías. Metadatos en {csv_path}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nInterrumpido. Vuelve a ejecutarlo y seguirá donde quedó (salta las ya descargadas).")