"""Hablar con el cliente de LoL: encontrarlo (puerto y clave del proceso) y la clase LCU que lo consulta. Solo lectura salvo lo que pidan runas, hechizos y objetos. Sin Tk."""
import base64, json, os, re, ssl, subprocess, sys, time
import urllib.parse, urllib.request, urllib.error
import nucleo


CTX = ssl.create_default_context()
CTX.check_hostname, CTX.verify_mode = False, ssl.CERT_NONE   # solo para 127.0.0.1: el cliente de LoL usa un certificado propio


# ---------- Cliente (LCU) ----------
def quiet():
    """Opciones para lanzar PowerShell sin que Windows enseñe una ventana azul (parpadeaba cada pocos segundos sin el cliente abierto)."""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return {"creationflags": 0x08000000, "startupinfo": si, "stdin": subprocess.DEVNULL}  # CREATE_NO_WINDOW


_PS_NEXT = 0.0  # el plan B (PowerShell) es lento: no se repite más de una vez cada 20 s


_PS_WAIT = 20


def find_client(conf, skip=()):
    """(puerto, clave) del cliente o None. `skip`: conexiones que ya no respondieron (archivo viejo): se salta a las demás y al plan B."""
    global _PS_NEXT
    paths = [os.path.join(conf["lol_path"], "lockfile")] if conf["lol_path"] else []
    paths += [rf"{d}:\Riot Games\League of Legends\lockfile" for d in "CDEFG"]
    for p in paths:
        if os.path.exists(p):
            try:
                _, _, port, pw, _ = open(p).read().split(":")
                if (int(port), pw) not in skip:
                    return int(port), pw
            except Exception:
                nucleo.diag("Leer el archivo de conexión del cliente: " + type(sys.exc_info()[1]).__name__)
    if time.time() < _PS_NEXT:
        return None
    global _PS_WAIT
    _PS_NEXT = time.time() + _PS_WAIT
    _PS_WAIT = min(40, _PS_WAIT * 2)   # con LoL cerrado todo el día no se lanza PowerShell cada 20 s; el tope es bajo para no perder la selección al abrirlo
    try:  # plan B: leer los argumentos del proceso (por si LoL está instalado en otra carpeta)
        cmd = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command",
             "(Get-CimInstance Win32_Process -Filter \"name='LeagueClientUx.exe'\").CommandLine"],
            text=True, timeout=10, **quiet())
        port = re.search(r"--app-port=(\d+)", cmd)
        pw = re.search(r"--remoting-auth-token=([\w-]+)", cmd)
        if port and pw:
            _PS_WAIT = 20
            _PS_NEXT = time.time() + 20
            return int(port.group(1)), pw.group(1)
    except Exception:
        nucleo.diag("Buscar el cliente por su proceso: " + type(sys.exc_info()[1]).__name__)
    return None


class LCU:
    def __init__(self, port, pw):
        self.base = f"https://127.0.0.1:{port}"
        self.auth = "Basic " + base64.b64encode(f"riot:{pw}".encode()).decode()

    def get(self, path, timeout=5):
        req = urllib.request.Request(self.base + path, headers={"Authorization": self.auth})
        try:
            with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            return None

    def escribir(self, metodo, ruta, cuerpo=None):
        return escribir(self, metodo, ruta, cuerpo)

    def get_bytes(self, path, timeout=10):
        """Archivo binario del cliente (por ejemplo un icono de mejora)."""
        req = urllib.request.Request(self.base + path, headers={"Authorization": self.auth})
        try:
            with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError:
            return None


# ---- ÚNICO punto por el que LOL-E escribe en el cliente de LoL ----
# Reglas del proyecto, comprobadas aquí y por una prueba: nunca se borra nada (ni páginas de runas), nunca se juega por el usuario (no se acepta, elige ni banea)
# y la demostración no escribe nunca. Solo se puede escribir en lo que el usuario pide con un botón: conjuntos de objetos, páginas de runas y hechizos.
import re

SOLO_LECTURA = False   # la demostración lo pone a True: con datos inventados no se escribe nada en tu cliente
ESCRITURAS_PERMITIDAS = {
    "PUT": (r"/lol-item-sets/v1/item-sets/\d+/sets", r"/lol-perks/v1/pages/\d+", r"/lol-perks/v1/currentpage"),
    "POST": (r"/lol-perks/v1/pages",),
    "PATCH": (r"/lol-champ-select/v1/session/my-selection",),
}


CLAVES_SELECCION = {"spell1Id", "spell2Id"}   # lo único que se escribe en `my-selection`: nunca el campeón (LOL-E no elige por ti)


def escribir(lcu, metodo, ruta, cuerpo=None):
    """PUT/POST/PATCH al cliente, solo en las rutas de ESCRITURAS_PERMITIDAS; cualquier otra cosa (incluido DELETE) lanza PermissionError. Bloquea: desde un hilo."""
    metodo = str(metodo).upper()
    if SOLO_LECTURA:
        raise PermissionError("La demostración no escribe en tu cliente")
    if not any(re.fullmatch(p, ruta) for p in ESCRITURAS_PERMITIDAS.get(metodo, ())):
        raise PermissionError(f"LOL-E no escribe en el cliente: {metodo} {ruta}")
    if metodo == "PATCH" and (not isinstance(cuerpo, dict) or not set(cuerpo) <= CLAVES_SELECCION):   # esa ruta también aceptaría championId: aquí solo hechizos
        raise PermissionError(f"LOL-E solo cambia hechizos en la selección, no {sorted(cuerpo) if isinstance(cuerpo, dict) else cuerpo}")
    data = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(lcu.base + ruta, data=data, method=metodo,
                                 headers={"Authorization": lcu.auth, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, context=CTX, timeout=10) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def ps_quote(s):
    """Texto dentro de comillas simples de PowerShell (una ruta con apóstrofo rompía la descarga)."""
    return str(s).replace("'", "''")
