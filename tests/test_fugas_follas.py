"""Follas de cálculo (.csv e .xlsx) no anonimizador: saen co MESMO formato e
sen ningún dato orixinal en ningunha parte do arquivo.

Antes un `.csv` entraba coma texto plano e saía coma `.anonimizado.txt`, e
un `.xlsx` nin se lía (UnicodeDecodeError). Agora `follas_anonimizadas`
trata cada cela coma un tramo do texto e escribe a folla de novo.

Cada test constrúe un arquivo SINTÉTICO (datos inventados, nunca reais),
anonimízao co pipeline completo e busca os datos orixinais en TODO o
arquivo de saída: no .csv, en todo o texto; no .xlsx, en todas as partes
do paquete (XML, relacións e calquera outra), non só nas celas -- os
escondites do .xlsx (`formatos/ESCONDITES.md`) están xustamente fóra
delas."""
import os

# Estas probas escribíronse coa interface e os códigos en galego (PERSOA_...).
os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import csv
import io
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.packaging.custom import StringProperty
from openpyxl.styles import Font, PatternFill
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import follas_anonimizadas
from anonimizador.pipeline import (
    anonimizar_e_gardar,
    anonimizar_e_gardar_detallado,
    anonimizar_zip,
    gardar_documento_estruturado,
    listar_ficheiros_soportados,
    ruta_saida_por_defecto,
)
from anonimizador.lectura import cargar_documento_estruturado
from anonimizador.registry import RexistroCorrespondencias

# Datos inventados. Calquera destes anacos no arquivo de saída é unha fuga.
ANTIA = "Antía Varela Doval"
BRAIS = "Brais Salcedo Roel"
XOAN = "Xoán Pereiro Lago"
DNI_ANTIA = "12345678Z"
DNI_XOAN = "87654321X"
CORREO = "antia.varela@example.com"
SENSIBLES = (
    "Antía", "Varela", "Doval", "Brais", "Salcedo", "Roel", "Xoán", "Pereiro",
    DNI_ANTIA, DNI_XOAN, "antia.varela", "AntiaVarela", "Bufete Doval", "Lourenza Castiñeira",
)


def _todo_o_paquete(ruta) -> str:
    """Todas as partes do .xlsx (XML, relacións, binarios), decodificadas."""
    with zipfile.ZipFile(ruta) as zf:
        return "\n".join(f"### {nome}\n" + zf.read(nome).decode("utf-8", errors="ignore") for nome in zf.namelist())


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.rexistro = RexistroCorrespondencias(str(self.dir / "rexistro"))

    def tearDown(self):
        self._tmp.cleanup()

    def assertSenFugas(self, contido: str, sensibles=SENSIBLES):
        atopados = [s for s in sensibles if s.lower() in contido.lower()]
        self.assertEqual(atopados, [], f"datos orixinais na saída: {atopados}")

    def _anonimizar(self, entrada: Path, **opcions) -> Path:
        saida = Path(ruta_saida_por_defecto(str(entrada)))
        anonimizar_e_gardar(str(entrada), str(saida), self.rexistro, **opcions)
        return saida


# -- .csv ----------------------------------------------------------------------

class TestCsv(_Base):
    def _csv(self, nome: str, texto: str, codificacion: str = "utf-8") -> Path:
        ruta = self.dir / nome
        ruta.write_bytes(texto.encode(codificacion))
        return ruta

    def test_csv_sae_coma_csv_coas_mesmas_filas_e_columnas(self):
        entrada = self._csv("clientes.csv", (
            "Nombre;DNI;Ciudad;Observaciones\r\n"
            f"{ANTIA};{DNI_ANTIA};Vigo;Llamar a {BRAIS} por la tarde\r\n"
            f'{XOAN};{DNI_XOAN};Lugo;"Escribir a {CORREO}; urgente\r\nsegunda liña"\r\n'
            ";;;\r\n"
            "Total;;2;\r\n"
        ))
        saida = self._anonimizar(entrada)
        self.assertEqual(saida.name, "clientes.anonimizado.csv")
        self.assertFalse((self.dir / "clientes.anonimizado.txt").exists())
        texto = saida.read_bytes().decode("utf-8")
        self.assertSenFugas(texto)
        orixinais = list(csv.reader(io.StringIO(entrada.read_text(encoding="utf-8"), newline=""), delimiter=";"))
        filas = list(csv.reader(io.StringIO(texto, newline=""), delimiter=";"))
        self.assertEqual([len(f) for f in filas], [len(f) for f in orixinais])
        self.assertEqual(filas[0], ["Nombre", "DNI", "Ciudad", "Observaciones"])
        self.assertTrue(filas[1][0].startswith("PERSOA_"))
        self.assertEqual(filas[1][2], "Vigo")
        self.assertIn("PERSOA_", filas[1][3])
        self.assertEqual(filas[3], ["", "", "", ""])
        self.assertEqual(filas[4], ["Total", "", "2", ""])
        self.assertIn("segunda liña", filas[2][3])  # a cela con salto segue sendo unha soa cela
        self.assertIn("\r\n", texto)  # mesmo fin de liña

    def test_csv_cp1252_e_coma(self):
        entrada = self._csv("lista.csv", f"Nome,Teléfono\n{ANTIA},600123456\n{BRAIS},\n", "cp1252")
        saida = self._anonimizar(entrada)
        texto = saida.read_bytes().decode("cp1252")
        self.assertSenFugas(texto)
        self.assertEqual(texto.splitlines()[0], "Nome,Teléfono")
        self.assertEqual(len(texto.splitlines()), 3)

    def test_apelidos_e_nome_en_columnas_distintas(self):
        """Columnas de dato persoal pola cabeceira (coma nas táboas dos PDF):
        un nome de pía só nunha cela tamén se tapa."""
        entrada = self._csv("socios.csv", (
            "Primer apellido;Segundo apellido;Nombre;Cuota\n"
            "Varela;Doval;Antía;30\n"
            "Pereiro;Lago;Xoán;30\n"
        ))
        texto = self._anonimizar(entrada).read_text(encoding="utf-8")
        self.assertSenFugas(texto)
        filas = list(csv.reader(io.StringIO(texto), delimiter=";"))
        self.assertEqual(filas[0], ["Primer apellido", "Segundo apellido", "Nombre", "Cuota"])
        self.assertEqual([f[3] for f in filas[1:]], ["30", "30"])

    def test_copia_markdown_tamén_sen_fugas(self):
        entrada = self._csv("c.csv", f"Nombre;DNI\n{ANTIA};{DNI_ANTIA}\n")
        saida = self._anonimizar(entrada, copia_md=True)
        md = Path(str(saida) + ".md").read_text(encoding="utf-8")
        self.assertSenFugas(md)
        self.assertIn("| Nombre | DNI |", md)

    def test_texto_editado_na_revision(self):
        """A revisión pode editar o texto: entra cela a cela; se a estrutura
        xa non casa, ValueError (a web garda entón coas substitucións)."""
        entrada = self._csv("e.csv", f"Nombre;Nota\n{ANTIA};ver Lourenza Castiñeira\n")
        texto, contexto = cargar_documento_estruturado(str(entrada))
        saida = self.dir / "e.anonimizado.csv"
        editado = "Nombre\tNota\nPERSOA_000009\tver [OUTRA]"
        gardar_documento_estruturado(contexto, editado, str(saida))
        self.assertEqual(saida.read_text(encoding="utf-8"), "Nombre;Nota\nPERSOA_000009;ver [OUTRA]\n")
        with self.assertRaises(ValueError):
            gardar_documento_estruturado(contexto, editado + "\nunha liña máis", str(saida))
        with self.assertRaises(ValueError):
            gardar_documento_estruturado(contexto, editado.replace("\t", " "), str(saida))

    def test_csv_dentro_dun_zip_e_nun_cartafol(self):
        (self.dir / "exp").mkdir()
        (self.dir / "exp" / "datos.csv").write_text(f"Nombre;DNI\n{ANTIA};{DNI_ANTIA}\n", encoding="utf-8")
        soportados, _ = listar_ficheiros_soportados(str(self.dir / "exp"))
        self.assertEqual([Path(r).name for r in soportados], ["datos.csv"])

        entrada = self.dir / "exp.zip"
        with zipfile.ZipFile(entrada, "w") as zf:
            zf.write(self.dir / "exp" / "datos.csv", "datos.csv")
        saida = self.dir / "exp.anonimizado.zip"
        anonimizar_zip(str(entrada), str(saida), self.rexistro)
        with zipfile.ZipFile(saida) as zf:
            nomes = zf.namelist()
            self.assertIn("datos.anonimizado.csv", nomes)
            self.assertSenFugas(zf.read("datos.anonimizado.csv").decode("utf-8"))


class TestCsvWeb(_Base):
    """A interface web (modo automático e revisión) garda tamén un .csv."""

    def setUp(self):
        super().setUp()
        from anonimizador import web

        self.web = web
        web.SESIONS.clear()
        self.client = web.app.test_client()
        self.rexistro_dir = str(self.dir / "rexistro_web")
        self.entrada = self.dir / "clientes.csv"
        self.entrada.write_text(f"Nombre;DNI;Ciudad\n{ANTIA};{DNI_ANTIA};Vigo\n{XOAN};{DNI_XOAN};Lugo\n",
                                encoding="utf-8")

    def _comprobar_saida(self):
        saida = self.dir / "clientes.anonimizado.csv"
        self.assertTrue(saida.exists())
        self.assertFalse((self.dir / "clientes.anonimizado.txt").exists())
        texto = saida.read_text(encoding="utf-8")
        self.assertSenFugas(texto)
        self.assertEqual([len(f) for f in csv.reader(io.StringIO(texto), delimiter=";")], [3, 3, 3])

    def test_modo_automatico(self):
        resposta = self.client.post("/procesar", data={
            "ruta": str(self.entrada), "rexistro": self.rexistro_dir, "modo": "automatico"})
        self.assertEqual(resposta.status_code, 200)
        self._comprobar_saida()

    def test_revision_confirmada(self):
        resposta = self.client.post("/procesar", data={"ruta": str(self.entrada), "rexistro": self.rexistro_dir},
                                    follow_redirects=True)
        sid = resposta.request.path.rsplit("/", 1)[-1]
        self.assertIn(sid, self.web.SESIONS)
        persoas = [p["codigo"] for p in self.web.SESIONS[sid]["informe"]["persoas"]]
        resposta = self.client.post(f"/revisar/{sid}/confirmar", data={
            "rexistro_dir": self.rexistro_dir, "decisions_v2": "1", "anonimizar": persoas})
        self.assertEqual(resposta.status_code, 200)
        self._comprobar_saida()


# -- .xlsx ---------------------------------------------------------------------

def _inxectar(ruta: Path, cambios: dict, novas: dict) -> None:
    """Reescribe o .xlsx cambiando partes (`cambios`: nome -> función sobre
    o texto) e engadindo outras (`novas`: nome -> texto). Para os
    escondites que openpyxl non sabe escribir."""
    with zipfile.ZipFile(ruta) as zf:
        partes = {n: zf.read(n) for n in zf.namelist()}
    for nome, funcion in cambios.items():
        partes[nome] = funcion(partes[nome].decode("utf-8")).encode("utf-8")
    for nome, texto in novas.items():
        partes[nome] = texto.encode("utf-8")
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as zf:
        for nome, datos in partes.items():
            zf.writestr(nome, datos)


_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _libro_con_escondites(ruta: Path) -> None:
    libro = openpyxl.Workbook()
    folla = libro.active
    folla.title = "Clientes"
    folla.append(["Nombre", "DNI", "Importe", "Correo", "Nota"])
    folla.append([ANTIA, DNI_ANTIA, 120.5, CORREO, f"Contactar con {BRAIS}"])
    folla.append([XOAN, DNI_XOAN, 80, None, None])
    folla["A1"].font = Font(bold=True)
    folla["A1"].fill = PatternFill("solid", fgColor="FFFF00")
    folla["C2"].number_format = "#,##0.00"
    folla["C3"].number_format = '0" Antía Varela"'  # texto literal no formato
    folla["C4"] = "=SUM(C2:C3)"  # fórmula segura: queda
    folla["B5"] = f'="{ANTIA}"'  # texto literal: fóra a fórmula
    folla["B6"] = "=A2&\" \"&B2"  # leva texto literal; valor gardado inxectado despois
    folla["B7"] = "=Persoal!A1"  # outra folla
    folla["B8"] = "=Responsable"  # nome definido
    folla["B9"] = '=CELL("filename")'
    folla["A10"] = "ligazón"
    folla["A10"].hyperlink = f"mailto:{CORREO}"
    folla["A11"] = "=Brais Salcedo Roel"  # texto que parece fórmula pero é texto (inxectado)
    folla["E3"].comment = Comment(f"Revisar con {BRAIS}", XOAN)
    folla.row_dimensions[3].hidden = True  # fila agochada
    folla.column_dimensions["D"].hidden = True  # columna agochada
    folla.column_dimensions["A"].width = 30
    folla.merge_cells("A12:C12")
    folla["A12"] = f"Responsable: {XOAN}"
    folla.freeze_panes = "A2"
    folla.oddHeader.center.text = f"Expediente de {ANTIA}"
    folla.oddFooter.left.text = "Bufete Doval"
    validacion = DataValidation(type="list", formula1=f'"{ANTIA},{BRAIS}"', prompt=f"Pregunta a {XOAN}",
                                promptTitle="Bufete Doval", error=f"Só {ANTIA}")
    folla.add_data_validation(validacion)
    validacion.add("F2:F5")
    folla.conditional_formatting.add("A2:A5", FormulaRule(formula=[f'$A2="{BRAIS}"'], fill=PatternFill("solid", fgColor="FF0000")))
    folla.auto_filter.ref = "A1:E3"
    folla.auto_filter.add_filter_column(0, [ANTIA])
    folla.print_title_rows = "1:1"

    grafico = BarChart()
    grafico.title = f"Importes de {ANTIA}"
    grafico.add_data(Reference(folla, min_col=3, min_row=1, max_row=3), titles_from_data=True)
    grafico.set_categories(Reference(folla, min_col=1, min_row=2, max_row=3))
    folla.add_chart(grafico, "H2")

    agochada = libro.create_sheet(BRAIS)  # nome da folla cun nome de persoa
    agochada.sheet_state = "hidden"
    agochada.append(["Nombre", "DNI"])
    agochada.append([BRAIS, "11223344B"])
    moi_agochada = libro.create_sheet("Persoal")
    moi_agochada.sheet_state = "veryHidden"
    moi_agochada["A1"] = f"Cónxuxe: {ANTIA}"
    moi_agochada["A2"] = 600123456  # teléfono gardado coma número

    libro.defined_names["Responsable"] = DefinedName("Responsable", attr_text=f'"{XOAN}"')
    libro.properties.creator = XOAN
    libro.properties.lastModifiedBy = BRAIS
    libro.properties.title = f"Clientes de {ANTIA}"
    libro.properties.subject = ANTIA
    libro.properties.keywords = BRAIS
    libro.properties.description = f"Notas de {XOAN}"
    libro.properties.category = "Bufete Doval"
    libro.custom_doc_props.append(StringProperty(name="Cliente", value=ANTIA))
    libro.save(str(ruta))

    def con_valores_gardados(xml: str) -> str:
        xml = xml.replace('<c r="B6"><f>A2&amp;" "&amp;B2</f><v></v></c>',
                          f'<c r="B6" t="str"><f>A2&amp;" "&amp;B2</f><v>{ANTIA} {DNI_ANTIA}</v></c>')
        xml = xml.replace('<c r="B9"><f>CELL("filename")</f><v></v></c>',
                          '<c r="B9" t="str"><f>CELL("filename")</f><v>C:\\Users\\AntiaVarela\\[c.xlsx]Clientes</v></c>')
        return re.sub(r'<c r="A11"[^>]*>.*?</c>',
                      f'<c r="A11" t="inlineStr"><is><t>={BRAIS}</t></is></c>', xml)

    def con_partes_novas(rels: str) -> str:
        return rels.replace("</Relationships>", (
            '<Relationship Id="rIdP1" Type="http://schemas.microsoft.com/office/2017/10/relationships/person" '
            'Target="persons/person.xml"/>'
            '<Relationship Id="rIdE1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'externalLink" Target="externalLinks/externalLink1.xml"/></Relationships>'))

    def con_empresa(app: str) -> str:
        return app.replace("</Properties>", "<Company>Bufete Doval</Company><Manager>Lourenza Castiñeira</Manager>"
                                            "</Properties>")

    _inxectar(ruta, {
        "xl/worksheets/sheet1.xml": con_valores_gardados,
        "xl/_rels/workbook.xml.rels": con_partes_novas,
        "docProps/app.xml": con_empresa,
    }, {
        "xl/persons/person.xml": (
            '<personList xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments">'
            f'<person displayName="{XOAN}" id="{{1}}" userId="{CORREO}" providerId="AD"/></personList>'),
        "xl/threadedComments/threadedComment1.xml": (
            '<ThreadedComments xmlns="http://schemas.microsoft.com/office/spreadsheetml/2018/threadedcomments">'
            f'<threadedComment ref="E3" id="{{2}}" personId="{{1}}"><text>Fala con {BRAIS}</text>'
            '</threadedComment></ThreadedComments>'),
        "xl/externalLinks/externalLink1.xml": f'<externalLink {_NS}><externalBook/></externalLink>',
        "xl/externalLinks/_rels/externalLink1.xml.rels": (
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
            'externalLinkPath" Target="file:///C:/Users/AntiaVarela/clientes.xlsx" TargetMode="External"/>'
            '</Relationships>'),
    })


class TestXlsx(_Base):
    def setUp(self):
        super().setUp()
        self.entrada = self.dir / "clientes.xlsx"
        _libro_con_escondites(self.entrada)
        # O arquivo de proba leva de verdade os escondites (se non, o test non proba nada).
        orixinal = _todo_o_paquete(self.entrada)
        for anaco in ("Bufete Doval", "AntiaVarela", "Pregunta a", "Expediente de", "Revisar con", "Fala con",
                      "Importes de", "displayName", "Lourenza", "<definedName", "Cliente", "veryHidden"):
            self.assertIn(anaco, orixinal)

    def test_xlsx_sae_coma_xlsx_sen_datos_en_ningunha_parte(self):
        saida = self._anonimizar(self.entrada, copia_md=True)
        self.assertEqual(saida.name, "clientes.anonimizado.xlsx")
        self.assertFalse((self.dir / "clientes.anonimizado.txt").exists())
        self.assertSenFugas(_todo_o_paquete(saida))
        self.assertSenFugas(Path(str(saida) + ".md").read_text(encoding="utf-8"))

    def test_partes_borradas(self):
        saida = self._anonimizar(self.entrada)
        with zipfile.ZipFile(saida) as zf:
            nomes = zf.namelist()
        # (xl/drawings/commentsDrawing*.vml si: é a caixa dos comentarios)
        for prefixo in ("xl/persons", "xl/threadedComments", "xl/externalLinks", "xl/charts", "xl/drawings/drawing",
                        "xl/media", "docProps/custom.xml"):
            self.assertFalse(any(n.startswith(prefixo) for n in nomes), prefixo)
        paquete = _todo_o_paquete(saida)
        self.assertIn("<authors><author></author></authors>", paquete)  # comentario sen autor
        for etiqueta in ("<definedName ", "<dataValidation", "<conditionalFormatting", "<autoFilter",
                         "<headerFooter", "<hyperlink", "<Company", "<Manager"):
            self.assertNotIn(etiqueta, paquete)

    def test_estrutura_e_valores_conservados(self):
        saida = self._anonimizar(self.entrada)
        libro = openpyxl.load_workbook(saida)
        self.assertEqual(len(libro.worksheets), 3)
        clientes, agochada, moi_agochada = libro.worksheets
        self.assertEqual(clientes.title, "Clientes")
        self.assertTrue(agochada.title.startswith("PERSOA_"))
        self.assertEqual((agochada.sheet_state, moi_agochada.sheet_state), ("hidden", "veryHidden"))
        self.assertEqual([c.value for c in clientes[1]], ["Nombre", "DNI", "Importe", "Correo", "Nota"])
        self.assertTrue(clientes["A2"].value.startswith("PERSOA_"))
        self.assertEqual(clientes["C2"].value, 120.5)  # número sen datos: segue sendo número
        self.assertEqual(clientes["C2"].number_format, "#,##0.00")
        self.assertEqual(clientes["C3"].number_format, "General")  # levaba un nome
        self.assertEqual(clientes["C4"].value, "=SUM(C2:C3)")  # fórmula segura
        self.assertIsNone(clientes["B5"].value)  # fórmula con texto e sen valor gardado: baleira
        self.assertTrue(clientes["B6"].value.startswith("PERSOA_"))  # o valor gardado, anonimizado
        self.assertIsNone(clientes["B9"].value)  # CELL("filename"): a ruta do equipo non pasa
        self.assertEqual(clientes["B6"].data_type, "s")
        self.assertEqual(clientes["A11"].data_type, "s")  # texto con "=": non pasa a ser fórmula
        self.assertTrue(clientes["A1"].font.bold)
        self.assertEqual(clientes["A1"].fill.fgColor.rgb, "00FFFF00")
        self.assertTrue(clientes.row_dimensions[3].hidden)
        self.assertTrue(clientes.column_dimensions["D"].hidden)
        self.assertEqual(clientes.column_dimensions["A"].width, 30)
        self.assertIn("A12:C12", {str(r) for r in clientes.merged_cells.ranges})
        self.assertEqual(clientes.freeze_panes, "A2")
        comentario = clientes["E3"].comment
        self.assertIn("PERSOA_", comentario.text)
        self.assertIsNone(clientes["A10"].hyperlink)
        self.assertEqual(clientes["A10"].value, "ligazón")
        with zipfile.ZipFile(saida) as zf:
            self.assertNotIn("creator", zf.read("docProps/core.xml").decode())
            self.assertNotIn("lastModifiedBy", zf.read("docProps/core.xml").decode())
        self.assertTrue(libro.calculation.fullCalcOnLoad)

    def test_formula_segura(self):
        segura = follas_anonimizadas._formula_segura
        for formula in ("=SUM(C2:C3)", "=A1+B$2*2", "=IF(A1>0,A1,0)", "=SUM(A:A)", "=AVERAGE(2:2)"):
            self.assertTrue(segura(formula), formula)
        for formula in ('="Ana"', "=A1&\" \"", "=Folla2!A1", "='Ana Pena'!A1", "=[1]Hoja1!A1", "=Responsable",
                        '=CELL("filename")', "=SUM(Taboa1[Importe])", "texto", None):
            self.assertFalse(segura(formula), formula)

    def test_xlsx_dentro_dun_zip(self):
        entrada = self.dir / "exp.zip"
        with zipfile.ZipFile(entrada, "w") as zf:
            zf.write(self.entrada, "clientes.xlsx")
        saida = self.dir / "exp.anonimizado.zip"
        anonimizar_zip(str(entrada), str(saida), self.rexistro)
        interno = self.dir / "interno.xlsx"
        with zipfile.ZipFile(saida) as zf:
            self.assertIn("clientes.anonimizado.xlsx", zf.namelist())
            interno.write_bytes(zf.read("clientes.anonimizado.xlsx"))
        self.assertSenFugas(_todo_o_paquete(interno))

    def test_revision_web_conserva_o_xlsx(self):
        """O texto da revisión volve ás celas (mesma cadea cá web)."""
        _, informe, substitucions = anonimizar_e_gardar_detallado(
            str(self.entrada), str(self.dir / "x.anonimizado.xlsx"), self.rexistro)
        texto, contexto = cargar_documento_estruturado(str(self.entrada))
        from anonimizador.lectura import _aplicar_substitucions_a_texto
        texto_final = _aplicar_substitucions_a_texto(texto, substitucions)
        saida = self.dir / "revisado.anonimizado.xlsx"
        gardar_documento_estruturado(contexto, texto_final, str(saida), substitucions)
        self.assertSenFugas(_todo_o_paquete(saida))


# -- avisos do que se borra ------------------------------------------------------

class TestAvisos(_Base):
    """O que o .xlsx de saída xa non leva avísase (`contexto["avisos"]`,
    `informe["avisos_formato"]`), na web e no Reductor."""

    def setUp(self):
        super().setUp()
        self.entrada = self.dir / "clientes.xlsx"
        _libro_con_escondites(self.entrada)

    def test_codigos_do_libro_con_escondites(self):
        _, contexto = follas_anonimizadas.cargar(str(self.entrada))
        codigos = {codigo: n for codigo, n in contexto["avisos"]}
        for codigo in ("metadatos", "comentarios_autor", "comentarios_fios", "nomes_definidos", "graficos",
                       "ligazons", "formulas_valor", "formulas_baleiras", "validacions", "formato_condicional",
                       "filtros", "cabeceiras_pes", "formato_numerico", "ligazons_externas", "agochado"):
            self.assertIn(codigo, codigos)
        self.assertEqual(codigos["graficos"], 1)
        self.assertEqual(codigos["ligazons"], 1)
        self.assertEqual(codigos["formulas_valor"], 1)  # B6 (texto literal, co valor gardado)
        # B5, B7 (outra folla), B8 (nome definido): sen valor gardado; B9: CELL
        self.assertEqual(codigos["formulas_baleiras"], 4)
        textos = follas_anonimizadas.textos_avisos(contexto["avisos"])
        self.assertEqual(len(textos), len(contexto["avisos"]))
        self.assertSenFugas("\n".join(textos))

    def test_libro_simple_sen_avisos(self):
        ruta = self.dir / "simple.xlsx"
        libro = openpyxl.Workbook()
        libro.properties.creator = None
        libro.active.append(["Nome", "Importe"])
        libro.active.append([ANTIA, 3])
        libro.active["B3"] = "=SUM(B2:B2)"
        libro.save(str(ruta))
        self.assertEqual(follas_anonimizadas.cargar(str(ruta))[1]["avisos"], [])
        csv_ = self.dir / "simple.csv"
        csv_.write_text(f"Nome;Importe\n{ANTIA};3\n", encoding="utf-8")
        self.assertEqual(follas_anonimizadas.cargar(str(csv_))[1]["avisos"], [])

    def test_no_informe(self):
        _, informe, _ = anonimizar_e_gardar_detallado(str(self.entrada), str(self.dir / "x.anonimizado.xlsx"),
                                                      self.rexistro)
        self.assertIn("graficos", {c for c, _ in informe["avisos_formato"]})

    def _web(self):
        from anonimizador import web

        web.SESIONS.clear()
        return web, web.app.test_client(), str(self.dir / "rexistro_web")

    def test_web_automatico(self):
        web, cliente, rexistro_dir = self._web()
        resposta = cliente.post("/procesar", data={"ruta": str(self.entrada), "rexistro": rexistro_dir,
                                                    "modo": "automatico"})
        html = resposta.get_data(as_text=True)
        self.assertIn(follas_anonimizadas.textos_avisos([("graficos", 1)])[0], html)
        self.assertSenFugas(html)

    def test_web_zip(self):
        web, cliente, rexistro_dir = self._web()
        entrada = self.dir / "exp.zip"
        with zipfile.ZipFile(entrada, "w") as zf:
            zf.write(self.entrada, "clientes.xlsx")
        resposta = cliente.post("/procesar", data={"ruta": str(entrada), "rexistro": rexistro_dir,
                                                    "modo": "automatico"})
        html = resposta.get_data(as_text=True)
        self.assertIn(follas_anonimizadas.textos_avisos([("graficos", 1)])[0], html)
        self.assertSenFugas(html)

    def test_web_revision_confirmada(self):
        web, cliente, rexistro_dir = self._web()
        resposta = cliente.post("/procesar", data={"ruta": str(self.entrada), "rexistro": rexistro_dir},
                                follow_redirects=True)
        sid = resposta.request.path.rsplit("/", 1)[-1]
        aviso = follas_anonimizadas.textos_avisos([("ligazons", 1)])[0]
        self.assertIn(aviso, resposta.get_data(as_text=True))  # xa na pantalla de revisión
        persoas = [p["codigo"] for p in web.SESIONS[sid]["informe"]["persoas"]]
        resposta = cliente.post(f"/revisar/{sid}/confirmar", data={
            "rexistro_dir": rexistro_dir, "decisions_v2": "1", "anonimizar": persoas})
        self.assertIn(aviso, resposta.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
