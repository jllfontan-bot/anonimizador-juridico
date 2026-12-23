"""Único punto do programa que chama a Tesseract (o lector de imaxes).

Tesseract é un proceso á parte e pode caer (en Windows visto con
`0xC00000FD` e `0xC0000409`, con pouca memoria). Aquí téntase unha segunda
vez e, se volve fallar, lánzase `OcrFallido`: ese ficheiro rexéitase enteiro.
Quen chama NUNCA debe seguir coma se a imaxe non tivese texto: sería unha
fuga.

No log queda o código de saída, o tamaño da imaxe e o modo de lectura; nunca
o nome do ficheiro nin a mensaxe orixinal (leva a ruta do cartafol temporal,
co nome do usuario de Windows).
"""

from __future__ import annotations

import contextlib
import subprocess
import sys
import threading
import time

import pytesseract

from . import diagnostico, idioma, sen_consola

# Sen consolas que parpadeen en Windows (ver `sen_consola.py`).
sen_consola.aplicar()

_INTENTOS = 2
_PAUSA = 0.5  # segundos antes de reintentar: a falta de memoria pode ser pasaxeira
CAIDAS_SEGUIDAS_MAXIMAS = 3

_lecturas = threading.local()  # .boas: lecturas correctas neste fío


class OcrFallido(RuntimeError):
    """Non se puido ler unha imaxe. `codigo`: curto, para a pantalla e o
    informe. `caida`: o lector fallou (non é que tardase de máis)."""

    def __init__(self, codigo: str, detalle: str = "", caida: bool = True):
        self.codigo = codigo
        self.detalle = detalle
        self.caida = caida
        super().__init__(idioma.t("ocr.fallou" if caida else "ocr.tempo", codigo=codigo))


def _codigo_de_saida(estado: int) -> str:
    """`OCR-C00000FD` (Windows), `OCR-SIG11` (Mac/Linux) ou `OCR-1`."""
    if sys.platform == "win32" and not 0 <= estado < 0x80000000:
        return f"OCR-{estado & 0xFFFFFFFF:08X}"
    if estado < 0:
        return f"OCR-SIG{-estado}"
    return f"OCR-{estado}"


def _codigo_do_erro(e: Exception) -> str:
    if isinstance(e, pytesseract.TesseractError):
        return _codigo_de_saida(e.status)
    if isinstance(e, subprocess.CalledProcessError):  # `tesseract --version`
        return _codigo_de_saida(e.returncode)
    if isinstance(e, OSError) and not isinstance(e, pytesseract.TesseractNotFoundError):
        # Windows non puido nin lanzar o proceso, ou non deixou resultado.
        return f"OCR-SO{getattr(e, 'winerror', None) or e.errno or 0}"
    return f"OCR-{type(e).__name__}"


def _ler(lanzar, detalle: str):
    for intento in range(1, _INTENTOS + 1):
        try:
            resultado = lanzar()
        # Calquera fallo do lector: nunca seguir sen o texto. `SystemExit`:
        # é o que lanza pytesseract se `tesseract --version` non di a versión.
        except (Exception, SystemExit) as e:  # noqa: BLE001
            # pytesseract avisa do tempo esgotado cun RuntimeError a secas.
            tempo = type(e) is RuntimeError and "timeout" in str(e)
            codigo = "OCR-TEMPO" if tempo else _codigo_do_erro(e)
            datos = "; ".join(d for d in (detalle, diagnostico.memoria()) if d)
            print(f"[lector de imaxes] {time.strftime('%Y-%m-%dT%H:%M:%S')} {codigo}, "
                  f"intento {intento} de {_INTENTOS}: {datos}", file=sys.stderr)
            # Se tardou de máis, repetir só dobraría a espera.
            if tempo or intento == _INTENTOS:
                # `from None`: a mensaxe orixinal pode levar rutas do usuario.
                raise OcrFallido(codigo, detalle, caida=not tempo) from None
            time.sleep(_PAUSA)
        else:
            _lecturas.boas = lecturas_boas() + 1
            return resultado


def _detalle(imaxe, lang: str, config: str) -> str:
    return f"{imaxe.width}x{imaxe.height}; {config}; {lang}"


def ler_datos(imaxe, *, lang: str, config: str, timeout: int) -> dict:
    """Palabras coas súas coordenadas (`image_to_data`)."""
    return _ler(lambda: pytesseract.image_to_data(
        imaxe, lang=lang, config=config, output_type=pytesseract.Output.DICT, timeout=timeout,
    ), _detalle(imaxe, lang, config))


def ler_texto(imaxe, *, lang: str, config: str) -> str:
    return _ler(lambda: pytesseract.image_to_string(imaxe, lang=lang, config=config),
                _detalle(imaxe, lang, config))


def listar_idiomas() -> bytes:
    """Saída de `tesseract --list-langs`."""
    def lanzar():
        orde = [pytesseract.pytesseract.tesseract_cmd, "--list-langs"]
        # O `subprocess` que ve pytesseract: leva o arranxo de `sen_consola`.
        resultado = pytesseract.pytesseract.subprocess.run(
            orde, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if resultado.returncode not in (0, 1):
            raise pytesseract.TesseractError(resultado.returncode, "")
        return resultado.stdout

    return _ler(lanzar, "--list-langs")


def lecturas_boas() -> int:
    return getattr(_lecturas, "boas", 0)


class Vixia:
    """Conta os ficheiros SEGUIDOS dun lote nos que caeu o lector, para parar
    (`parado`) en vez de facelo caer en cada un dos que quedan. Só volve a
    cero cando un ficheiro sae ben E o lector leu algo nel: un .txt polo
    medio non demostra que o lector funcione."""

    def __init__(self):
        self.seguidas = 0

    @property
    def parado(self) -> bool:
        return self.seguidas >= CAIDAS_SEGUIDAS_MAXIMAS

    @contextlib.contextmanager
    def ficheiro(self):
        antes = lecturas_boas()
        try:
            yield
        except OcrFallido as e:
            if e.caida:
                self.seguidas += 1
            raise
        if lecturas_boas() > antes:
            self.seguidas = 0
