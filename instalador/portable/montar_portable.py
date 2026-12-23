#!/usr/bin/env python3
"""Monta a versión PORTÁTIL de Windows do Anonimizador: un .zip que se extrae e se usa sen instalar.

Uso: montar_portable.py <orixe> <destino>

<orixe> é calquera dos dous:
- o árbore de Windows que xera `crear-paquetes.sh` (build/staging-windows);
- un paquete .msix do Anonimizador xa montado: del tómase só o executable (Python, librarías,
  modelo de idioma e Tesseract), sen descargar nada.

En ambos os casos o código, a configuración, os manuais e o lanzador cópianse DESTE repositorio.
Se o `requirements.txt` da orixe non é o do repositorio, para: as librarías non corresponderían.

Saída en <destino>: o cartafol `Anonimizador-Portatil-<versión>/`, o .zip e o seu .sha256.
Só precisa a biblioteca estándar de Python 3.12 e git.
"""
import hashlib
import shutil
import subprocess
import sys
import time
import urllib.parse
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
INSTALADOR = RAIZ / "instalador"
VERSION = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
CARTAFOL = f"Anonimizador-Portatil-{VERSION}"  # a versión vese no cartafol que se extrae
# relativo a runtime\python\Lib\site-packages (o mesmo ca no MSIX)
_PTH = "..\\..\\..\\..\\anonimizador-xuridico\\src\n"
# do .msix só interesa o que se executa; o resto é do formato do paquete ou cópiase do repositorio
_DO_MSIX = ("runtime/", "anonimizador-xuridico/requirements.txt")
_IMPRESCINDIBLES = (
    "runtime/python/pythonw.exe",
    "runtime/python/python.exe",
    "runtime/python/Lib/site-packages/webview/__init__.py",
    "runtime/python/Lib/site-packages/es_core_news_md/__init__.py",
    "runtime/python/msvcp140.dll",
    "runtime/tesseract/bin/tesseract.exe",
    "runtime/tesseract/tessdata/spa.traineddata",
    "runtime/tesseract/tessdata/glg.traineddata",
    "runtime/python/Lib/site-packages/arranque_portable.py",
    "anonimizador-xuridico/src/anonimizador/arranque_windows.py",
    "anonimizador-xuridico/config/entidades.yaml",
    "docs/03-Manual-de-uso.pdf",
    "Iniciar-Anonimizador.bat",
    "anonimizador.ico",
)


def _git(*orde) -> str:
    return subprocess.run(["git", "-C", str(RAIZ), *orde], capture_output=True, text=True, check=True).stdout.strip()


def version() -> str:
    sucio = "-suxo" if _git("status", "--porcelain") else ""
    return f"{VERSION}-{time.strftime('%Y%m%d')}-{_git('rev-parse', '--short', 'HEAD')}{sucio}"


def _normal(texto: str) -> list[str]:
    return [l.strip() for l in texto.splitlines() if l.strip() and not l.lstrip().startswith("#")]


def copiar_runtime(orixe: Path, destino: Path) -> str:
    """Copia `runtime/` e devolve o `requirements.txt` co que se montou."""
    if orixe.is_dir():
        shutil.copytree(orixe / "runtime", destino / "runtime")
        return (orixe / "anonimizador-xuridico" / "requirements.txt").read_text(encoding="utf-8")
    requisitos = None
    base = destino.resolve()
    with zipfile.ZipFile(orixe) as z:
        for info in z.infolist():
            nome = urllib.parse.unquote(info.filename)  # os paquetes OPC codifican espazos e demais
            if info.is_dir() or not nome.startswith(_DO_MSIX):
                continue
            if nome == "anonimizador-xuridico/requirements.txt":
                requisitos = z.read(info).decode("utf-8")
                continue
            saida = (base / nome).resolve()
            if base not in saida.parents:
                raise SystemExit(f"Ruta non admitida dentro do paquete: {nome}")
            saida.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as de, open(saida, "wb") as a:
                shutil.copyfileobj(de, a)
    if requisitos is None:
        raise SystemExit(f"{orixe.name} non parece un paquete do Anonimizador (falta requirements.txt)")
    return requisitos


def copiar_programa(destino: Path) -> None:
    """Código, configuración, manuais e lanzador, tal como os pon `crear-paquetes.sh`."""
    codigo = destino / "anonimizador-xuridico"
    codigo.mkdir(parents=True)
    sen_compilados = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
    for cartafol in ("src", "config", "ejemplos"):
        shutil.copytree(RAIZ / cartafol, codigo / cartafol, ignore=sen_compilados)
    for nome in ("requirements.txt", "README.md", "VERSION", "LICENSE", "LICENCIA-EUPL-1.2.txt", "AVISOS-TERCEIROS.md"):
        shutil.copy2(RAIZ / nome, codigo / nome)
    docs = RAIZ / "docs"
    (destino / "docs" / "es").mkdir(parents=True)
    for pdf in [*docs.glob("0[1-3]-*.pdf"), *docs.glob("criterios_*.pdf")]:
        shutil.copy2(pdf, destino / "docs" / pdf.name)
    for pdf in (docs / "es").glob("0*.pdf"):
        shutil.copy2(pdf, destino / "docs" / "es" / pdf.name)
    # nos portátiles o único lanzador é o .bat: nunca se mete o .vbs do instalador
    # o nome non cambia: é o que buscan a xanela e a barra de tarefas (desktop.py)
    shutil.copy2(INSTALADOR / "windows" / "anonimizador.ico", destino / "anonimizador.ico")
    for nome in ("Iniciar-Anonimizador.bat", "Diagnostico.bat", "LEEME-PORTATIL.txt", "LEEME-PORTATIL.es.txt"):
        texto = (AQUI / nome).read_text(encoding="utf-8").replace("«Anonimizador-Portatil»", f"«{CARTAFOL}»")
        # o Bloc de notas recoñece UTF-8 pola marca inicial; cmd.exe non a admite nun .bat
        marca = "utf-8-sig" if nome.endswith(".txt") else "ascii"
        (destino / nome).write_text(texto, encoding=marca, newline="\r\n")
    librarias = destino / "runtime" / "python" / "Lib" / "site-packages"
    (librarias / "anonimizador.pth").write_text(_PTH, encoding="ascii")
    shutil.copy2(AQUI / "arranque_portable.py", librarias / "arranque_portable.py")  # o chama o .bat


def comprimir(cartafol: Path, saida: Path) -> str:
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for ruta in sorted(cartafol.rglob("*")):
            if ruta.is_file():
                z.write(ruta, f"{CARTAFOL}/{ruta.relative_to(cartafol).as_posix()}")
    with zipfile.ZipFile(saida) as z:
        if z.testzip() is not None:
            raise SystemExit("O .zip xerado está danado")
    h = hashlib.sha256()
    with open(saida, "rb") as f:
        for anaco in iter(lambda: f.read(1 << 20), b""):
            h.update(anaco)
    saida.with_name(saida.name + ".sha256").write_text(f"{h.hexdigest()}  {saida.name}\n", encoding="ascii")
    return h.hexdigest()


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    orixe, destino = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if not orixe.exists():
        raise SystemExit(f"Non existe: {orixe}")
    etiqueta = version()
    cartafol = destino / CARTAFOL
    if cartafol.exists():
        if not (cartafol / "LEEME-PORTATIL.txt").is_file():
            raise SystemExit(f"{cartafol} xa existe e non o montou este script: non se toca")
        shutil.rmtree(cartafol)
    cartafol.mkdir(parents=True)
    requisitos = copiar_runtime(orixe, cartafol)
    if _normal(requisitos) != _normal((RAIZ / "requirements.txt").read_text(encoding="utf-8")):
        raise SystemExit("O requirements.txt da orixe non é o deste repositorio: usa un árbore ou paquete actual")
    copiar_programa(cartafol)
    faltan = [r for r in _IMPRESCINDIBLES if not (cartafol / r).is_file()]
    if faltan:
        raise SystemExit("Paquete incompleto, falta:\n  " + "\n  ".join(faltan))
    saida = destino / f"Anonimizador-Xuridico-Portatil-{etiqueta}.zip"
    suma = comprimir(cartafol, saida)
    ficheiros = [p for p in cartafol.rglob("*") if p.is_file()]
    longa = max(len(str(p.relative_to(destino))) for p in ficheiros)
    print(f"Versión {etiqueta}: {len(ficheiros)} ficheiros, {sum(p.stat().st_size for p in ficheiros) // 10**6} MB")
    print(f"Ruta interna máis longa: {longa} caracteres")
    print(f"{saida} ({saida.stat().st_size // 10**6} MB)\nSHA-256 {suma}")


if __name__ == "__main__":
    main()
