"""Follas .ods no anonimizador (e no Reductor anonimizando): saen coma .ods
CONSTRUÍDO DE NOVO (lista branca, coma o .xlsx) e sen ningún dato orixinal
en ningunha parte do paquete.

O .ods de proba é SINTÉTICO (datos inventados) e leva os escondites de
`formatos/ESCONDITES.md` (sección .ods): follas, filas e columnas
agochadas, anotacións con `dc:creator`/`dc:date`, `meta.xml`, formas e
gráficos, `text:a`, cambios rexistrados, `Thumbnails/`, `settings.xml`,
nomes definidos, validacións, cabeceiras e pés..."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from odf.dc import Creator, Date as DcDate, Title as DcTitle
from odf.draw import Frame, TextBox
from odf.meta import InitialCreator, Keyword, UserDefined
from odf.namespaces import TABLENS
from odf.office import Annotation
from odf.opendocument import OpenDocumentSpreadsheet, load as cargar_odf
from odf.style import Footer, Header, MasterPage, PageLayout, Style, TableColumnProperties, TableProperties
from odf.style import TableCellProperties, TextProperties
from odf.table import (
    CellContentChange, CellAddress, ChangeTrackTableCell, ContentValidation, ContentValidations, CoveredTableCell,
    ErrorMessage, NamedExpressions, NamedRange, Previous, Table, TableCell, TableColumn, TableRow, TrackedChanges,
)
from odf.office import ChangeInfo
from odf.text import A, P

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from anonimizador import conversor, follas_anonimizadas
from anonimizador.formatos.follas import _follas_ocultas_ods
from anonimizador.lectura import _aplicar_substitucions_a_texto, cargar_documento_estruturado
from anonimizador.pipeline import (
    anonimizar_e_gardar, anonimizar_e_gardar_detallado, anonimizar_zip, gardar_documento_estruturado,
    ruta_saida_por_defecto,
)
from anonimizador.registry import RexistroCorrespondencias
from test_fugas_follas import ANTIA, BRAIS, CORREO, DNI_ANTIA, DNI_XOAN, SENSIBLES, XOAN, _todo_o_paquete


def _cela(texto=None, **atributos) -> TableCell:
    cela = TableCell(**atributos)
    if texto is not None:
        cela.addElement(P(text=texto))
    return cela


def _ods_con_escondites(ruta: Path) -> None:
    documento = OpenDocumentSpreadsheet()
    # meta.xml
    documento.meta.addElement(InitialCreator(text=XOAN))
    documento.meta.addElement(Creator(text=BRAIS))
    documento.meta.addElement(DcTitle(text=f"Clientes de {ANTIA}"))
    documento.meta.addElement(Keyword(text="Bufete Doval"))
    documento.meta.addElement(UserDefined(name="Cliente", text=ANTIA))
    # Estilos: folla agochada, columna estreita, cela en negra
    agochada = Style(name="ta_agochada", family="table")
    agochada.addElement(TableProperties(display="false"))
    documento.automaticstyles.addElement(agochada)
    columna = Style(name="co1", family="table-column")
    columna.addElement(TableColumnProperties(columnwidth="3.5cm"))
    documento.automaticstyles.addElement(columna)
    negra = Style(name="ce_negra", family="table-cell")
    negra.addElement(TextProperties(fontweight="bold"))
    negra.addElement(TableCellProperties(backgroundcolor="#ffff00"))
    documento.automaticstyles.addElement(negra)
    # Cabeceira e pé de páxina con texto
    disposicion = PageLayout(name="pm1")
    documento.automaticstyles.addElement(disposicion)
    paxina = MasterPage(name="Default", pagelayoutname=disposicion)
    cabeceira = Header()
    cabeceira.addElement(P(text=f"Expediente de {ANTIA}"))
    paxina.addElement(cabeceira)
    pe = Footer()
    pe.addElement(P(text="Bufete Doval"))
    paxina.addElement(pe)
    documento.masterstyles.addElement(paxina)

    folla = Table(name="Clientes")
    folla.addElement(TableColumn(stylename=columna))
    folla.addElement(TableColumn(numbercolumnsrepeated=2))
    folla.addElement(TableColumn(visibility="collapse"))  # columna D agochada
    folla.addElement(TableColumn(numbercolumnsrepeated=2))
    # Forma con texto (caixa de texto) na folla
    from odf.table import Shapes
    formas = Shapes()
    marco = Frame(width="4cm", height="1cm", x="1cm", y="1cm")
    caixa = TextBox()
    caixa.addElement(P(text=f"Nota para {BRAIS}"))
    marco.addElement(caixa)
    formas.addElement(marco)
    folla.addElement(formas)

    fila = TableRow()
    for texto in ("Nombre", "DNI", "Importe", "Correo", "Nota"):
        fila.addElement(_cela(texto, stylename=negra, valuetype="string"))
    folla.addElement(fila)

    fila = TableRow()
    fila.addElement(_cela(ANTIA, valuetype="string"))
    fila.addElement(_cela(DNI_ANTIA, valuetype="string"))
    fila.addElement(_cela("120,50", valuetype="float", value="120.5"))
    ligazon = TableCell(valuetype="string")
    parrafo = P()
    a = A(href=f"mailto:{CORREO}", text=f"Contactar con {BRAIS}")
    parrafo.addElement(a)
    ligazon.addElement(parrafo)
    fila.addElement(ligazon)
    comentada = _cela("ver", valuetype="string")
    anotacion = Annotation()
    anotacion.addElement(Creator(text=XOAN))
    anotacion.addElement(DcDate(text="2026-01-02T10:00:00"))
    anotacion.addElement(P(text=f"Revisar con {BRAIS}"))
    comentada.addElement(anotacion)
    fila.addElement(comentada)
    folla.addElement(fila)

    fila = TableRow(visibility="collapse")  # fila agochada
    fila.addElement(_cela(XOAN, valuetype="string"))
    fila.addElement(_cela(DNI_XOAN, valuetype="string"))
    fila.addElement(_cela("80", valuetype="float", value="80"))
    folla.addElement(fila)

    fila = TableRow()  # fórmulas
    fila.addElement(_cela("200,5", valuetype="float", value="200.5", formula="of:=SUM([.C2:.C3])"))
    fila.addElement(_cela(f"{ANTIA} {DNI_ANTIA}", valuetype="string", formula='of:=[.A2]&" "&[.B2]'))
    fila.addElement(_cela(f"Cónxuxe: {ANTIA}", valuetype="string", formula="of:=[$Persoal.A1]"))
    fila.addElement(_cela("file:///C:/Users/AntiaVarela/c.ods'#$Clientes", valuetype="string",
                          formula='of:=CELL("filename")'))
    fila.addElement(_cela(XOAN, valuetype="string", formula="of:=Responsable"))
    folla.addElement(fila)

    fila = TableRow()  # celas combinadas: a cuberta leva texto agochado
    fila.addElement(_cela(f"Responsable: {XOAN}", valuetype="string", numbercolumnsspanned=2,
                          numberrowsspanned=1))
    cuberta = CoveredTableCell(valuetype="string")
    cuberta.addElement(P(text=f"Agochado: {BRAIS}"))
    fila.addElement(cuberta)
    fila.addElement(_cela(numbercolumnsrepeated=3))
    folla.addElement(fila)
    folla.addElement(TableRow(numberrowsrepeated=1048570))  # filas baleiras ata o final, coma LibreOffice
    documento.spreadsheet.addElement(folla)

    agochada_t = Table(name=BRAIS, stylename=agochada)
    fila = TableRow()
    fila.addElement(_cela("Nombre", valuetype="string"))
    fila.addElement(_cela("DNI", valuetype="string"))
    agochada_t.addElement(fila)
    fila = TableRow()
    fila.addElement(_cela(BRAIS, valuetype="string"))
    fila.addElement(_cela("11223344B", valuetype="string"))
    agochada_t.addElement(fila)
    documento.spreadsheet.addElement(agochada_t)

    persoal = Table(name="Persoal")
    fila = TableRow()
    fila.addElement(_cela(f"Cónxuxe: {ANTIA}", valuetype="string"))
    fila.addElement(_cela("600123456", valuetype="float", value="600123456"))  # teléfono coma número
    persoal.addElement(fila)
    documento.spreadsheet.addElement(persoal)

    # Nomes definidos, validacións, cambios rexistrados
    nomes = NamedExpressions()
    nomes.addElement(NamedRange(name="Responsable", cellrangeaddress=f"$'{XOAN}'.$A$1",
                                basecelladdress="$Clientes.$A$1"))
    documento.spreadsheet.addElement(nomes)
    validacions = ContentValidations()
    validacion = ContentValidation(name="val1", condition=f'of:cell-content-is-in-list("{ANTIA};{BRAIS}")')
    erro = ErrorMessage(title="Bufete Doval")
    erro.addElement(P(text=f"Só {ANTIA}"))
    validacion.addElement(erro)
    validacions.addElement(validacion)
    documento.spreadsheet.addElement(validacions)
    cambios = TrackedChanges()
    cambio = CellContentChange(id="ct1")
    cambio.addElement(CellAddress(column=0, row=1, table=0))
    info = ChangeInfo()
    info.addElement(Creator(text=BRAIS))
    info.addElement(DcDate(text="2026-01-03T09:00:00"))
    cambio.addElement(info)
    anterior = Previous()
    vella = ChangeTrackTableCell(valuetype="string")
    vella.addElement(P(text=f"Antes: {ANTIA}"))
    anterior.addElement(vella)
    cambio.addElement(anterior)
    cambios.addElement(cambio)
    documento.spreadsheet.insertBefore(cambios, documento.spreadsheet.firstChild)
    documento.save(str(ruta))

    # Partes que odfpy non escribe: miniatura, settings.xml, imaxe, gráfico incrustado.
    with zipfile.ZipFile(ruta) as zf:
        partes = {n: zf.read(n) for n in zf.namelist()}
    partes["Thumbnails/thumbnail.png"] = b"\x89PNG AntiaVarela Bufete Doval"
    partes["settings.xml"] = (
        '<office:document-settings xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"><office:settings>'
        '<config:config-item config:name="PrinterName" config:type="string">Impresora de AntiaVarela'
        '</config:config-item></office:settings></office:document-settings>').encode()
    partes["Pictures/dni.png"] = b"\x89PNG Lourenza Castineira"
    partes["Object 1/content.xml"] = (
        '<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:chart="urn:oasis:names:tc:opendocument:xmlns:chart:1.0"><office:body><office:chart>'
        f'<chart:chart><chart:title>Importes de {ANTIA}</chart:title></chart:chart>'
        '</office:chart></office:body></office:document-content>').encode()
    with zipfile.ZipFile(ruta, "w") as zf:
        zf.writestr(zipfile.ZipInfo("mimetype"), partes.pop("mimetype"))  # sen comprimir, o primeiro
        for nome, datos in partes.items():
            zf.writestr(nome, datos, zipfile.ZIP_DEFLATED)


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.rexistro = RexistroCorrespondencias(str(self.dir / "rexistro"))
        self.entrada = self.dir / "clientes.ods"
        _ods_con_escondites(self.entrada)

    def tearDown(self):
        self._tmp.cleanup()

    def assertSenFugas(self, contido: str, sensibles=SENSIBLES):
        atopados = [s for s in sensibles if s.lower() in contido.lower()]
        self.assertEqual(atopados, [], f"datos orixinais na saída: {atopados}")

    def _anonimizar(self, **opcions) -> Path:
        saida = Path(ruta_saida_por_defecto(str(self.entrada)))
        anonimizar_e_gardar(str(self.entrada), str(saida), self.rexistro, **opcions)
        return saida


class TestOds(_Base):
    def test_o_arquivo_de_proba_leva_os_escondites(self):
        orixinal = _todo_o_paquete(self.entrada)
        for anaco in ("Bufete Doval", "AntiaVarela", "Revisar con", "Nota para", "Importes de", "Antes:",
                      "initial-creator", "user-defined", "tracked-changes", "named-range", "content-validation",
                      "Expediente de", "Agochado:", "mailto:"):
            self.assertIn(anaco, orixinal)

    def test_sae_coma_ods_sen_datos_en_ningunha_parte(self):
        saida = self._anonimizar(copia_md=True)
        self.assertEqual(saida.name, "clientes.anonimizado.ods")
        self.assertFalse((self.dir / "clientes.anonimizado.txt").exists())
        self.assertSenFugas(_todo_o_paquete(saida))
        self.assertSenFugas(Path(str(saida) + ".md").read_text(encoding="utf-8"))

    def test_partes_borradas(self):
        saida = self._anonimizar()
        with zipfile.ZipFile(saida) as zf:
            nomes = zf.namelist()
            self.assertEqual(zf.read("mimetype"), b"application/vnd.oasis.opendocument.spreadsheet")
        for prefixo in ("Thumbnails/", "Pictures/", "Object ", "settings.xml"):
            self.assertFalse(any(n.startswith(prefixo) for n in nomes), prefixo)
        paquete = _todo_o_paquete(saida)
        for etiqueta in ("initial-creator", "<dc:creator", "<dc:date", "user-defined", "<text:a ", "xlink:href",
                         "tracked-changes", "named-range", "named-expression", "content-validation", "<draw:",
                         "<style:header", "<style:footer", "<dc:title", "<meta:keyword"):
            self.assertNotIn(etiqueta, paquete)

    def test_estrutura_e_valores_conservados(self):
        saida = self._anonimizar()
        documento = cargar_odf(str(saida))
        follas = documento.spreadsheet.getElementsByType(Table)
        self.assertEqual(len(follas), 3)
        clientes, agochada, persoal = follas
        self.assertEqual(clientes.getAttrNS(TABLENS, "name"), "Clientes")
        self.assertTrue(agochada.getAttrNS(TABLENS, "name").startswith("PERSOA_"))
        ocultas = _follas_ocultas_ods(documento)
        self.assertIn(agochada.getAttrNS(TABLENS, "style-name"), ocultas)
        self.assertNotIn(clientes.getAttrNS(TABLENS, "style-name"), ocultas)
        texto, contexto = follas_anonimizadas.cargar(str(saida))
        self.assertIn("Nombre\tDNI\tImporte\tCorreo\tNota", texto)
        self.assertIn("Contactar con PERSOA_", texto)  # o texto da ligazón queda, sen URL
        self.assertIn("Revisar con PERSOA_", texto)  # a anotación queda, sen autor
        filas = clientes.getElementsByType(TableRow)
        self.assertEqual(filas[2].getAttrNS(TABLENS, "visibility"), "collapse")  # fila agochada
        columnas = clientes.getElementsByType(TableColumn)
        self.assertIn("collapse", [c.getAttrNS(TABLENS, "visibility") for c in columnas])
        celas = filas[1].getElementsByType(TableCell)
        importe = celas[2]
        self.assertEqual((importe.getAttrNS("urn:oasis:names:tc:opendocument:xmlns:office:1.0", "value-type"),
                          importe.getAttrNS("urn:oasis:names:tc:opendocument:xmlns:office:1.0", "value")),
                         ("float", "120.5"))
        formulas = filas[3].getElementsByType(TableCell)
        self.assertEqual(formulas[0].getAttrNS(TABLENS, "formula"), "of:=SUM([.C2:.C3])")  # segura: queda
        for cela in formulas[1:]:
            self.assertFalse(cela.getAttrNS(TABLENS, "formula"))
        self.assertEqual(str(formulas[3]), "")  # CELL("filename"): baleira
        combinada = filas[4].getElementsByType(TableCell)[0]
        self.assertEqual(combinada.getAttrNS(TABLENS, "number-columns-spanned"), "2")
        # o estilo da cabeceira (negra, fondo amarelo) consérvase
        self.assertIn('fo:font-weight="bold"', _todo_o_paquete(saida))

    def test_avisos(self):
        _, contexto = follas_anonimizadas.cargar(str(self.entrada))
        codigos = dict(contexto["avisos"])
        for codigo in ("agochado", "metadatos", "anotacions_autor", "nomes_definidos", "graficos", "imaxes",
                       "formas", "ligazons", "formulas_valor", "formulas_baleiras", "validacions",
                       "cabeceiras_pes", "cambios", "miniatura", "configuracion"):
            self.assertIn(codigo, codigos)
        self.assertEqual(codigos["formulas_valor"], 3)  # B4, C4, E4: co seu valor gardado, anonimizado
        self.assertEqual(codigos["formulas_baleiras"], 1)  # D4: CELL
        self.assertSenFugas(" ".join(follas_anonimizadas.textos_avisos(contexto["avisos"])))

    def test_revision_conserva_o_ods(self):
        _, _, substitucions = anonimizar_e_gardar_detallado(
            str(self.entrada), str(self.dir / "x.anonimizado.ods"), self.rexistro)
        texto, contexto = cargar_documento_estruturado(str(self.entrada))
        saida = self.dir / "revisado.anonimizado.ods"
        gardar_documento_estruturado(contexto, _aplicar_substitucions_a_texto(texto, substitucions), str(saida),
                                     substitucions)
        self.assertSenFugas(_todo_o_paquete(saida))

    def test_dentro_dun_zip(self):
        entrada = self.dir / "exp.zip"
        with zipfile.ZipFile(entrada, "w") as zf:
            zf.write(self.entrada, "clientes.ods")
        saida = self.dir / "exp.anonimizado.zip"
        anonimizar_zip(str(entrada), str(saida), self.rexistro)
        interno = self.dir / "interno.ods"
        with zipfile.ZipFile(saida) as zf:
            self.assertIn("clientes.anonimizado.ods", zf.namelist())
            interno.write_bytes(zf.read("clientes.anonimizado.ods"))
        self.assertSenFugas(_todo_o_paquete(interno))

    def test_formula_ods_segura(self):
        segura = follas_anonimizadas._formula_ods_segura
        for formula in ("of:=SUM([.C2:.C3])", "of:=[.A1]+[.$B$2]*2", "of:=IF([.A1]>0;[.A1];0)", "=[.A1]&[.B1]",
                        "of:=SUM([.A:.A])"):
            self.assertTrue(segura(formula), formula)
        for formula in ('of:="Ana"', 'of:=[.A1]&" "', "of:=[$Folla2.A1]", "of:=['Ana Pena'.A1]", "of:=Responsable",
                        "of:=['file:///c.ods'#$Folla1.A1]", 'of:=CELL("filename")', "of:=CELL([.A1])", "texto", None):
            self.assertFalse(segura(formula), formula)


class TestOdsReductor(_Base):
    def test_reductor_anonimizando(self):
        saida = self.dir / "saida"
        resultado = conversor.converter(str(self.entrada), anonimizar=True, rexistro=self.rexistro,
                                        saida=str(saida))
        self.assertEqual(resultado.omitidos, [])
        todo = "\n".join(str(r) + "\n" + r.read_text(encoding="utf-8") for r in saida.rglob("*") if r.is_file())
        self.assertSenFugas(todo)
        self.assertIn("## Clientes", todo)
        self.assertIn(follas_anonimizadas.textos_avisos([("cambios", 1)])[0], resultado.avisos["clientes.ods"])

    def test_reductor_sen_anonimizar_sen_cambios(self):
        resultado = conversor.converter(str(self.entrada))
        md = (self.dir / "clientes.ods.md").read_text(encoding="utf-8")
        self.assertIn("anonimizado: non", md)
        self.assertNotIn("11223344B", md)  # folla agochada fóra, coma sempre (formatos.follas)
        self.assertTrue(resultado.avisos["clientes.ods"])


if __name__ == "__main__":
    unittest.main()
