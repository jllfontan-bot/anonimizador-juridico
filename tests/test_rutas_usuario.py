"""Rutas co nome de usuario do equipo (`C:\\Users\\AntiaVarela\\...`): o NER
non ve un nome pegado nunha ruta, así que un recoñecedor de patrón
(`recognizers`, etiqueta USUARIO) tapa polo menos o segmento do usuario,
en calquera formato (.txt, .docx, .pdf, celas dun .csv/.xlsx).

Datos inventados. Cada proba busca o usuario orixinal en TODA a saída."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import recognizers
from anonimizador.pipeline import anonimizar_e_gardar, ruta_saida_por_defecto
from anonimizador.registry import RexistroCorrespondencias

USUARIOS = ("AntiaVarela", "antia.varela", "Antia Varela", "bsalcedo", "xpereiro", "lcastineira", "Varela")


def _usuarios(texto: str) -> list:
    return [(e.texto, texto[e.inicio:e.fin]) for e in recognizers.detectar(texto) if e.etiqueta == "USUARIO"]


class TestRecoñecedor(unittest.TestCase):
    def test_formas_de_ruta(self):
        casos = {
            r"Gardado en C:\Users\AntiaVarela\Documents\demanda.docx": "AntiaVarela",
            r"Orixe: c:\users\antia.varela\Desktop": "antia.varela",
            r"C:\Documents and Settings\bsalcedo\Mis documentos\x.doc": "bsalcedo",
            "file:///C:/Users/AntiaVarela/clientes.xlsx": "AntiaVarela",
            r"C:\\Users\\AntiaVarela\\AppData": "AntiaVarela",  # escapada (JSON, rexistro)
            "Exportado de /Users/xpereiro/Downloads/acta.pdf": "xpereiro",
            "Ruta /home/lcastineira/expedientes/2026": "lcastineira",
            r"Copia en \\SERVIDOR01\usuarios\bsalcedo\escritos": "bsalcedo",
            r"\\fs.bufete.local\Users\xpereiro": "xpereiro",
            r"C:\Users\Antia Varela\Documents\nota.txt": "Antia Varela",  # perfil con espazo
            r"Ver C:\Users\AntiaVarela.": "AntiaVarela",  # ao final da frase, sen o punto
            r"C:\Usuarios\xpereiro\Escritorio": "xpereiro",
            r"[C:\Users\AntiaVarela\[c.xlsx]Clientes": "AntiaVarela",
        }
        for texto, usuario in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual([t for _, t in _usuarios(texto)], [usuario])

    def test_non_son_rutas_de_usuario(self):
        for texto in (
            r"C:\Program Files\LibreOffice\program",
            "/usr/local/bin/python",
            "https://www.example.com/home/index.html",
            "Ver www.example.org/Users/axuda",
            r"C:\Users\Public\Documents",
            r"C:\Users\Default\AppData",
            "Os usuarios do sistema e a súa casa",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(_usuarios(texto), [])

    def test_so_o_segmento_do_usuario(self):
        texto = r"Ver C:\Users\AntiaVarela\Documents\demanda.docx hoxe"
        [entidade] = [e for e in recognizers.detectar(texto) if e.etiqueta == "USUARIO"]
        self.assertEqual(texto[:entidade.inicio], r"Ver C:\Users" + "\\")
        self.assertEqual(texto[entidade.fin:], r"\Documents\demanda.docx hoxe")


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.rexistro = RexistroCorrespondencias(str(self.dir / "rexistro"))

    def tearDown(self):
        self._tmp.cleanup()

    def assertSenUsuarios(self, contido: str):
        atopados = [u for u in USUARIOS if u.lower() in contido.lower()]
        self.assertEqual(atopados, [], f"usuarios orixinais na saída: {atopados}")

    def _anonimizar(self, entrada: Path, **opcions) -> Path:
        saida = Path(ruta_saida_por_defecto(str(entrada)))
        anonimizar_e_gardar(str(entrada), str(saida), self.rexistro, **opcions)
        return saida


def _todo_o_zip(ruta) -> str:
    with zipfile.ZipFile(ruta) as zf:
        return "\n".join(zf.read(n).decode("utf-8", errors="ignore") for n in zf.namelist())


TEXTO = ("Documento xerado desde C:\\Users\\AntiaVarela\\Documents\\demanda.docx e copiado "
         "a /home/lcastineira/expedientes/ e a \\\\SERVIDOR01\\usuarios\\bsalcedo\\escritos.")


class TestFormatos(_Base):
    def test_txt(self):
        entrada = self.dir / "nota.txt"
        entrada.write_text(TEXTO + "\n", encoding="utf-8")
        saida = self._anonimizar(entrada, copia_md=True)
        texto = saida.read_text(encoding="utf-8")
        self.assertSenUsuarios(texto)
        self.assertIn("[USUARIO]", texto)
        self.assertIn("Documents\\demanda.docx", texto)  # o resto da ruta queda
        self.assertSenUsuarios(Path(str(saida) + ".md").read_text(encoding="utf-8"))

    def test_docx(self):
        import docx

        entrada = self.dir / "escrito.docx"
        documento = docx.Document()
        documento.add_paragraph("Escrito de proba.")
        documento.add_paragraph(TEXTO)
        documento.save(str(entrada))
        saida = self._anonimizar(entrada)
        self.assertSenUsuarios(_todo_o_zip(saida))

    def test_pdf(self):
        import fitz

        entrada = self.dir / "escrito.pdf"
        documento = fitz.open()
        paxina = documento.new_page()
        paxina.insert_text((50, 80), "Escrito de proba.", fontsize=11)
        paxina.insert_text((50, 110), r"Orixe: C:\Users\AntiaVarela\Documents\demanda.docx", fontsize=9)
        paxina.insert_text((50, 140), "Copia: /home/lcastineira/expedientes/2026", fontsize=9)
        documento.save(str(entrada))
        documento.close()
        saida = self._anonimizar(entrada)
        with fitz.open(str(saida)) as resultado:
            texto = "\n".join(p.get_text() for p in resultado)
        self.assertSenUsuarios(texto)
        self.assertSenUsuarios(saida.read_bytes().decode("latin-1"))

    def test_cela_csv(self):
        entrada = self.dir / "rexistro.csv"
        entrada.write_text("Documento;Ruta\nDemanda;C:\\Users\\AntiaVarela\\Documents\\demanda.docx\n"
                           "Acta;/home/lcastineira/acta.pdf\n", encoding="utf-8")
        saida = self._anonimizar(entrada, copia_md=True)
        self.assertSenUsuarios(saida.read_text(encoding="utf-8"))
        self.assertSenUsuarios(Path(str(saida) + ".md").read_text(encoding="utf-8"))

    def test_cela_xlsx(self):
        import openpyxl

        entrada = self.dir / "rexistro.xlsx"
        libro = openpyxl.Workbook()
        folla = libro.active
        folla.append(["Documento", "Ruta"])
        folla.append(["Demanda", r"C:\Users\AntiaVarela\Documents\demanda.docx"])
        folla.append(["Acta", r"\\SERVIDOR01\usuarios\bsalcedo\acta.pdf"])
        libro.save(str(entrada))
        saida = self._anonimizar(entrada, copia_md=True)
        self.assertSenUsuarios(_todo_o_zip(saida))
        self.assertSenUsuarios(Path(str(saida) + ".md").read_text(encoding="utf-8"))
        self.assertIn("[USUARIO]", openpyxl.load_workbook(saida).active["B2"].value)


if __name__ == "__main__":
    unittest.main()
