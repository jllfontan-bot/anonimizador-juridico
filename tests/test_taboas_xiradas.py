"""Táboas xiradas (24/12/2026, FUGA): os rótulos na primeira columna e unha
persoa por columna. "Nombre" tomábase pola cabeceira da súa columna; os nomes,
á dereita, saían á vista ou co código doutra persoa. Datos inventados."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import re
import sys
import tempfile
import unittest
from pathlib import Path

import docx
import fitz
import openpyxl
from odf.opendocument import OpenDocumentText
from odf.table import Table, TableCell, TableRow
from odf.text import P

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import conversor, taboas_pdf
from anonimizador.registry import RexistroCorrespondencias


def _dni(n: int) -> str:
    return f"{n:08d}{'TRWAGMYFPDXBNJZSQVHLCKE'[n % 23]}"


# (nome, 1º apelido, 2º apelido, DNI). A última non está no INE.
XENTE = [("Manuel", "Ferrándiz", "Salcedo", _dni(30014811)), ("Lucía", "Otero", "Baamonde", _dni(30015928)),
         ("Xoán", "Carballeira", "Montoto", _dni(30017045)), ("Oyelaran", "Adewumbe", "Nkrumadze", _dni(30018162))]


def _apelidos(p):
    return f"{p[1]} {p[2]}"


def _enteiro(p):
    return " ".join(p[:3])


XIRADA = [["Nombre", *(p[0] for p in XENTE)], ["Apellidos", *map(_apelidos, XENTE)], ["DNI", *(p[3] for p in XENTE)]]


class _Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def converter(self, ruta: Path) -> str:
        rexistro = RexistroCorrespondencias(str(self.dir / f"rexistro-{ruta.name}"))
        resultado = conversor.converter(str(ruta), anonimizar=True, saida=str(self.dir / "saida"), rexistro=rexistro)
        self.assertEqual(resultado.omitidos, [])
        self.rexistro = rexistro
        return Path(resultado.saidas[0]).read_text(encoding="utf-8")

    def xlsx(self, *follas) -> str:
        libro = openpyxl.Workbook()
        libro.remove(libro.active)
        for n, filas in enumerate(follas):
            folla = libro.create_sheet(f"F{n}")
            for i, fila in enumerate(filas, 1):
                for j, valor in enumerate(fila, 1):
                    if valor is not None:
                        folla.cell(i, j, valor)
        ruta = self.dir / "libro.xlsx"
        libro.save(ruta)
        return self.converter(ruta)

    def csv(self, filas, separador=";") -> str:
        ruta = self.dir / "taboa.csv"
        ruta.write_text("\n".join(separador.join(v or "" for v in f) for f in filas), encoding="utf-8")
        return self.converter(ruta)

    def sen_fugas(self, texto: str, xente=XENTE) -> None:
        for p in xente:
            for dato in (*p[:3], p[3][:8]):
                self.assertNotIn(dato, texto)

    @staticmethod
    def filas(texto: str) -> dict:
        """rótulo -> celas da fila."""
        filas = {}
        for liña in texto.splitlines():
            if liña.startswith("| ") and "---" not in liña:
                celas = [c.strip() for c in liña.strip("|").split("|")]
                filas.setdefault(celas[0], celas[1:])
        return filas

    def unha_persoa_por_columna(self, texto: str, rotulos, n: int) -> None:
        filas = self.filas(texto)
        codigos = [c for c in filas[rotulos[0]] if c]
        self.assertEqual(len(set(codigos)), n, codigos)
        self.assertTrue(all(c.startswith("PERSOA_") for c in codigos), codigos)
        for rotulo in rotulos:
            self.assertEqual([c for c in filas[rotulo] if c], codigos, rotulo)


class TestTaboasXiradas(_Base):
    def test_unha_persoa_por_columna(self):
        for nome, converter in (("xlsx", self.xlsx), ("csv", self.csv)):
            with self.subTest(formato=nome):
                texto = converter(XIRADA)
                self.sen_fugas(texto)
                self.unha_persoa_por_columna(texto, ["Nombre", "Apellidos", "DNI"], 4)

    def test_o_nome_enteiro_vai_ao_rexistro_co_seu_dni(self):
        self.xlsx(XIRADA)
        for p in XENTE:
            codigo = self.rexistro._estado["dni_indice"][p[3]]
            self.assertIn(_enteiro(p), str(self.rexistro._estado["persoas"][codigo]))

    def test_variantes_dos_rotulos(self):
        for rotulos in (("NOMBRE:", "1º APELLIDO", "2º APELLIDO", "D.N.I."),
                        ("Nome", "Apelido1", "Apelido2", "NIF"),
                        ("Nombres", "Primer apellido", "Segundo apellido", "DNI/NIE")):
            with self.subTest(rotulos=rotulos):
                texto = self.xlsx([[r, *(p[i] for p in XENTE)] for i, r in enumerate(rotulos)])
                self.sen_fugas(texto)
                self.unha_persoa_por_columna(texto, rotulos, 4)

    def test_nome_enteiro_nunha_cela_con_outras_filas(self):
        texto = self.xlsx([["Datos", "Demandante", "Demandado", "Testigo", "Perito"],
                           ["Teléfono", "600111222", "600111333", "600111444", "600111555"],
                           ["Nombre y apellidos", *map(_enteiro, XENTE)],
                           ["Profesión", "abogada", "profesor", "médica", "perito"],
                           ["DNI", *(p[3] for p in XENTE)]])
        self.sen_fugas(texto)
        self.unha_persoa_por_columna(texto, ["Nombre y apellidos", "DNI"], 4)
        self.assertIn("| Datos | Demandante | Demandado | Testigo | Perito |", texto)
        self.assertIn("| Profesión | abogada | profesor | médica | perito |", texto)

    def test_un_so_rotulo_coñecido(self):
        texto = self.xlsx([["Nombre y apellidos", *map(_enteiro, XENTE[:3])], ["Edad", "40", "50", "60"]])
        self.sen_fugas(texto)
        self.unha_persoa_por_columna(texto, ["Nombre y apellidos"], 3)

    def test_titular_e_nif(self):
        texto = self.xlsx([["Titular", *map(_enteiro, XENTE[:2])], ["NIF", *(p[3] for p in XENTE[:2])]])
        self.sen_fugas(texto)
        self.unha_persoa_por_columna(texto, ["Titular", "NIF"], 2)


class TestFichas(_Base):
    def _codigos(self, texto: str) -> list:
        return re.findall(r"PERSOA_\d+", texto)

    def test_unha_ficha(self):
        texto = self.csv([[f[0], f[1]] for f in XIRADA])
        self.sen_fugas(texto)
        self.unha_persoa_por_columna(texto, ["Nombre", "Apellidos", "DNI"], 1)

    def test_fichas_seguidas_son_persoas_distintas(self):
        filas = []
        for titulo, p in zip(("DEMANDANTE", "DEMANDADO"), XENTE):
            filas += [[titulo], ["Nombre", p[0]], ["Apellidos", _apelidos(p)], ["DNI", p[3]], []]
        texto = self.xlsx(filas)
        self.sen_fugas(texto)
        codigos = self._codigos(texto)
        self.assertEqual(codigos, [codigos[0]] * 3 + [codigos[3]] * 3)
        self.assertNotEqual(codigos[0], codigos[3])

    def test_o_dni_da_ficha_seguinte_non_vai_coa_anterior(self):
        """A primeira ficha non ten DNI e na segunda vai diante do nome."""
        a, b = XENTE[:2]
        self.xlsx([["Nombre y apellidos", _enteiro(a)], ["Edad", "40"], [], [],
                   ["DNI", b[3]], ["Nombre y apellidos", _enteiro(b)]])
        codigo = self.rexistro._estado["dni_indice"][b[3]]
        self.assertNotIn(_enteiro(a), str(self.rexistro._estado["persoas"][codigo]))

    def test_dous_rotulos_por_fila(self):
        a, b = XENTE[:2]
        texto = self.xlsx([["Nombre", a[0], None, "Nombre", b[0]], ["Apellidos", _apelidos(a), None, "Apellidos", _apelidos(b)],
                           ["DNI", a[3], None, "DNI", b[3]]])
        self.sen_fugas(texto)
        codigos = self._codigos(texto)
        self.assertEqual(codigos, codigos[:2] * 3)
        self.assertEqual(len(set(codigos)), 2)

    def test_ficha_enriba_e_listaxe_debaixo(self):
        texto = self.xlsx([*([f[0], f[1]] for f in XIRADA), [], ["Nombre", "Apellidos", "DNI"],
                           *([p[0], _apelidos(p), p[3]] for p in XENTE[1:])])
        self.sen_fugas(texto)
        codigos = self._codigos(texto)
        self.assertEqual(len(set(codigos)), 4)
        self.assertEqual(codigos, [c for c in dict.fromkeys(codigos) for _ in range(3)])


class TestPdf(_Base):
    def test_taboa_xirada_con_liñas(self):
        documento = fitz.open()
        paxina = documento.new_page()
        for i, fila in enumerate(XIRADA):
            for j, valor in enumerate(fila[:4]):
                caixa = fitz.Rect(40 + 130 * j, 60 + 30 * i, 170 + 130 * j, 90 + 30 * i)
                paxina.draw_rect(caixa)
                paxina.insert_text((caixa.x0 + 4, caixa.y0 + 19), valor, fontsize=9)
        ruta = self.dir / "ficha.pdf"
        documento.save(ruta)
        documento.close()
        texto = self.converter(ruta)
        self.sen_fugas(texto, XENTE[:3])
        codigos = re.findall(r"PERSOA_\d+", texto)
        self.assertEqual({codigos.count(c) for c in codigos}, {3})
        self.assertEqual(len(set(codigos)), 3)


class TestDocumentos(_Base):
    """Word, ODT, texto e Markdown."""

    def _comprobar(self, ruta: Path) -> None:
        texto = self.converter(ruta)
        self.sen_fugas(texto)
        codigos = re.findall(r"PERSOA_\d+", texto)
        self.assertEqual(codigos, codigos[:4] * 3)
        self.assertEqual(len(set(codigos)), 4)

    def test_docx(self):
        documento = docx.Document()
        documento.add_paragraph("Datos das partes:")
        taboa = documento.add_table(4, 5)
        taboa.cell(0, 0).merge(taboa.cell(0, 4)).text = "Intervenientes"
        for i, fila in enumerate(XIRADA, 1):
            for j, valor in enumerate(fila):
                taboa.cell(i, j).text = valor
        ruta = self.dir / "partes.docx"
        documento.save(ruta)
        self._comprobar(ruta)

    def test_odt(self):
        documento = OpenDocumentText()
        documento.text.addElement(P(text="Datos das partes:"))
        taboa = Table(name="T")
        for fila in XIRADA:
            fila_odt = TableRow()
            for valor in fila:
                cela = TableCell()
                cela.addElement(P(text=valor))
                fila_odt.addElement(cela)
            taboa.addElement(fila_odt)
        documento.text.addElement(taboa)
        ruta = self.dir / "partes.odt"
        documento.save(str(ruta))
        self._comprobar(ruta)

    def test_markdown_e_texto(self):
        liñas = ["| " + " | ".join(f) + " |" for f in XIRADA]
        liñas.insert(1, "|" + "---|" * 5)
        for nome, texto in (("a.md", "\n".join(liñas)), ("a.txt", "\n".join("\t".join(f) for f in XIRADA))):
            with self.subTest(ficheiro=nome):
                (self.dir / nome).write_text(texto, encoding="utf-8")
                self._comprobar(self.dir / nome)


class TestTaboasNormaisDeWord(_Base):
    """FUGA (24/12/2026): as táboas de Word e ODT ían ao NER coma prosa e en
    "Nombre | Apellidos | DNI" quedaban nomes á vista, sen aviso."""

    def docx(self, filas, antes: str = "", nome: str = "taboa.docx") -> str:
        documento = docx.Document()
        if antes:
            documento.add_paragraph(antes)
        taboa = documento.add_table(len(filas), len(filas[0]))
        for i, fila in enumerate(filas):
            for j, valor in enumerate(fila):
                taboa.cell(i, j).text = valor
        documento.save(self.dir / nome)
        return self.converter(self.dir / nome)

    def codigos_por_fila(self, texto: str) -> list:
        filas = [re.findall(r"PERSOA_\d+", l) for l in texto.splitlines() if l.startswith("|")]
        return [f for f in filas if f]

    NORMAL = [["Nombre", "Apellidos", "DNI"], *([p[0], _apelidos(p), p[3]] for p in XENTE)]

    def test_unha_persoa_por_fila(self):
        texto = self.docx(self.NORMAL)
        self.sen_fugas(texto)
        self.assertIn("| Nombre | Apellidos | DNI |", texto)
        filas = self.codigos_por_fila(texto)
        self.assertEqual([len(f) for f in filas], [3] * 4)
        self.assertEqual([len(set(f)) for f in filas], [1] * 4)
        self.assertEqual(len({f[0] for f in filas}), 4)

    def test_odt(self):
        documento = OpenDocumentText()
        taboa = Table(name="T")
        for fila in self.NORMAL:
            fila_odt = TableRow()
            for valor in fila:
                cela = TableCell()
                cela.addElement(P(text=valor))
                fila_odt.addElement(cela)
            taboa.addElement(fila_odt)
        documento.text.addElement(taboa)
        documento.save(str(self.dir / "t.odt"))
        texto = self.converter(self.dir / "t.odt")
        self.sen_fugas(texto)
        self.assertEqual([len(set(f)) for f in self.codigos_por_fila(texto)], [1] * 4)

    def test_mesmo_codigo_na_prosa_e_na_taboa(self):
        for nome, filas in (("a.docx", self.NORMAL),
                            ("b.docx", [["Apellidos y nombre", "DNI"], *([f"{_apelidos(p)}, {p[0]}", p[3]] for p in XENTE)])):
            with self.subTest(ficheiro=nome):
                texto = self.docx(filas, f"Comparece don {_enteiro(XENTE[0])} ante el juzgado.", nome)
                self.sen_fugas(texto)
                prosa = re.search(r"Comparece don (PERSOA_\d+)", texto).group(1)
                self.assertEqual(set(self.codigos_por_fila(texto)[0]), {prosa})

    def test_titulo_enriba_e_columnas_separadas(self):
        texto = self.docx([["INTERVINIENTES", "", ""], ["Nombre", "Edad", "Apellidos"],
                           *([p[0], "40", _apelidos(p)] for p in XENTE)])
        self.sen_fugas(texto)
        self.assertEqual([len(set(f)) for f in self.codigos_por_fila(texto)], [1] * 4)
        self.assertIn("INTERVINIENTES", texto)

    def test_duas_persoas_por_fila(self):
        a, b, c, d = XENTE
        texto = self.docx([["Nombre y apellidos", "DNI", "Persona interesada", "NIF"],
                           [_enteiro(a), a[3], _enteiro(b), b[3]], [_enteiro(c), c[3], _enteiro(d), d[3]]])
        self.sen_fugas(texto)
        for fila in self.codigos_por_fila(texto):
            self.assertEqual((fila[0], fila[2]), (fila[1], fila[3]))
            self.assertNotEqual(fila[0], fila[2])

    def test_varias_persoas_nunha_cela(self):
        a, b = XENTE[:2]
        texto = self.docx([["Nombre y apellidos", "DNI"], [f"{_enteiro(a)}\n{_enteiro(b)}", f"{a[3]}\n{b[3]}"],
                           [_enteiro(XENTE[2]), XENTE[2][3]]])
        self.sen_fugas(texto, XENTE[:3])
        codigos = self.codigos_por_fila(texto)[0]
        self.assertEqual(codigos[:2], codigos[2:])
        self.assertEqual(self.rexistro._estado["dni_indice"].keys(), {p[3] for p in XENTE[:3]})

    def test_sen_cabeceira(self):
        texto = self.docx(self.NORMAL[1:4])
        self.sen_fugas(texto, XENTE[:3])
        self.assertEqual([len(set(f)) for f in self.codigos_por_fila(texto)], [1] * 3)

    def test_subtitulos_e_cabeceira_repetida_quedan(self):
        cabeceira = ["Apellidos y nombre", "DNI"]
        texto = self.docx([cabeceira, ["ADMITIDOS", ""], [f"{_apelidos(XENTE[0])}, {XENTE[0][0]}", XENTE[0][3]],
                           cabeceira, ["EXCLUIDOS", ""], [f"{_apelidos(XENTE[3])}, {XENTE[3][0]}", XENTE[3][3]]])
        self.sen_fugas(texto)
        self.assertEqual(texto.count("| Apellidos y nombre | DNI |"), 2)
        self.assertIn("ADMITIDOS", texto)
        self.assertIn("EXCLUIDOS", texto)

    def test_taboa_dentro_doutra(self):
        documento = docx.Document()
        fóra = documento.add_table(1, 2)
        fóra.cell(0, 0).text = "Listaxe"
        dentro = fóra.cell(0, 1).add_table(5, 3)
        for i, fila in enumerate(self.NORMAL):
            for j, valor in enumerate(fila):
                dentro.cell(i, j).text = valor
        documento.save(self.dir / "aniñada.docx")
        self.sen_fugas(self.converter(self.dir / "aniñada.docx"))

    def test_apelidos_que_parecen_outra_cousa(self):
        """Formas vistas ao medir con táboas publicadas (24/12/2026); os nomes son inventados."""
        texto = self.docx([["Apellidos, nombre", "NIF"], ["EL HADRI BENSALEM, SALMINA", "****6054*"],
                           ["PÉREZ LÓPEZ, ANA", "****3186*"]])
        for dato in ("HADRI", "BENSALEM", "SALMINA", "PÉREZ", "6054", "3186"):
            self.assertNotIn(dato, texto)

    def test_varios_titulares_partidos_en_liñas(self):
        texto = self.docx([["Titular", "Orixe"], ["Ramiro Seivane Loureda, Delfín\nBarcia Loureda, Anxo Pardo\nMato", "Río Lobeira"],
                           ["Ana Pérez Ruiz", "Río Fervenza"]])
        for dato in ("Seivane", "Barcia", "Pardo", "Mato", "Pérez"):
            self.assertNotIn(dato, texto)
        self.assertIn("Río Lobeira", texto)

    def test_entidades_e_palabras_soltas_quedan(self):
        texto = self.docx([["Solicitante", "Servizo activo", "Persoa responsable"],
                           ["Confraría de Pescadores de Cedeira", "Si", "Descoñecida"], ["Coop. O Rodo", "Si", "Descoñecida"],
                           ["Ana Pérez Ruiz", "Si", "Descoñecida"]])
        for dato in ("Confraría de Pescadores de Cedeira", "Coop. O Rodo", "| Si |", "Descoñecida"):
            self.assertIn(dato, texto)
        self.assertNotIn("Pérez", texto)

    def test_formulario_en_branco(self):
        texto = self.docx([["PRIMER APELLIDO:", "SEGUNDO APELLIDO:"], ["NOMBRE:", "CUERPO:"], ["DNI:", "FECHA:"]])
        self.assertNotIn("PERSOA_", texto)

    def test_o_que_non_son_persoas_non_se_tapa(self):
        for n, filas in enumerate((
                [["Nombre", "Descripción", "Precio"], ["Mesa", "De roble", "300"], ["Silla", "De pino", "50"]],
                [["Concello", "Provincia"], ["Santiago de Compostela", "A Coruña"], ["Lugo", "Lugo"], ["Vigo", "Pontevedra"]],
                [["Hecho", "Prueba"], ["Contrato de arrendamiento", "Documento 1"], ["Impago de rentas", "Documento 2"]])):
            with self.subTest(taboa=filas[0]):
                texto = self.docx(filas, nome=f"{n}.docx")
                for fila in filas:
                    self.assertIn("| " + " | ".join(fila) + " |", texto)


class TestTaboasNormaisSenCambios(unittest.TestCase):
    """O que NON é unha táboa xirada segue o camiño de sempre."""

    def _xirada(self, filas) -> bool:
        return bool(taboas_pdf.celas_xiradas([(i, dict(enumerate(f))) for i, f in enumerate(filas)])[0])

    def test_non_son_xiradas(self):
        datos = [[p[0], _apelidos(p), p[3]] for p in XENTE]
        casos = {
            "normal": [["Nombre", "Apellidos", "DNI"], *datos],
            "un nome por fila": [["Nombre y apellidos", "Cargo"], *([_enteiro(p), "Perito"] for p in XENTE)],
            "cabeceira repetida": [["Nombre", "Apellidos", "DNI"], *datos, ["Nombre", "Apellidos", "DNI"], *datos],
            "nome e concello": [["Nombre", "Concello"], ["Manuel", "Santiago"], ["Lucía", "Lugo"]],
            "tipo de documento": [["Tipo", "Número", "Nombre"], ["DNI", XENTE[0][3], _enteiro(XENTE[0])],
                                  ["NIE", "X1234567L", _enteiro(XENTE[1])], ["Pasaporte", "AAB123456", _enteiro(XENTE[2])]],
            "relación": [["Relación", "Nombre", "DNI"], ["Interesado", _enteiro(XENTE[0]), XENTE[0][3]],
                         ["Titular", _enteiro(XENTE[1]), XENTE[1][3]], ["Solicitante", _enteiro(XENTE[2]), XENTE[2][3]]],
            "dicionario de datos": [["Campo", "Tipo"], ["Nombre", "texto"], ["Apellidos", "texto"], ["DNI", "alfanumérico"]],
            "produto": [["Nombre", "Mesa de roble"], ["Color", "Nogal"], ["Precio", "300"]],
        }
        for nome, filas in casos.items():
            with self.subTest(caso=nome):
                self.assertFalse(self._xirada(filas))

    def test_miles_de_filas_sen_demora(self):
        import time

        filas = [["Nombre", "Apellidos", "DNI"]] + [[p[0], _apelidos(p), p[3]] for p in XENTE] * 10_000
        inicio = time.monotonic()
        self.assertFalse(self._xirada(filas))
        self.assertLess(time.monotonic() - inicio, 5)


if __name__ == "__main__":
    unittest.main()
