"""Reductor de tokens anonimizando follas de cálculo (.csv, .xlsx, .ods):
pasan por `follas_anonimizadas` (cela a cela, columnas de dato persoal pola
cabeceira) e o .md sae de `follas_anonimizadas.markdown`. Nunca se escribe
o `.csv` á parte das follas grandes anonimizando.

Datos inventados. Cada proba busca os datos orixinais en TODA a saída: os
nomes e o contido de todos os ficheiros do cartafol de saída (e que ao
lado do orixinal non quede nada novo)."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from anonimizador import conversor, follas_anonimizadas, formatos, idioma
from anonimizador.registry import RexistroCorrespondencias
from test_fugas_follas import ANTIA, BRAIS, DNI_ANTIA, DNI_XOAN, SENSIBLES, XOAN, _libro_con_escondites


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.raiz = self.dir / "expediente"
        self.raiz.mkdir()
        self.saida = self.dir / "saida"
        self.rexistro = RexistroCorrespondencias(str(self.dir / "rexistro"))

    def tearDown(self):
        self._tmp.cleanup()

    def _converter(self, entrada=None, **opcions):
        return conversor.converter(str(entrada or self.raiz), anonimizar=True, rexistro=self.rexistro,
                                   saida=str(self.saida), **opcions)

    def _toda_a_saida(self) -> str:
        partes = []
        for ruta in sorted(self.saida.rglob("*")):
            partes.append(str(ruta.relative_to(self.saida)))
            if ruta.is_file():
                partes.append(ruta.read_bytes().decode("utf-8", errors="ignore"))
        return "\n".join(partes)

    def assertSenFugas(self, contido: str, sensibles=SENSIBLES):
        atopados = [s for s in sensibles if s.lower() in contido.lower()]
        self.assertEqual(atopados, [], f"datos orixinais na saída: {atopados}")

    def assertNadaNovoNaEntrada(self, nomes: set):
        self.assertEqual({p.name for p in self.raiz.rglob("*")}, nomes)


class TestCsv(_Base):
    def test_csv_anonimizado(self):
        (self.raiz / f"{ANTIA}.csv").write_text(
            f"Nombre;DNI;Ciudad;Observaciones\n{ANTIA};{DNI_ANTIA};Vigo;Llamar a {BRAIS}\n"
            f"{XOAN};{DNI_XOAN};Lugo;\n", encoding="utf-8")
        resultado = self._converter()
        self.assertEqual(resultado.omitidos, [])
        self.assertEqual(len(resultado.saidas), 1)
        todo = self._toda_a_saida()
        self.assertSenFugas(todo)
        self.assertIn("anonimizado: si", todo)
        self.assertIn("| Nombre | DNI | Ciudad | Observaciones |", todo)
        self.assertIn("Vigo", todo)
        self.assertIn("PERSOA_", todo)
        self.assertNadaNovoNaEntrada({f"{ANTIA}.csv"})

    def test_folla_grande_sen_csv_aparte(self):
        filas = "".join(f"{ANTIA if i == 3 else 'Cliente ' + str(i)};{i}\n" for i in range(600))
        (self.raiz / "libro.csv").write_text("Nombre;Importe\n" + filas, encoding="utf-8")
        resultado = self._converter(csv_aparte=True)
        self.assertEqual(resultado.omitidos, [])
        self.assertEqual(resultado.csv, [])
        self.assertEqual([p for p in self.saida.rglob("*.csv")], [])
        self.assertNadaNovoNaEntrada({"libro.csv"})
        md = self._toda_a_saida()
        self.assertSenFugas(md)
        self.assertIn("| Cliente 599 | 599 |", md)  # a táboa vai enteira no .md
        avisos = " ".join(resultado.avisos["libro.csv"])
        self.assertIn("601", avisos)  # coa cabeceira, coma `formatos.follas`

    def test_un_so_md(self):
        (self.raiz / "a.csv").write_text(f"Nombre;DNI\n{ANTIA};{DNI_ANTIA}\n", encoding="utf-8")
        _libro_con_escondites(self.raiz / "b.xlsx")
        resultado = self._converter(un_so_md=True)
        self.assertEqual(resultado.omitidos, [])
        self.assertSenFugas(self._toda_a_saida())


class TestXlsx(_Base):
    def test_xlsx_con_escondites(self):
        _libro_con_escondites(self.raiz / "clientes.xlsx")
        resultado = self._converter()
        self.assertEqual(resultado.omitidos, [])
        todo = self._toda_a_saida()
        self.assertSenFugas(todo)
        self.assertIn("## Clientes", todo)
        self.assertIn("PERSOA_", todo)
        # Os avisos do que non vai (só cantidades): gráficos, ligazóns, fórmulas...
        avisos = resultado.avisos["clientes.xlsx"]
        self.assertIn(follas_anonimizadas.textos_avisos([("graficos", 1)])[0], avisos)
        self.assertSenFugas(" ".join(avisos))

    def test_sen_anonimizar_segue_formatos_follas(self):
        _libro_con_escondites(self.raiz / "clientes.xlsx")
        resultado = conversor.converter(str(self.raiz))
        md = (self.raiz / "clientes.xlsx.md").read_text(encoding="utf-8")
        self.assertIn("anonimizado: non", md)
        self.assertNotIn(f"Cónxuxe", md)  # follas agochadas fóra, coma sempre
        self.assertTrue(resultado.avisos["clientes.xlsx"])


class TestAvisosDoMd(_Base):
    """O Reductor non escribe ningunha folla, só o .md, e nel o agochado
    vese: os avisos non poden dicir que «segue agochado»."""

    def test_agochado_e_filtros_din_que_no_md_se_ve(self):
        libro = openpyxl.Workbook()
        for fila in (["Concepto", "Importe"], ["taxas", 180], ["marmelada de amorodo", 650]):
            libro.active.append(fila)
        libro.active.row_dimensions[3].hidden = True
        libro.active.auto_filter.ref = "A1:B3"
        libro.save(self.raiz / "contas.xlsx")

        resultado = self._converter()

        self.assertIn("marmelada de amorodo", self._toda_a_saida())
        avisos = resultado.avisos["contas.xlsx"]
        for codigo in ("agochado", "filtros"):
            for lingua in ("gl", "es"):  # os dous idiomas teñen texto propio
                self.assertNotEqual(idioma.t(f"follas.aviso_md.{codigo}", lingua, n=1),
                                    f"follas.aviso_md.{codigo}")
            self.assertIn(idioma.t(f"follas.aviso_md.{codigo}", n=1), avisos)
            # O texto do Anonimizador (fala do arquivo de saída) non sae aquí...
            do_arquivo = follas_anonimizadas.textos_avisos([(codigo, 1)])[0]
            self.assertNotIn(do_arquivo, avisos)
            # ...e alí segue sendo o de sempre.
            self.assertEqual(do_arquivo, idioma.t(f"follas.aviso.{codigo}", n=1))


class TestExtensions(unittest.TestCase):
    def test_follas_xa_non_son_so_sen_anonimizar(self):
        for extension in (".csv", ".xlsx"):
            self.assertNotIn(extension, formatos.EXTENSIONS_SO_SEN_ANONIMIZAR)
            self.assertIsNone(conversor._motivo_omision(f"a{extension}", True))
        for extension in (".pptx", ".odp", ".html", ".htm", ".eml"):
            self.assertIn(extension, formatos.EXTENSIONS_SO_SEN_ANONIMIZAR)
            self.assertEqual(conversor._motivo_omision(f"a{extension}", True), "sen_proba_de_fugas")


if __name__ == "__main__":
    unittest.main()
