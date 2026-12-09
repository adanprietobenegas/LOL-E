"""Lo común a todas las pruebas: imports, rutas, datos de ejemplo aislados (`setUpModule`/`tearDownModule`: una carpeta temporal con `tests/fixtures`,
sin leer ni escribir los datos reales ni usar la red) y utilidades. Cada `tests/test_<área>.py` hace `from base import *`. Se ejecutan con
`python herramientas/tests_unitarios.py [Clase|área]`. Las pruebas con ventana y datos simulados siguen en las herramientas de `herramientas/`."""
import json, math, os, shutil, struct, sys, tempfile, time, unittest, urllib.error, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "herramientas"))   # cliente_falso.py, nombres.py

import itemset  # noqa: E402
import lol_advisor as core  # noqa: E402
import asesor  # noqa: E402
import cliente_lcu  # noqa: E402
import nucleo  # noqa: E402
import arranque  # noqa: E402
import sounds  # noqa: E402

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
_datos = {}


def _sin_red(url, timeout=15):
    raise urllib.error.URLError("las pruebas no usan la red")


def setUpModule():
    """Las pruebas viven en una carpeta temporal con datos de campeones de ejemplo (`tests/fixtures`): no leen ni escriben la caché ni los ajustes reales y no usan la red."""
    carpeta = tempfile.mkdtemp(prefix="lole-pruebas-")
    os.makedirs(os.path.join(carpeta, "cache"))
    for f in ("champions.json", "meraki.json"):
        shutil.copy(os.path.join(FIXTURES, f), os.path.join(carpeta, "cache", f))
    _datos.update(dir=carpeta, ctx=nucleo.datos_en(carpeta), http=core.http_json, dd=nucleo.DD_VERSION)
    _datos["ctx"].__enter__()
    core.http_json = _sin_red


def tearDownModule():
    core.http_json = _datos["http"]
    nucleo.DD_VERSION = _datos["dd"]
    _datos["ctx"].__exit__(None, None, None)
    shutil.rmtree(_datos["dir"], ignore_errors=True)


GAREN = {"icon": "Garen", "name": "Garen"}

from unittest import mock
