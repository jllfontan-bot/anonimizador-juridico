"""Arranque da versión PORTÁTIL: vai anotando o progreso da carga para a barra do .bat.

`Iniciar-Anonimizador.bat` lanza `pythonw.exe -m arranque_portable <ficheiro>`. Un fío
escribe nese ficheiro (en %TEMP%) a porcentaxe, segundo os módulos xa cargados, e
100 cando ESTE proceso amosa unha xanela (a do programa ou un aviso). Non se mira o
porto: unha copia aberta antes xa respondería. O arranque é o de sempre
(`anonimizador.arranque_windows`).
"""

import ctypes
import os
import runpy
import sys
import threading
import time
from ctypes import wintypes

# módulos que hai en sys.modules ao rematar un arranque normal en Windows (aproximado)
MODULOS = 1450


def _hai_xanela() -> bool:
    """`True` se este proceso ten algunha xanela visible (só Windows)."""
    if sys.platform != "win32":
        return False
    user32 = ctypes.WinDLL("user32")  # propio: non cambia os tipos que usen outros módulos
    tipo = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [tipo, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    atopadas = []

    def mirar(xanela, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(xanela, ctypes.byref(pid))
        if pid.value == os.getpid() and user32.IsWindowVisible(xanela):
            atopadas.append(xanela)
        return True

    user32.EnumWindows(tipo(mirar), 0)
    return bool(atopadas)


def _anotar(ruta: str, valor: int) -> None:
    try:
        with open(ruta + ".tmp", "w", encoding="ascii") as f:
            f.write(f"{valor}\n")
        os.replace(ruta + ".tmp", ruta)
    except OSError:  # o .bat pode estar lendo: vaise na volta seguinte
        pass


def _vixiar(ruta: str) -> None:
    inicial = len(sys.modules)
    for _ in range(1200):  # uns 10 minutos como moito
        if _hai_xanela():
            break
        feito = (len(sys.modules) - inicial) * 95 // max(1, MODULOS - inicial)
        _anotar(ruta, max(1, min(95, feito)))
        time.sleep(0.5)
    else:
        return
    for _ in range(10):  # o 100 ten que chegar: sen el o .bat segue agardando
        _anotar(ruta, 100)
        time.sleep(0.5)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        threading.Thread(target=_vixiar, args=(sys.argv.pop(1),), daemon=True).start()
    runpy.run_module("anonimizador.arranque_windows", run_name="__main__", alter_sys=True)
