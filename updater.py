"""Actualizaciones automáticas: comprueba un archivo de versión (latest.json), descarga el instalador, verifica su huella y lo lanza.

El archivo de versión lo publica quien reparte el programa (por ejemplo, en las «Releases» de un repositorio de GitHub).
Si `update_url` está vacío, no se comprueba nada. Por defecto la app se actualiza sola (al abrir y cada pocas horas, solo fuera de cola, selección y partida); con el ajuste
«Instalar las actualizaciones solas» desactivado, queda el botón «Actualizar».

latest.json:  {"version": "1.2.0", "url": "https://…/Instalar-LOL-E-1.2.0.exe", "sha256": "…", "notes": "…"}
"""
import hashlib, json, os, subprocess, tempfile, threading, urllib.error, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; LOL-E)"}


def vtuple(v):
    return tuple(int(x) for x in v.strip().lstrip("v").split(".") if x.isdigit())


HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


def safe_url(url):
    """Solo HTTPS y solo GitHub: el instalador se ejecuta sin preguntar, así que no vale cualquier dirección."""
    from urllib.parse import urlparse
    u = urlparse(url or "")
    host = (u.hostname or "").lower()
    if host == "github.com" and not u.path.lower().startswith(REPO_PATH.lower()):   # github.com es de todos: solo las publicaciones de este proyecto
        return False
    return u.scheme == "https" and any(host == h or host.endswith("." + h) for h in HOSTS)


REPO_PATH = "/adanprietobenegas/LOL-E/releases/"


class _Redirect(urllib.request.HTTPRedirectHandler):
    """Cada salto de una redirección vuelve a pasar por `safe_url`: sin esto, una dirección de GitHub podía llevar a cualquier servidor (o a http)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not safe_url(newurl):
            raise urllib.error.URLError(f"redirección no permitida: {newurl[:60]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_Redirect)


def _open(url, timeout):
    return _OPENER.open(urllib.request.Request(url, headers=UA), timeout=timeout)


def _cert_error(e):
    return "CERTIFICATE_VERIFY_FAILED" in str(e)


def _curl(url, out=None, timeout=120):
    """Plan B cuando Python no puede validar el certificado (le falta un emisor que Windows aún no ha descargado a su almacén):
    curl.exe de Windows valida con el sistema, que sí lo consigue. Sigue siendo HTTPS verificado, y el instalador se comprueba por su huella."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    cmd = [exe, "-fsSL", "--proto", "=https", "--proto-redir", "=https", "--max-time", str(timeout), "-A", UA["User-Agent"], url]
    if out:
        cmd += ["-o", out]
    r = subprocess.run(cmd, capture_output=True, timeout=timeout + 10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError(f"no se pudo descargar (curl {r.returncode})")
    return r.stdout


def check(url, current):
    """Devuelve el manifiesto si hay una versión más nueva que `current`; None si no. Lanza excepción si no se puede comprobar."""
    if not url:
        raise RuntimeError("no hay una dirección de actualizaciones configurada")
    if not safe_url(url):
        raise RuntimeError("la dirección de actualizaciones no es de GitHub por HTTPS")
    try:
        with _open(url, 20) as r:
            raw = r.read()
    except Exception as e:
        if not _cert_error(e):
            raise
        raw = _curl(url, timeout=30)
    info = json.loads(raw.decode("utf8"))
    for k in ("version", "url", "sha256"):
        if k not in info:
            raise RuntimeError(f"el archivo de versión no tiene «{k}»")
    if not vtuple(str(info["version"])) or ".".join(map(str, vtuple(str(info["version"])))) != str(info["version"]).strip().lstrip("v"):
        raise RuntimeError("la versión del archivo de versión no es válida")   # va en el nombre del archivo: solo números y puntos
    if not safe_url(info["url"]):
        raise RuntimeError("el instalador no está en GitHub por HTTPS: se descarta por seguridad")
    return info if vtuple(info["version"]) > vtuple(current) else None


def clean_old(folder, keep, now=None):
    """Borra de la carpeta de descargas los instaladores de LOL-E anteriores (unos 21 MB cada uno) y los restos de descargas de hace más de una hora.
    Solo toca esos nombres; lo que no se pueda borrar (en uso) se deja para otra vez."""
    import re, time
    now = now or time.time()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for n in names:
        p = os.path.join(folder, n)
        if not re.match(r"Instalar-LOL-E-\d+(\.\d+)*\.exe(\.[\d.]+part)?$", n) or p == keep:
            continue
        try:
            if n.endswith(".part") and now - os.path.getmtime(p) < 3600:   # puede ser una descarga en marcha
                continue
            os.remove(p)
        except OSError:
            pass


_ESPERADO = {}   # ruta del instalador descargado -> su huella: se vuelve a comprobar justo antes de lanzarlo (puede pasar horas esperando a que acabe la partida)


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def download(info, progress=None):
    """Descarga el instalador a una carpeta temporal y comprueba su SHA-256. Devuelve la ruta."""
    folder = os.path.join(tempfile.gettempdir(), "LOL-E-update")
    os.makedirs(folder, exist_ok=True)
    final = os.path.join(folder, f"Instalar-LOL-E-{info['version']}.exe")
    path = f"{final}.{os.getpid()}.{threading.get_ident()}.part"   # nombre único: dos descargas a la vez no se pisan el archivo

    def check_and_finish():
        """La huella se calcula sobre el ARCHIVO en disco (no sobre lo recibido) y, si coincide, se cambia de nombre al definitivo."""
        if _sha(path) != info["sha256"].lower():
            os.remove(path)
            raise RuntimeError("la huella del archivo descargado no coincide: se descarta por seguridad")
        os.replace(path, final)
        _ESPERADO[final] = info["sha256"].lower()
        clean_old(folder, final)
        return final

    try:
        _open(info["url"], 60).close()
    except Exception as e:
        if not _cert_error(e):
            raise
        _curl(info["url"], path, 300)
        return check_and_finish()
    try:
        with _open(info["url"], 60) as r, open(path, "wb") as f:
            total = int(r.headers.get("Content-Length", 0))
            done = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    progress(done / total)
            f.flush()
            os.fsync(f.fileno())
        if total and done != total:
            raise RuntimeError(f"la descarga se cortó ({done} de {total} bytes): se reintentará")
        return check_and_finish()
    except Exception:
        try:
            os.remove(path)
        except OSError:
            pass
        raise


def pending_file(cache_dir):
    return os.path.join(cache_dir, "update_pendiente.json")


def mark_pending(cache_dir, path):
    """Antes de lanzar el instalador (la app se cierra): se apunta a qué versión se iba. Al arrancar, `check_pending` dice si la actualización no llegó a completarse."""
    import re, time
    m = re.search(r"Instalar-LOL-E-(\d+(?:\.\d+)*)\.exe", os.path.basename(path))
    if not m:
        return
    try:
        os.makedirs(cache_dir, exist_ok=True)
        with open(pending_file(cache_dir), "w", encoding="utf-8") as f:
            json.dump({"to": m.group(1), "at": time.time()}, f)
    except OSError:
        pass


def check_pending(cache_dir, current):
    """Si quedó una actualización a medias (el instalador falló con la app ya cerrada), devuelve la versión a la que se iba; None si no hay nada que decir. El apunte se borra siempre."""
    p = pending_file(cache_dir)
    try:
        with open(p, encoding="utf-8") as f:
            to = str(json.load(f).get("to") or "")
    except (OSError, ValueError):
        return None
    try:
        os.remove(p)
    except OSError:
        pass
    return to if to and vtuple(to) > vtuple(current) else None


def install(path):
    """Lanza el instalador sin ventanas; al terminar vuelve a abrir LOL-E (UPDATE=1). El programa debe cerrarse después."""
    esperado = _ESPERADO.get(path)
    if esperado and _sha(path) != esperado:
        raise RuntimeError("el instalador descargado ha cambiado antes de lanzarlo: se descarta por seguridad")
    subprocess.Popen([path, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/UPDATE=1", "/NORESTART"], close_fds=True)
