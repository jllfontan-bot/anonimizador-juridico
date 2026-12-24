"""Táboas de persoas, normais e xiradas, no documento que se ENTREGA (.docx,
.odt, .xlsx, .csv e .pdf), na revisión, no .zip e na reversión. A detección
próbaa `test_taboas_xiradas.py`. Datos inventados."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import csv
import html
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import docx
import fitz
import openpyxl
from odf.opendocument import OpenDocumentText
from odf.table import Table, TableCell, TableRow
from odf.text import P

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import pipeline, web
from anonimizador.registry import RexistroCorrespondencias

XENTE = [("Manuel", "Ferrándiz Salcedo", "30014811H"), ("Lucía", "Otero Baamonde", "30015928P"),
         ("Xoán", "Carballeira Montoto", "30017045K"), ("Oyelaran", "Adewumbe Nkrumadze", "30018162B")]
NORMAL = [["Nombre", "Apellidos", "DNI"], *map(list, XENTE)]
XIRADA = [list(fila) for fila in zip(*NORMAL)]
_CONTRASINAL = "contrasinal_proba_1234"


def _docx(filas, ruta):
    documento = docx.Document()
    documento.add_paragraph("Comparecen as persoas seguintes.")
    taboa = documento.add_table(len(filas), len(filas[0]))
    for i, fila in enumerate(filas):
        for j, valor in enumerate(fila):
            taboa.cell(i, j).text = valor
    documento.save(ruta)


def _odt(filas, ruta):
    documento, taboa = OpenDocumentText(), Table(name="T")
    for fila in filas:
        fila_odt = TableRow()
        for valor in fila:
            cela = TableCell()
            cela.addElement(P(text=valor))
            fila_odt.addElement(cela)
        taboa.addElement(fila_odt)
    documento.text.addElement(taboa)
    documento.save(str(ruta))


def _xlsx(filas, ruta):
    libro = openpyxl.Workbook()
    for fila in filas:
        libro.active.append(fila)
    libro.save(ruta)


def _csv(filas, ruta):
    ruta.write_text("\n".join(";".join(f) for f in filas), encoding="utf-8")


def _pdf(filas, ruta):
    with fitz.open() as documento:
        paxina = documento.new_page()
        for i, fila in enumerate(filas):
            for j, valor in enumerate(fila):
                caixa = fitz.Rect(20 + 110 * j, 60 + 30 * i, 130 + 110 * j, 90 + 30 * i)
                paxina.draw_rect(caixa)
                paxina.insert_text((caixa.x0 + 4, caixa.y0 + 19), valor, fontsize=9)
        documento.save(ruta)


_CREAR = {".docx": _docx, ".odt": _odt, ".xlsx": _xlsx, ".csv": _csv, ".pdf": _pdf}


def _todo_o_texto(ruta: Path) -> str:
    """O texto do ficheiro; nos que son un .zip por dentro, TODAS as súas
    partes, coas entidades desfeitas (openpyxl escribe "Luc&#237;a")."""
    if ruta.suffix == ".pdf":
        with fitz.open(ruta) as documento:
            return "\n".join(p.get_text() for p in documento)
    if ruta.suffix == ".csv":
        return ruta.read_text(encoding="utf-8-sig")
    with zipfile.ZipFile(ruta) as z:
        return "\n".join(html.unescape(z.read(n).decode("utf-8", "ignore")) for n in z.namelist())


def _filas(ruta: Path) -> list:
    if ruta.suffix == ".docx":
        return [[c.text for c in f.cells] for f in docx.Document(str(ruta)).tables[0].rows]
    if ruta.suffix == ".xlsx":
        return [[c.value for c in f] for f in openpyxl.load_workbook(ruta).worksheets[0].iter_rows()]
    return list(csv.reader(ruta.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))


class _Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.saida = self.dir / "saida"
        self.saida.mkdir()

    def sen_fugas(self, texto: str, xente=XENTE) -> None:
        for p in xente:
            for dato in (p[0], *p[1].split(), p[2]):
                self.assertNotIn(dato, texto)


class TestDocumentoEntregado(_Base):
    def test_todos_os_formatos(self):
        for nome, filas in (("normal", NORMAL), ("xirada", XIRADA)):
            for extension, crear in _CREAR.items():
                with self.subTest(taboa=nome, formato=extension):
                    orixe, saida = self.dir / (nome + extension), self.saida / (nome + extension)
                    crear(filas, orixe)
                    rexistro = RexistroCorrespondencias(str(self.dir / f"rex-{nome}{extension}"))
                    pipeline.anonimizar_e_gardar(str(orixe), str(saida), rexistro)
                    texto = _todo_o_texto(saida)
                    self.sen_fugas(texto)
                    for rotulo in NORMAL[0]:
                        self.assertIn(rotulo, texto)
                    if extension not in (".docx", ".xlsx", ".csv"):
                        continue
                    feitas = _filas(saida)
                    if nome == "xirada":
                        feitas = [list(f) for f in zip(*feitas)]
                    self.assertEqual(feitas[0], NORMAL[0])
                    self.assertEqual([len(set(f)) for f in feitas[1:]], [1] * 4)
                    self.assertEqual(len({f[0] for f in feitas[1:]}), 4)

    def test_no_zip(self):
        with zipfile.ZipFile(self.dir / "a.zip", "w") as z:
            for nome, filas in (("normal", NORMAL), ("xirada", XIRADA)):
                _docx(filas, self.dir / f"{nome}.docx")
                z.write(self.dir / f"{nome}.docx", f"{nome}.docx")
        preparado = pipeline.preparar_zip(str(self.dir / "a.zip"), RexistroCorrespondencias(str(self.dir / "rex")))
        self.addCleanup(preparado.limpar)
        self.assertEqual(preparado.omisions, [])
        self.assertEqual(len(preparado.entradas), 2)
        for _, _, _, feito, _, _ in preparado.entradas:
            texto = _todo_o_texto(Path(feito))
            self.assertIn("Apellidos", texto)
            self.sen_fugas(texto)

    def test_reversion_co_nome_enteiro_e_o_dni(self):
        for nome, filas in (("normal", NORMAL), ("xirada", XIRADA)):
            with self.subTest(taboa=nome):
                rexistro = RexistroCorrespondencias(str(self.dir / f"rev-{nome}"))
                rexistro.definir_contrasinal_reversion(_CONTRASINAL)
                _docx(filas, self.dir / "r.docx")
                pipeline.anonimizar_e_gardar(str(self.dir / "r.docx"), str(self.saida / "r.docx"), rexistro)
                feitas = _filas(self.saida / "r.docx")
                codigos = [f[0] for f in feitas[1:]] if nome == "normal" else feitas[0][1:]
                for codigo, (pia, apelidos, dni) in zip(codigos, XENTE):
                    datos = rexistro.reverter(codigo, "proba", _CONTRASINAL)
                    self.assertIn(f"{pia} {apelidos}", datos["nomes"])
                    self.assertEqual(datos["dni"], dni)


class TestRevision(_Base):
    def _revisar(self, extension: str, filas, descartar: int | None) -> Path:
        orixe = self.dir / f"escrito{extension}"
        _CREAR[extension](filas, orixe)
        rexistro_dir = str(self.dir / f"rex{extension}{descartar}{len(filas)}")
        saida = self.saida / f"{extension[1:]}{descartar}{len(filas)}"
        sid = web._crear_sesion(str(orixe), rexistro_dir, str(saida), RexistroCorrespondencias(rexistro_dir), False)
        self.addCleanup(web.SESIONS.pop, sid, None)
        persoas = web.SESIONS[sid]["informe"]["persoas"]
        self.assertEqual(len(persoas), 4)
        codigos = [p["codigo"] for p in persoas
                   if descartar is None or XENTE[descartar][0] not in p["mencions"][0]]
        resposta = web.app.test_client().post(f"/revisar/{sid}/confirmar", data={
            "rexistro_dir": rexistro_dir, "decisions_v2": "1", "anonimizar": codigos})
        self.assertLess(resposta.status_code, 400)
        [feito] = saida.rglob(f"*{extension}")
        return feito

    def test_confirmar_sen_cambios(self):
        for extension in (".docx", ".odt", ".xlsx"):
            for filas in (NORMAL, XIRADA):
                with self.subTest(formato=extension, filas=len(filas)):
                    self.sen_fugas(_todo_o_texto(self._revisar(extension, filas, None)))

    def test_descartar_unha_persoa_non_destapa_as_demais(self):
        for extension in (".docx", ".xlsx"):
            for filas in (NORMAL, XIRADA):
                with self.subTest(formato=extension, filas=len(filas)):
                    texto = _todo_o_texto(self._revisar(extension, filas, 1))
                    self.sen_fugas(texto, [XENTE[0], *XENTE[2:]])
                    self.assertIn("Lucía", texto)
                    self.assertIn("Otero Baamonde", texto)


if __name__ == "__main__":
    unittest.main()
