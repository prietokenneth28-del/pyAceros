"""Navegador de Google Drive por consola.

Uso (desde la carpeta pyAceros):
    python -m drive.navegador

Comandos:
    ls                 lista el contenido de la carpeta actual
    cd <n|nombre>      entra a una carpeta (por número de la lista o nombre)
    cd ..              sube un nivel        cd /   vuelve a la raíz
    info <n|nombre>    muestra detalles de un archivo/carpeta
    buscar <texto>     busca por nombre dentro de la carpeta actual
    pwd                muestra la ruta actual
    ayuda              muestra esta ayuda
    salir              termina
"""
from __future__ import annotations

import shlex

from .conexion import carpeta_raiz_id, obtener_servicio

MIME_CARPETA = "application/vnd.google-apps.folder"
CAMPOS = "id, name, mimeType, size, modifiedTime, webViewLink"
COMUNES = {"supportsAllDrives": True, "includeItemsFromAllDrives": True}


def _tamano(bytes_: str | None) -> str:
    if not bytes_:
        return "-"
    n = float(bytes_)
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return f"{n:.1f} TB"


def _escapar(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("'", "\\'")


class Navegador:
    def __init__(self):
        self.svc = obtener_servicio()
        raiz = self.svc.files().get(
            fileId=carpeta_raiz_id(), fields="id, name", supportsAllDrives=True
        ).execute()
        self.pila = [(raiz["id"], raiz.get("name", "Mi unidad"))]
        self.items: list[dict] = []

    @property
    def actual(self) -> str:
        return self.pila[-1][0]

    def ruta(self) -> str:
        return "/" + "/".join(nombre for _, nombre in self.pila)

    def _listar(self, consulta: str) -> list[dict]:
        resultado, token = [], None
        while True:
            resp = self.svc.files().list(
                q=consulta,
                fields=f"nextPageToken, files({CAMPOS})",
                orderBy="folder, name",
                pageSize=1000,
                pageToken=token,
                **COMUNES,
            ).execute()
            resultado += resp.get("files", [])
            token = resp.get("nextPageToken")
            if not token:
                return resultado

    def _mostrar(self, items: list[dict]) -> None:
        self.items = items
        if not items:
            print("  (vacío)")
            return
        for i, f in enumerate(items, 1):
            es_carpeta = f["mimeType"] == MIME_CARPETA
            icono = "[DIR]" if es_carpeta else "     "
            fecha = f.get("modifiedTime", "")[:10]
            tam = "" if es_carpeta else _tamano(f.get("size"))
            print(f"  {i:>3}. {icono} {f['name']:<55} {fecha}  {tam:>9}")
        print(f"  {len(items)} elemento(s)")

    def _resolver(self, ref: str) -> dict | None:
        if ref.isdigit() and 1 <= int(ref) <= len(self.items):
            return self.items[int(ref) - 1]
        if not self.items:
            self.items = self._listar(f"'{self.actual}' in parents and trashed = false")
        coincide = [f for f in self.items if f["name"].lower() == ref.lower()]
        return coincide[0] if coincide else None

    # --- comandos ---
    def ls(self, *_):
        self._mostrar(self._listar(f"'{self.actual}' in parents and trashed = false"))

    def cd(self, *args):
        ref = " ".join(args).strip()
        if not ref or ref == "/":
            del self.pila[1:]
        elif ref == "..":
            if len(self.pila) > 1:
                self.pila.pop()
        else:
            f = self._resolver(ref)
            if not f:
                print(f"  No existe '{ref}' en esta carpeta (use 'ls').")
                return
            if f["mimeType"] != MIME_CARPETA:
                print(f"  '{f['name']}' no es una carpeta.")
                return
            self.pila.append((f["id"], f["name"]))
        self.items = []
        print(f"  {self.ruta()}")
        self.ls()

    def info(self, *args):
        f = self._resolver(" ".join(args).strip())
        if not f:
            print("  No encontrado.")
            return
        print(f"  Nombre:     {f['name']}")
        print(f"  ID:         {f['id']}")
        print(f"  Tipo:       {f['mimeType']}")
        print(f"  Tamaño:     {_tamano(f.get('size'))}")
        print(f"  Modificado: {f.get('modifiedTime', '-')}")
        print(f"  Enlace:     {f.get('webViewLink', '-')}")

    def buscar(self, *args):
        texto = " ".join(args).strip()
        if not texto:
            print("  Uso: buscar <texto>")
            return
        q = (f"'{self.actual}' in parents and trashed = false "
             f"and name contains '{_escapar(texto)}'")
        self._mostrar(self._listar(q))

    def pwd(self, *_):
        print(f"  {self.ruta()}")

    def ayuda(self, *_):
        print(__doc__)

    def ejecutar(self):
        print(f"Conectado a Google Drive. Raíz: {self.ruta()}  (escriba 'ayuda')")
        self.ls()
        comandos = {"ls": self.ls, "dir": self.ls, "cd": self.cd, "info": self.info,
                    "buscar": self.buscar, "pwd": self.pwd, "ayuda": self.ayuda,
                    "help": self.ayuda}
        while True:
            try:
                linea = input(f"\ndrive:{self.ruta()}> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not linea:
                continue
            if linea.lower() in ("salir", "exit", "q"):
                break
            try:
                partes = shlex.split(linea, posix=True)
            except ValueError:
                partes = linea.split()
            cmd, args = partes[0].lower(), partes[1:]
            if cmd == "cd..":
                cmd, args = "cd", [".."]
            accion = comandos.get(cmd)
            if not accion:
                print(f"  Comando desconocido: {cmd} (escriba 'ayuda')")
                continue
            try:
                accion(*args)
            except Exception as e:  # errores de red/API sin cerrar la sesión
                print(f"  Error: {e}")


def main():
    Navegador().ejecutar()


if __name__ == "__main__":
    main()
