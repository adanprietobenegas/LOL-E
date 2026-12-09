"""Única fuente de la versión de LOL-E. `lol_advisor` la reexporta; `build_release.py` la usa para el instalador y los datos de versión del .exe.
Para subir de versión: `python herramientas/subir_version.py X.Y.Z "Título"` (deja el esqueleto en las novedades y las notas)."""
APP_NAME, APP_VERSION = "LOL-E", "1.39.0"


def numeros(version=APP_VERSION):
    """(1, 37, 1, 0): los cuatro números que piden los datos de versión de Windows."""
    partes = [int(p) for p in version.split(".")]
    return tuple((partes + [0, 0, 0, 0])[:4])


def info_de_windows(version=APP_VERSION):
    """Texto del archivo de datos de versión (`--version-file` de PyInstaller): lo que Windows enseña en Propiedades > Detalles del .exe."""
    n = numeros(version)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={n}, prodvers={n}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('0c0a04b0', [
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{APP_NAME}'),
      StringStruct('OriginalFilename', '{APP_NAME}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{version}')])]),
    VarFileInfo([VarStruct('Translation', [0x0c0a, 1200])])
  ]
)
"""
