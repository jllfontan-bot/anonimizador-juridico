"""Informe técnico dun fallo, para que o usuario o copie e o mande SE QUERE
(o programa non envía nada: prométeo a política de privacidade).

Nunca leva nomes de ficheiro, rutas nin a mensaxe da excepción, que pode
citar o documento: só o tipo de erro, o punto do código e o sistema.
"""

from __future__ import annotations

import platform
import sys
import traceback
from collections import Counter
from pathlib import PureWindowsPath

_MARCOS = 4  # os últimos puntos do código por onde pasou o erro


def memoria() -> str:
    """`RAM libre/total` en MB, ou "" se non se sabe (só Windows)."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes

        class Estado(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
                (nome, ctypes.c_ulonglong) for nome in (
                    "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                    "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]

        estado = Estado(dwLength=ctypes.sizeof(Estado))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
            return ""
        return f"RAM {estado.ullAvailPhys >> 20}/{estado.ullTotalPhys >> 20} MB"
    except Exception:  # noqa: BLE001 -- un dato de axuda nunca pode ser outro fallo
        return ""


def fallo(e: BaseException) -> str:
    """Unha liña por fallo, sen datos do documento."""
    from .lector_imaxes import OcrFallido
    from .pipeline import ZipRexeitado

    if isinstance(e, OcrFallido):
        que = f"{e.codigo} ({e.detalle})" if e.detalle else e.codigo
    elif isinstance(e, ZipRexeitado):
        que = f"ZipRexeitado {e.motivo}"
    else:
        que = type(e).__name__
    if e.__cause__ is not None:
        que += f" <- {type(e.__cause__).__name__}"
    # `PureWindowsPath` entende as dúas barras: só o nome do ficheiro de código.
    marcos = traceback.extract_tb(e.__traceback__)[-_MARCOS:]
    onde = " > ".join(f"{PureWindowsPath(m.filename).name}:{m.lineno}" for m in marcos)
    return f"{que} [{onde}]" if onde else que


def informe(version: str, fallos: list) -> str | None:
    """Texto para copiar, ou `None` se non hai fallos que contar."""
    if not fallos:
        return None
    # A memoria é a de agora; a do momento de cada fallo do lector está no log
    # (aquí faría distintos dous fallos iguais).
    liñas = [f"Anonimizador {version}", " ".join(filter(None, (platform.platform(), platform.machine(), memoria())))]
    liñas += [f"{n} x {que}" for que, n in Counter(fallos).most_common()]
    return "\n".join(liñas)
