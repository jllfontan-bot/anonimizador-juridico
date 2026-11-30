"""O que está nunha folla pero non se ve conta coma agochado: columna de ancho
(case) cero, fila de alto (case) cero, formato de número que non amosa nada
(`;;;`) e letra da cor do fondo (branca sobre branco). Sen anonimizar queda
fóra do .md, con aviso; anonimizando avísase e segue sen verse no arquivo de
saída (`formatos/visibilidade.py`; achado N1 do 29/11/2026).

Datos inventados."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl
from odf.element import Element
from odf.namespaces import NUMBERNS, STYLENS
from odf.opendocument import OpenDocumentSpreadsheet
from odf.style import Style, TableCellProperties, TableColumnProperties, TableRowProperties, TextProperties
from odf.table import CoveredTableCell, Table, TableCell, TableColumn, TableRow
from odf.text import P
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from openpyxl.styles.colors import Color
from openpyxl.worksheet.table import Table as TaboaXlsx
from openpyxl.worksheet.table import TableStyleInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import conversor, follas_anonimizadas
from anonimizador.formatos import follas

BRANCA = Font(color="FFFFFF")
AZUL = PatternFill("solid", fgColor="1F4E78")
NEGRO = PatternFill("solid", fgColor="000000")


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def assertFora(self, md: str, *textos):
        self.assertEqual([t for t in textos if t in md], [], md)

    def assertDentro(self, md: str, *textos):
        self.assertEqual([t for t in textos if t not in md], [], md)

    def agochado(self, ruta) -> int:
        """Cantas follas levan o aviso de contido agochado anonimizando."""
        _, contexto = follas_anonimizadas.cargar(str(ruta))
        return dict(contexto["avisos"]).get("agochado", 0)

    def gardado(self, ruta) -> Path:
        """O arquivo de saída anonimizado (sen substitucións: só a copia)."""
        texto, contexto = follas_anonimizadas.cargar(str(ruta))
        saida = self.dir / f"saida{Path(ruta).suffix}"
        follas_anonimizadas.gardar(contexto, texto, str(saida), [])
        return saida


# -- .xlsx -------------------------------------------------------------------

def _libro(ruta: Path, preparar, ceros: bool = False) -> Path:
    """Un libro cunha folla "Datos": a cabeceira e dúas filas; `preparar` pon
    o escondite. openpyxl non escribe un ancho nin un alto 0: con `ceros`,
    os 0,001 pasan a 0 no XML (coma os gardan outros programas)."""
    libro = openpyxl.Workbook()
    folla = libro.active
    folla.title = "Datos"
    folla.append(["Concepto", "Nota", "Importe"])
    folla.append(["Material", "apuntamento", 111])
    folla.append(["Servizo", "segunda", 222])
    preparar(folla)
    libro.save(ruta)
    if ceros:
        with zipfile.ZipFile(ruta) as zf:
            partes = {n: zf.read(n) for n in zf.namelist()}
        xml = partes["xl/worksheets/sheet1.xml"].decode()
        xml = xml.replace('width="0.001"', 'width="0"').replace('ht="0.001"', 'ht="0"')
        assert 'width="0"' in xml or 'ht="0"' in xml
        partes["xl/worksheets/sheet1.xml"] = xml.encode()
        with zipfile.ZipFile(ruta, "w") as zf:
            for nome, datos in partes.items():
                zf.writestr(nome, datos)
    return ruta


def _ancho(valor):
    def preparar(folla):
        folla.column_dimensions["B"].width = valor
    return preparar


def _alto(valor):
    def preparar(folla):
        folla.row_dimensions[2].height = valor
    return preparar


def _cela(**atributos):
    """Pon `atributos` (font, fill, number_format) en B2."""
    def preparar(folla):
        for nome, valor in atributos.items():
            setattr(folla["B2"], nome, valor)
    return preparar


class TestXlsxTamaño(_Base):
    def _comprobar_columna(self, ruta):
        conv = follas.convertir(str(ruta))
        self.assertFora(conv.markdown, "apuntamento", "segunda", "Nota")
        self.assertDentro(conv.markdown, "| Material | 111 |")
        self.assertEqual(conv.avisos, ["Folla «Datos»: 1 columnas agochadas omitidas."])
        self.assertEqual(self.agochado(ruta), 1)

    def _comprobar_fila(self, ruta):
        conv = follas.convertir(str(ruta))
        self.assertFora(conv.markdown, "apuntamento", "Material", "111")
        self.assertDentro(conv.markdown, "| Servizo | segunda | 222 |")
        self.assertEqual(conv.avisos, ["Folla «Datos»: 1 filas agochadas omitidas."])
        self.assertEqual(self.agochado(ruta), 1)

    def test_columna_de_ancho_cero(self):
        self._comprobar_columna(_libro(self.dir / "a.xlsx", _ancho(0.001), ceros=True))

    def test_columna_de_ancho_case_cero(self):
        self._comprobar_columna(_libro(self.dir / "a.xlsx", _ancho(0.3)))

    def test_columna_estreita_vese(self):
        ruta = _libro(self.dir / "a.xlsx", _ancho(1))
        conv = follas.convertir(str(ruta))
        self.assertDentro(conv.markdown, "apuntamento")
        self.assertEqual(conv.avisos, [])
        self.assertEqual(self.agochado(ruta), 0)

    def test_columna_baleira_de_ancho_cero_non_avisa(self):
        def preparar(folla):
            folla.column_dimensions["E"].width = 0.001
        ruta = _libro(self.dir / "a.xlsx", preparar, ceros=True)
        self.assertEqual(follas.convertir(str(ruta)).avisos, [])
        self.assertEqual(self.agochado(ruta), 0)

    def test_fila_de_alto_cero(self):
        self._comprobar_fila(_libro(self.dir / "a.xlsx", _alto(0.001), ceros=True))

    def test_fila_de_alto_case_cero(self):
        self._comprobar_fila(_libro(self.dir / "a.xlsx", _alto(1)))

    def test_fila_baixa_vese(self):
        ruta = _libro(self.dir / "a.xlsx", _alto(6))
        self.assertDentro(follas.a_markdown(str(ruta)), "apuntamento")
        self.assertEqual(self.agochado(ruta), 0)

    def test_o_arquivo_anonimizado_segue_agochando(self):
        for nome, preparar in (("columna", _ancho(0.001)), ("fila", _alto(0.001))):
            with self.subTest(nome):
                saida = self.gardado(_libro(self.dir / f"{nome}.xlsx", preparar, ceros=True))
                libro = openpyxl.load_workbook(saida)
                if nome == "columna":
                    self.assertTrue(libro.active.column_dimensions["B"].hidden)
                else:
                    self.assertTrue(libro.active.row_dimensions[2].hidden)
                self.assertFora(follas.a_markdown(str(saida)), "apuntamento")


class TestXlsxCelas(_Base):
    def _comprobar_invisible(self, preparar, agochados=("apuntamento",)):
        ruta = _libro(self.dir / "a.xlsx", preparar)
        conv = follas.convertir(str(ruta))
        self.assertFora(conv.markdown, *agochados)
        self.assertDentro(conv.markdown, "Material", "| Servizo | segunda | 222 |")
        self.assertEqual(len(conv.avisos), 1, conv.avisos)
        self.assertIn("«Datos»: 1 cela(s) con texto que non se ve", conv.avisos[0])
        self.assertFora(conv.avisos[0], *agochados)
        self.assertEqual(self.agochado(ruta), 1)
        self.assertFora(follas.a_markdown(str(self.gardado(ruta))), *agochados)

    def _comprobar_visible(self, preparar, texto="apuntamento"):
        ruta = _libro(self.dir / "a.xlsx", preparar)
        conv = follas.convertir(str(ruta))
        self.assertDentro(conv.markdown, texto)
        self.assertEqual(conv.avisos, [])
        self.assertEqual(self.agochado(ruta), 0)

    def test_formato_que_non_amosa_nada_texto(self):
        self._comprobar_invisible(_cela(number_format=";;;"))

    def test_formato_que_non_amosa_nada_numero(self):
        def preparar(folla):
            folla["C2"].number_format = ";;;"
        self._comprobar_invisible(preparar, ("111",))

    def test_formato_que_agocha_positivos(self):
        for formato in ('""', '" ";-0', ";-0", "[Red];[Blue]"):
            with self.subTest(formato):
                def preparar(folla, formato=formato):
                    folla["C2"].number_format = formato
                self._comprobar_invisible(preparar, ("111",))

    def test_formato_de_numero_non_agocha_o_texto(self):
        for formato in (";;;@", "0;-0;;@", ";;", '#,##0.00 "€"'):
            with self.subTest(formato):
                self._comprobar_visible(_cela(number_format=formato))

    def test_cero_agochado_polo_formato_non_conta(self):
        # Ocultar os ceros é habitual en contabilidade e o 0 non leva datos.
        def preparar(folla):
            folla["C2"] = 0
            folla["C2"].number_format = "0;-0;;@"
        self._comprobar_visible(preparar, "| Material | apuntamento | 0 |")

    def test_formato_contable_vese(self):
        def preparar(folla):
            folla["C2"].number_format = '_-* #,##0.00 €_-;-* #,##0.00 €_-;_-* "-"?? €_-;_-@_-'
        self._comprobar_visible(preparar)

    def test_letra_branca(self):
        self._comprobar_invisible(_cela(font=BRANCA))

    def test_letra_branca_do_tema(self):
        self._comprobar_invisible(_cela(font=Font(color=Color(theme=0))))

    def test_letra_branca_da_paleta(self):
        self._comprobar_invisible(_cela(font=Font(color=Color(indexed=9))))

    def test_letra_case_branca(self):
        self._comprobar_invisible(_cela(font=Font(color="FDFDFD")))

    def test_cor_branca_no_formato(self):
        def preparar(folla):
            folla["C2"].number_format = "[White]0"
        self._comprobar_invisible(preparar, ("111",))

    def test_letra_da_cor_do_fondo(self):
        self._comprobar_invisible(_cela(font=Font(color="000000"), fill=NEGRO))

    def test_letra_por_defecto_sobre_fondo_negro(self):
        self._comprobar_invisible(_cela(fill=NEGRO))

    def test_letra_branca_sobre_fondo_de_cor_vese(self):
        self._comprobar_visible(_cela(font=BRANCA, fill=AZUL))

    def test_letra_branca_sobre_fondo_do_tema_vese(self):
        self._comprobar_visible(_cela(font=Font(color=Color(theme=0)),
                                      fill=PatternFill("solid", fgColor=Color(theme=4))))

    def test_branco_escurecido_do_tema_vese(self):
        self._comprobar_visible(_cela(font=Font(color=Color(theme=0, tint=-0.5))))

    def test_letra_gris_clara_vese(self):
        self._comprobar_visible(_cela(font=Font(color="D9D9D9")))

    def test_cabeceira_branca_dunha_taboa_con_estilo_vese(self):
        def preparar(folla):
            taboa = TaboaXlsx(displayName="Taboa1", ref="A1:C3")
            taboa.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
            folla.add_table(taboa)
            for cela in folla[1]:
                cela.font = BRANCA
        self._comprobar_visible(preparar, "| Concepto | Nota | Importe |")

    def test_corpo_branco_dunha_taboa_clara_non_se_ve(self):
        def preparar(folla):
            taboa = TaboaXlsx(displayName="Taboa1", ref="A1:C3")
            taboa.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
            folla.add_table(taboa)
            folla["B2"].font = BRANCA
        self._comprobar_invisible(preparar)

    def test_cela_baleira_con_formato_ou_letra_branca_non_conta(self):
        def preparar(folla):
            folla["D2"].font = BRANCA
            folla["D3"].number_format = ";;;"
        self._comprobar_visible(preparar)

    def test_o_comentario_dunha_cela_invisible_vese(self):
        def preparar(folla):
            folla["B2"].font = BRANCA
            folla["B2"].comment = Comment("pendente de revisar", "")
        md = follas.a_markdown(str(_libro(self.dir / "a.xlsx", preparar)))
        self.assertDentro(md, "pendente de revisar")
        self.assertFora(md, "apuntamento")

    def test_fila_enteira_en_branco_e_ligazon(self):
        def preparar(folla):
            folla["B2"].hyperlink = "https://exemplo.invalid/ficha-reservada"
            for cela in folla[2]:
                cela.font = BRANCA
        conv = follas.convertir(str(_libro(self.dir / "a.xlsx", preparar)))
        self.assertFora(conv.markdown, "Material", "apuntamento", "111", "ficha-reservada")
        self.assertIn("3 cela(s)", conv.avisos[0])

    def test_reductor_sen_anonimizar(self):
        raiz = self.dir / "entrada"
        raiz.mkdir()
        _libro(raiz / "a.xlsx", _cela(font=BRANCA))
        resultado = conversor.converter(str(raiz))
        self.assertFora((raiz / "a.xlsx.md").read_text(encoding="utf-8"), "apuntamento")
        self.assertTrue(any("non se ve" in a for a in resultado.avisos["a.xlsx"]), resultado.avisos)


# -- .ods --------------------------------------------------------------------

def _numero(documento, tipo: str, nome: str, textos=(), contido=False, cor=None, mapas=(), cifras=False):
    """Un `number:*-style` coma os que escribe LibreOffice."""
    estilo = Element(qname=(NUMBERNS, tipo), check_grammar=False, qattributes={(STYLENS, "name"): nome})
    if cor:
        estilo.addElement(TextProperties(color=cor))
    for texto in textos:
        estilo.addElement(Element(qname=(NUMBERNS, "text"), check_grammar=False, text=texto or None))
    if cifras:
        estilo.addElement(Element(qname=(NUMBERNS, "number"), check_grammar=False,
                                  qattributes={(NUMBERNS, "min-integer-digits"): "1"}))
    if contido:
        estilo.addElement(Element(qname=(NUMBERNS, "text-content"), check_grammar=False))
    for condicion, destino in mapas:
        estilo.addElement(Element(qname=(STYLENS, "map"), check_grammar=False, qattributes={
            (STYLENS, "condition"): condicion, (STYLENS, "apply-style-name"): destino}))
    documento.styles.addElement(estilo)


def _estilo_cela(documento, nome: str, cor=None, fondo=None, numero=None, pai=None, comun=False):
    atributos = {"name": nome, "family": "table-cell"}
    if numero:
        atributos["datastylename"] = numero
    if pai:
        atributos["parentstylename"] = pai
    estilo = Style(**atributos)
    if fondo:
        estilo.addElement(TableCellProperties(backgroundcolor=fondo))
    if cor:
        estilo.addElement(TextProperties(color=cor))
    (documento.styles if comun else documento.automaticstyles).addElement(estilo)


def _ods(ruta: Path, *, columna=None, columna_estilo=None, fila=None, b2=None, c2=None) -> Path:
    """Coma `_libro`: `columna` é o ancho de B, `columna_estilo` o estilo de
    cela por defecto de B, `fila` o alto da fila 2, `b2`/`c2` o estilo desas
    celas."""
    documento = OpenDocumentSpreadsheet()
    # ";;;" tal e como o garda LibreOffice: estilo de texto baleiro e tres mapas.
    for n in range(3):
        _numero(documento, "number-style", f"N1P{n}", textos=("",))
    _numero(documento, "text-style", "N1", textos=("",), mapas=(
        ("value()>0", "N1P0"), ("value()<0", "N1P1"), ("value()=0", "N1P2")))
    # "0;;;@": agocha os negativos e o cero, non os positivos nin o texto.
    _numero(documento, "number-style", "N2P0", cifras=True)
    _numero(documento, "number-style", "N2P1", textos=("",))
    _numero(documento, "text-style", "N2", contido=True, mapas=(("value()>0", "N2P0"), ("value()<=0", "N2P1")))
    _numero(documento, "number-style", "N3", cor="#ffffff", cifras=True)  # [White]0
    _estilo_cela(documento, "baleiro", numero="N1")
    _estilo_cela(documento, "positivos", numero="N2")
    _estilo_cela(documento, "numero_branco", numero="N3")
    _estilo_cela(documento, "branca", cor="#ffffff")
    _estilo_cela(documento, "branca_comun", cor="#ffffff", comun=True)
    _estilo_cela(documento, "herdada", pai="branca_comun")
    _estilo_cela(documento, "branca_azul", cor="#ffffff", fondo="#1f4e78")
    _estilo_cela(documento, "negro_negro", cor="#000000", fondo="#000000")
    ancho = Style(name="co_b", family="table-column")
    ancho.addElement(TableColumnProperties(columnwidth=columna or "2.2cm"))
    documento.automaticstyles.addElement(ancho)
    alto = Style(name="ro_2", family="table-row")
    alto.addElement(TableRowProperties(rowheight=fila or "0.5cm"))
    documento.automaticstyles.addElement(alto)

    taboa = Table(name="Datos")
    taboa.addElement(TableColumn())
    atributos = {"stylename": "co_b"}
    if columna_estilo:
        atributos["defaultcellstylename"] = columna_estilo
    taboa.addElement(TableColumn(**atributos))
    taboa.addElement(TableColumn())
    filas = (("Concepto", "Nota", "Importe"), ("Material", "apuntamento", 111), ("Servizo", "segunda", 222))
    for n, valores in enumerate(filas):
        elemento = TableRow(stylename="ro_2") if n == 1 else TableRow()
        for c, valor in enumerate(valores):
            atributos = {}
            estilo = {(1, 1): b2, (1, 2): c2}.get((n, c))
            if estilo:
                atributos["stylename"] = estilo
            elif c == 1 and n != 1 and columna_estilo:
                atributos["stylename"] = "branca_azul"  # as outras celas da columna, á vista
            if isinstance(valor, str):
                cela = TableCell(valuetype="string", **atributos)
                cela.addElement(P(text=valor))
            else:
                cela = TableCell(valuetype="float", value=valor, **atributos)
                cela.addElement(P(text=str(valor)))
            elemento.addElement(cela)
        taboa.addElement(elemento)
    documento.spreadsheet.addElement(taboa)
    documento.save(str(ruta))
    return ruta


class TestOds(_Base):
    def _comprobar_invisible(self, agochado="apuntamento", aviso="1 cela(s) con texto que non se ve", **opcions):
        ruta = _ods(self.dir / "a.ods", **opcions)
        conv = follas.convertir(str(ruta))
        self.assertFora(conv.markdown, agochado)
        self.assertDentro(conv.markdown, "Servizo", "222")
        self.assertEqual(len(conv.avisos), 1, conv.avisos)
        self.assertIn(aviso, conv.avisos[0])
        self.assertEqual(self.agochado(ruta), 1)
        saida = self.gardado(ruta)
        self.assertFora(follas.a_markdown(str(saida)), agochado)
        self.assertEqual(self.agochado(saida), 1)

    def _comprobar_visible(self, **opcions):
        ruta = _ods(self.dir / "a.ods", **opcions)
        conv = follas.convertir(str(ruta))
        self.assertDentro(conv.markdown, "apuntamento", "111")
        self.assertEqual(conv.avisos, [])
        self.assertEqual(self.agochado(ruta), 0)

    def test_sen_escondites(self):
        self._comprobar_visible()

    def test_columna_de_ancho_cero(self):
        self._comprobar_invisible(columna="0cm", aviso="1 columnas agochadas")

    def test_columna_de_ancho_case_cero(self):
        self._comprobar_invisible(columna="0.02in", aviso="1 columnas agochadas")

    def test_columna_estreita_vese(self):
        self._comprobar_visible(columna="0.2cm")

    def test_fila_de_alto_cero(self):
        self._comprobar_invisible(fila="0cm", aviso="1 filas agochadas")

    def test_fila_de_alto_case_cero(self):
        self._comprobar_invisible(fila="1pt", aviso="1 filas agochadas")

    def test_formato_que_non_amosa_nada_texto(self):
        self._comprobar_invisible(b2="baleiro")

    def test_formato_que_non_amosa_nada_numero(self):
        self._comprobar_invisible("111", c2="baleiro")

    def test_formato_polo_estilo_por_defecto_da_columna(self):
        # LibreOffice adoita poñer o estilo na columna e non na cela.
        self._comprobar_invisible(columna_estilo="baleiro")

    def test_formato_que_si_amosa_o_valor(self):
        self._comprobar_visible(b2="positivos", c2="positivos")

    def test_letra_branca(self):
        self._comprobar_invisible(b2="branca")

    def test_letra_branca_herdada_dun_estilo_con_nome(self):
        self._comprobar_invisible(b2="herdada")

    def test_cor_branca_no_formato(self):
        self._comprobar_invisible("111", c2="numero_branco")

    def test_letra_da_cor_do_fondo(self):
        self._comprobar_invisible(b2="negro_negro")

    def test_letra_branca_sobre_fondo_de_cor_vese(self):
        self._comprobar_visible(b2="branca_azul")

    def test_texto_sen_parrafo_visible_non_se_perde_anonimizando(self):
        # LibreOffice garda o texto dunha cela ";;;" só en `office:string-value`.
        ruta = _ods(self.dir / "a.ods", b2="baleiro")
        with zipfile.ZipFile(ruta) as zf:
            partes = {n: zf.read(n) for n in zf.namelist()}
        xml = partes["content.xml"].decode()
        antes = "<text:p>apuntamento</text:p>"
        self.assertIn(antes, xml)
        xml = xml.replace('table:style-name="baleiro" office:value-type="string"',
                          'table:style-name="baleiro" office:value-type="string" office:string-value="apuntamento"')
        xml = xml.replace('office:value-type="string" table:style-name="baleiro"',
                          'office:value-type="string" office:string-value="apuntamento" table:style-name="baleiro"')
        partes["content.xml"] = xml.replace(antes, "<text:p/>").encode()
        with zipfile.ZipFile(ruta, "w") as zf:
            for nome, datos in partes.items():
                zf.writestr(nome, datos)
        texto, _ = follas_anonimizadas.cargar(str(ruta))
        self.assertIn("apuntamento", texto)  # vai á detección
        self.assertEqual(self.agochado(ruta), 1)
        self.assertFora(follas.a_markdown(str(ruta)), "apuntamento")


# -- celas tapadas por unha combinación (achado N2) ------------------------------

def _ods_combinado(ruta: Path, tapadas: list, fila_agochada: bool = False) -> Path:
    """A fila 2 combina A2 con B2..; `tapadas`: o texto de cada cela cuberta."""
    documento = OpenDocumentSpreadsheet()
    taboa = Table(name="Datos")
    taboa.addElement(TableColumn(numbercolumnsrepeated=3))
    for n, valores in enumerate((("Concepto", "Nota", "Importe"), ("Material",), ("Servizo", "segunda", "222"))):
        fila = TableRow(visibility="collapse") if n == 1 and fila_agochada else TableRow()
        for c, valor in enumerate(valores):
            atributos = {"numbercolumnsspanned": 1 + len(tapadas)} if (n, c) == (1, 0) else {}
            cela = TableCell(valuetype="string", **atributos)
            cela.addElement(P(text=valor))
            fila.addElement(cela)
        if n == 1:
            for texto in tapadas:
                cuberta = CoveredTableCell(valuetype="string") if texto else CoveredTableCell()
                if texto:
                    cuberta.addElement(P(text=texto))
                fila.addElement(cuberta)
        taboa.addElement(fila)
    documento.spreadsheet.addElement(taboa)
    documento.save(str(ruta))
    return ruta


class TestCelasTapadas(_Base):
    def test_ods_sen_anonimizar_fora_e_con_aviso(self):
        conv = follas.convertir(str(_ods_combinado(self.dir / "a.ods", ["texto tapado", ""])))
        self.assertDentro(conv.markdown, "| Material |", "segunda")
        self.assertFora(conv.markdown, "texto tapado")
        self.assertEqual(len(conv.avisos), 1, conv.avisos)
        self.assertIn("«Datos»: 1 cela(s) con texto que non se ve", conv.avisos[0])
        self.assertIn("combinar celas", conv.avisos[0])

    def test_ods_anonimizando_conta_coma_agochado(self):
        ruta = _ods_combinado(self.dir / "a.ods", ["texto tapado"])
        self.assertEqual(self.agochado(ruta), 1)
        # Coma o resto do agochado: vai á detección, ao .md e segue tapado no arquivo de saída.
        texto, contexto = follas_anonimizadas.cargar(str(ruta))
        self.assertIn("texto tapado", follas_anonimizadas.markdown(contexto, texto, []))
        saida = self.gardado(ruta)
        self.assertEqual(self.agochado(saida), 1)
        self.assertFora(follas.a_markdown(str(saida)), "texto tapado")

    def test_ods_combinacion_sen_texto_tapado_non_avisa(self):
        ruta = _ods_combinado(self.dir / "a.ods", ["", ""])
        self.assertEqual(follas.convertir(str(ruta)).avisos, [])
        self.assertEqual(self.agochado(ruta), 0)

    def test_ods_en_fila_agochada_avisa_unha_soa_vez(self):
        conv = follas.convertir(str(_ods_combinado(self.dir / "a.ods", ["texto tapado"], fila_agochada=True)))
        self.assertEqual(conv.avisos, ["Folla «Datos»: 1 filas agochadas omitidas."])

    def test_xlsx_non_leva_o_texto_tapado(self):
        # openpyxl descarta ao ler o que hai baixo unha combinación (tamén o comentario).
        libro = openpyxl.Workbook()
        folla = libro.active
        folla.append(["visible", "texto tapado", "fin"])
        folla["B1"].comment = Comment("nota tapada", "")
        ruta = self.dir / "a.xlsx"
        libro.save(ruta)
        with zipfile.ZipFile(ruta) as zf:
            partes = {n: zf.read(n) for n in zf.namelist()}
        partes["xl/worksheets/sheet1.xml"] = partes["xl/worksheets/sheet1.xml"].replace(
            b"</sheetData>", b'</sheetData><mergeCells count="1"><mergeCell ref="A1:B1"/></mergeCells>')
        with zipfile.ZipFile(ruta, "w") as zf:
            for nome, datos in partes.items():
                zf.writestr(nome, datos)
        with self.assertWarns(UserWarning):
            texto, contexto = follas_anonimizadas.cargar(str(ruta))
        self.assertFora(follas_anonimizadas.markdown(contexto, texto, []), "texto tapado", "nota tapada")
        saida = self.dir / "saida.xlsx"
        follas_anonimizadas.gardar(contexto, texto, str(saida), [])
        with zipfile.ZipFile(saida) as zf:
            paquete = b"".join(zf.read(n) for n in zf.namelist())
        self.assertNotIn(b"tapad", paquete)
        self.assertFora(follas.a_markdown(str(saida)), "texto tapado", "nota tapada")


if __name__ == "__main__":
    unittest.main()
