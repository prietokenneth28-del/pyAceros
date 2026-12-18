# pyAceros

Herramientas para recopilar, organizar y explorar micrografías metalográficas de aceros
(trabajo de grado, Universidad Distrital Francisco José de Caldas).

## Estructura

```
pyAceros/
├── data/
│   └── micrografias_aceros/          # Bases de imágenes (las imágenes NO se suben a git)
│       ├── Cambrige/                 # DoITPoMS, Univ. de Cambridge  -> metadatos_micrografias.csv
│       ├── UHCSDB (NISTCarnegie Mellon)/  # UltraHigh Carbon Steel DB -> registro_uhcsdb.csv
│       └── Aachen-Heerlen/           # Aachen-Heerlen annotated steel -> CSV de anotaciones + enlace.txt
├── src/
│   ├── extract_data/                 # Scripts de descarga de cada base de datos
│   │   ├── cambrige.py
│   │   └── descargar_micrografias_uhcsdb.py
│   ├── micrografias/                 # Explorador de imágenes y panel estadístico
│   │   ├── filtros.py
│   │   └── panel_estadistico.py
│   ├── drive/                        # Conexión con Google Drive
│   └── database/                     # Modelos y conexión a PostgreSQL
├── .env.example                      # Plantilla de variables de entorno
└── requirements.txt
```

## Instalación

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # y completar los valores
```

## Imágenes

Las imágenes no están en el repositorio: solo sus metadatos (`.csv`). Para reconstruir
`data/micrografias_aceros/` en otro equipo:

```bash
python src/extract_data/cambrige.py --numeracion secuencial
python src/extract_data/descargar_micrografias_uhcsdb.py
```

Aachen-Heerlen se descarga manualmente desde el enlace en `data/micrografias_aceros/Aachen-Heerlen/enlace.txt`.

Nombre de cada imagen:

```
IM-0001-[COMPOSICION]-[TRATAMIENTO TERMICO]-[ATAQUE QUIMICO]-[MICROSCOPIO]-[BARRA DE ESCALA].jpg
```

## Explorador de micrografías

```bash
python src/micrografias/filtros.py
```

Filtra por base de datos, tipo y familia de acero, tratamiento térmico, microscopio y
microconstituyente; muestra vista previa, visor con zoom y los metadatos de los CSV.
Cada subcarpeta de `data/micrografias_aceros/` se trata como una base de datos, y
cualquier `.csv` con columna `archivo` se usa como metadatos.

## Panel estadístico

```bash
python src/micrografias/panel_estadistico.py
```

(o el botón **Panel estadístico** del explorador). Genera
`data/micrografias_aceros/panel_estadistico.html` con gráficos interactivos; el HTML
es un archivo generado y no se sube al repositorio.

## Fuentes de datos

- DoITPoMS Micrograph Library, University of Cambridge — CC BY-NC-SA 4.0
- UHCSDB: DeCost, Hecht, Francis, Webler, Picard, Holm. *Integr. Mater. Manuf. Innov.* 6, 197–205 (2017). doi:10.1007/s40192-017-0097-0 — CC BY 3.0 US
- Aachen-Heerlen Annotated Steel Microstructure Dataset (Scientific Data / figshare)
