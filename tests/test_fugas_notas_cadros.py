"""Fugas en partes dos .docx/.odt que non son o corpo (1.1.3): notas ao pé e
finais, cadros de texto (VML e DrawingML), controis de contido, campos e
outras partes do paquete (propiedades personalizadas, lista de persoas,
miniatura, texto alternativo...).

Caso que o motivou: nun .docx, unha nota ao pé cun nome e un DNI quedaba
INTACTA en `word/footnotes.xml` mentres o corpo saía anonimizado, sen aviso
na revisión nin na copia .md; e a chamada á nota desaparecía do corpo,
porque reescribir un run con python-docx (`CT_R.text = ...`) borra todo o
que non é texto.

Todos os datos son INVENTADOS. Cada test mira a SAÍDA enteira (todos os XML
do paquete), non só o texto que devolve python-docx/odfpy."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import cv2
import docx
import numpy as np
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from odf.dc import Creator as CreatorOdt
from odf.dc import Date as DateOdt
from odf.draw import Frame, TextBox
from odf.office import ChangeInfo
from odf.opendocument import OpenDocumentText, load as cargar_odt
from odf.svg import Desc as DescSvg
from odf.svg import Title as TituloSvg
from odf.text import A as LigazonOdt
from odf.text import ChangedRegion, Deletion, Note, NoteBody, NoteCitation, P, Span, TrackedChanges

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador.lectura import cargar_documento_estruturado
from anonimizador.pipeline import (
    anonimizar_e_gardar,
    anonimizar_texto_detallado,
    gardar_documento_estruturado,
)
from anonimizador.registry import RexistroCorrespondencias

NOME = "Xosé Manuel Carballo Portela"
APELIDOS = "Carballo Portela"
DNI = "30014811Z"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = (
    f'xmlns:w="{W}" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:o="urn:schemas-microsoft-com:office:office" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"'
)

REL_FOOTNOTES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes"
REL_ENDNOTES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/endnotes"
REL_PEOPLE = "http://schemas.microsoft.com/office/2011/relationships/people"
REL_GLOSSARY = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/glossaryDocument"
REL_CUSTOM_XML = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/customXml"
REL_CUSTOM_PROPS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
REL_THUMBNAIL = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"
REL_TEMPLATE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate"
CT_WML = "application/vnd.openxmlformats-officedocument.wordprocessingml."


# -- axudas -------------------------------------------------------------------

def _todo_o_paquete(ruta) -> str:
    """Todo o texto do paquete (XML, .rels e calquera outra parte), para
    buscar o dato orixinal en calquera sitio."""
    anacos = []
    with zipfile.ZipFile(ruta) as zf:
        for nome in zf.namelist():
            anacos.append(zf.read(nome).decode("utf-8", errors="ignore"))
    return "\n".join(anacos)


def _parte(ruta, nome: str) -> str:
    with zipfile.ZipFile(ruta) as zf:
        return zf.read(nome).decode("utf-8")


def _nomes(ruta) -> list:
    with zipfile.ZipFile(ruta) as zf:
        return zf.namelist()


def _engadir_ao_paquete(ruta, partes: list) -> None:
    """Engade partes a un .docx xa gardado. `partes`: lista de
    (nome_no_zip, bytes, content_type ou None, reltype ou None, orixe_rel)
    onde `orixe_rel` é "document" (relación dende word/document.xml) ou
    "package" (dende _rels/.rels)."""
    temporal = Path(str(ruta) + ".tmp")
    with zipfile.ZipFile(ruta) as zin, zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED) as zout:
        tipos = zin.read("[Content_Types].xml").decode("utf-8")
        rels_doc = zin.read("word/_rels/document.xml.rels").decode("utf-8")
        rels_pkg = zin.read("_rels/.rels").decode("utf-8")
        for i, (nome, _datos, tipo, reltype, orixe) in enumerate(partes):
            if tipo and not tipo.startswith("Default:"):
                tipos = tipos.replace(
                    "</Types>", f'<Override PartName="/{nome}" ContentType="{tipo}"/></Types>')
            elif tipo:
                extension, ct = tipo[len("Default:"):].split("=", 1)
                if f'Extension="{extension}"' not in tipos:
                    tipos = tipos.replace(
                        "</Types>", f'<Default Extension="{extension}" ContentType="{ct}"/></Types>')
            if reltype and orixe == "document":
                destino = nome[len("word/"):] if nome.startswith("word/") else "../" + nome
                rels_doc = rels_doc.replace(
                    "</Relationships>",
                    f'<Relationship Id="rIdProba{i}" Type="{reltype}" Target="{destino}"/></Relationships>')
            elif reltype and orixe == "package":
                rels_pkg = rels_pkg.replace(
                    "</Relationships>",
                    f'<Relationship Id="rIdProba{i}" Type="{reltype}" Target="{nome}"/></Relationships>')
        for info in zin.infolist():
            if info.filename == "[Content_Types].xml":
                zout.writestr(info, tipos)
            elif info.filename == "word/_rels/document.xml.rels":
                zout.writestr(info, rels_doc)
            elif info.filename == "_rels/.rels":
                zout.writestr(info, rels_pkg)
            else:
                zout.writestr(info, zin.read(info.filename))
        for nome, datos, *_ in partes:
            zout.writestr(nome, datos)
    shutil.move(str(temporal), str(ruta))


def _notas_xml(etiqueta: str, texto: str) -> bytes:
    """`w:footnotes`/`w:endnotes` coma os garda Word: separadores (id -1 e 0)
    e unha nota de verdade (id 1) coa súa marca (`w:footnoteRef`)."""
    marca = "footnoteRef" if etiqueta == "footnote" else "endnoteRef"
    return (
        f'<w:{etiqueta}s xmlns:w="{W}">'
        f'<w:{etiqueta} w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:{etiqueta}>'
        f'<w:{etiqueta} w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/>'
        f'</w:r></w:p></w:{etiqueta}>'
        f'<w:{etiqueta} w:id="1"><w:p><w:r><w:{marca}/></w:r>'
        f'<w:r><w:t xml:space="preserve"> {texto}</w:t></w:r></w:p></w:{etiqueta}>'
        f'</w:{etiqueta}s>'
    ).encode("utf-8")


def _engadir_chamada(paragrafo, etiqueta: str) -> None:
    r = OxmlElement("w:r")
    chamada = OxmlElement(f"w:{etiqueta}Reference")
    chamada.set(qn("w:id"), "1")
    r.append(chamada)
    paragrafo._p.append(r)


def _txbx(texto: str) -> str:
    return f"<w:txbxContent><w:p><w:r><w:t>{texto}</w:t></w:r></w:p></w:txbxContent>"


def _run_vml(texto: str) -> str:
    return (
        f'<w:r {NS}><w:pict><v:shape id="Cadro1" style="width:200pt;height:50pt">'
        f'<v:textbox>{_txbx(texto)}</v:textbox></v:shape></w:pict></w:r>'
    )


def _run_drawingml(texto: str) -> str:
    """Cadro de texto coma o garda Word 2010+: `mc:AlternateContent` co
    DrawingML (`wps:txbx`) no `mc:Choice` e unha copia VML no `mc:Fallback`
    (o mesmo texto DÚAS veces no XML)."""
    return (
        f'<w:r {NS}><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
        '<wp:inline><wp:extent cx="2000000" cy="500000"/>'
        f'<wp:docPr id="7" name="Cadro de texto 7" descr="Cadro de {NOME}"/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
        f'<wps:wsp><wps:txbx>{_txbx(texto)}</wps:txbx><wps:bodyPr/></wps:wsp>'
        '</a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice>'
        f'<mc:Fallback><w:pict><v:shape id="Cadro7"><v:textbox>{_txbx(texto)}</v:textbox>'
        '</v:shape></w:pict></mc:Fallback></mc:AlternateContent></w:r>'
    )


def _png() -> bytes:
    imaxe = np.full((40, 40), 180, dtype=np.uint8)
    return cv2.imencode(".png", imaxe)[1].tobytes()


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.rexistro = RexistroCorrespondencias(str(self.dir / "rexistro"))

    def tearDown(self):
        self._tmp.cleanup()

    def _anonimizar(self, entrada: Path, copia_md: bool = True):
        saida = self.dir / (entrada.stem + ".anonimizado" + entrada.suffix)
        texto, _informe = anonimizar_e_gardar(str(entrada), str(saida), self.rexistro, copia_md=copia_md)
        return saida, texto

    def _sen_datos(self, saida: Path) -> None:
        todo = _todo_o_paquete(saida)
        self.assertNotIn(APELIDOS, todo)
        self.assertNotIn(DNI, todo)
        if Path(str(saida) + ".md").exists():
            md = Path(str(saida) + ".md").read_text(encoding="utf-8")
            self.assertNotIn(APELIDOS, md)
            self.assertNotIn(DNI, md)


# -- .docx: notas e cadros de texto ----------------------------------------------

class TestNotasDocx(_Base):
    def _docx_con_nota(self, etiqueta: str) -> Path:
        entrada = self.dir / f"{etiqueta}.docx"
        doc = docx.Document()
        p = doc.add_paragraph("Escrito de alegacións presentado no prazo")
        _engadir_chamada(p, etiqueta)
        doc.add_paragraph("Segundo parágrafo sen datos.")
        doc.save(str(entrada))
        nome_parte = f"word/{etiqueta}s.xml"
        reltype = REL_FOOTNOTES if etiqueta == "footnote" else REL_ENDNOTES
        _engadir_ao_paquete(entrada, [(
            nome_parte, _notas_xml(etiqueta, f"Declaración de {NOME}, DNI {DNI}."),
            f"{CT_WML}{etiqueta}s+xml", reltype, "document",
        )])
        return entrada

    def _comprobar_nota(self, etiqueta: str) -> None:
        entrada = self._docx_con_nota(etiqueta)
        texto_lido, _ = cargar_documento_estruturado(str(entrada))
        self.assertEqual(texto_lido.count(APELIDOS), 1, "a nota lese unha vez, para a revisión")

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        self.assertRegex(texto, r"Declaración de PERSOA_\d+, DNI (\[DNI\]|PERSOA_\d+)")
        notas = _parte(saida, f"word/{etiqueta}s.xml")
        self.assertIn("PERSOA_", notas)
        self.assertIn(f"w:{etiqueta}Ref", notas, "a marca da nota consérvase")
        self.assertIn('w:type="separator"', notas)
        corpo = _parte(saida, "word/document.xml")
        self.assertIn(f"w:{etiqueta}Reference", corpo, "a chamada á nota consérvase no corpo")
        md = Path(str(saida) + ".md").read_text(encoding="utf-8")
        self.assertRegex(md, r"Declaración de PERSOA_\d+")

    def test_nota_ao_pe_anonimizase_e_conserva_a_chamada(self):
        self._comprobar_nota("footnote")

    def test_nota_final_anonimizase_e_conserva_a_chamada(self):
        self._comprobar_nota("endnote")

    def test_revision_editada_da_nota_vai_parar_a_nota(self):
        """Revisión humana: o texto que se edita na liña da nota ten que ir á
        propia nota (non a outro parágrafo) e sen perder a marca."""
        entrada = self._docx_con_nota("footnote")
        texto, contexto = cargar_documento_estruturado(str(entrada))
        texto_anon, _informe, substitucions = anonimizar_texto_detallado(
            texto, self.rexistro, contexto=contexto)
        liñas = texto_anon.split("\n")
        indice = next(i for i, l in enumerate(liñas) if "Declaración" in l)
        liñas[indice] = liñas[indice].replace("Declaración", "Manifestación revisada")
        saida = self.dir / "revisado.docx"
        gardar_documento_estruturado(contexto, "\n".join(liñas), str(saida), substitucions)

        notas = _parte(saida, "word/footnotes.xml")
        self.assertIn("Manifestación revisada", notas)
        self.assertIn("w:footnoteRef", notas)
        self.assertNotIn(APELIDOS, _todo_o_paquete(saida))
        self.assertIn("w:footnoteReference", _parte(saida, "word/document.xml"))


class TestCadrosDeTextoDocx(_Base):
    def _docx_con_run(self, run_xml: str, nome: str) -> Path:
        entrada = self.dir / nome
        doc = docx.Document()
        p = doc.add_paragraph("Parágrafo co cadro: ")
        p._p.append(parse_xml(run_xml))
        doc.add_paragraph("Fin do escrito.")
        doc.save(str(entrada))
        return entrada

    def test_cadro_de_texto_vml(self):
        entrada = self._docx_con_run(_run_vml(f"Contacto: {NOME}, DNI {DNI}"), "vml.docx")
        saida, texto = self._anonimizar(entrada)
        self._sen_datos(saida)
        self.assertRegex(texto, r"Contacto: PERSOA_\d+")
        corpo = _parte(saida, "word/document.xml")
        self.assertIn("w:pict", corpo, "o cadro non desaparece")
        self.assertIn("w:txbxContent", corpo)
        self.assertRegex(corpo, r"PERSOA_\d+")
        md = Path(str(saida) + ".md").read_text(encoding="utf-8")
        self.assertRegex(md, r"Contacto: PERSOA_\d+")

    def test_cadro_de_texto_drawingml_con_copia_vml(self):
        entrada = self._docx_con_run(_run_drawingml(f"Contacto: {NOME}, DNI {DNI}"), "dml.docx")
        texto_lido, _ = cargar_documento_estruturado(str(entrada))
        self.assertEqual(texto_lido.count(APELIDOS), 1, "o texto do cadro non se le dúas veces")

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        corpo = _parte(saida, "word/document.xml")
        self.assertIn("wps:txbx", corpo, "o cadro DrawingML consérvase")
        self.assertRegex(corpo, r"Contacto: PERSOA_\d+")

    def test_imaxe_no_mesmo_paragrafo_ca_un_nome_non_desaparece(self):
        entrada = self.dir / "imaxe.docx"
        doc = docx.Document()
        p = doc.add_paragraph(f"Asinado: {NOME} ")
        p.add_run().add_picture(__import__("io").BytesIO(_png()), width=docx.shared.Inches(0.5))
        doc.save(str(entrada))
        saida, _ = self._anonimizar(entrada)
        self._sen_datos(saida)
        self.assertIn("w:drawing", _parte(saida, "word/document.xml"))


class TestControisECamposDocx(_Base):
    def test_control_de_contido_en_liña_e_de_bloque(self):
        entrada = self.dir / "sdt.docx"
        doc = docx.Document()
        p = doc.add_paragraph("Comparece ")
        p._p.append(parse_xml(
            f'<w:sdt {NS}><w:sdtPr><w:alias w:val="Nome"/></w:sdtPr><w:sdtContent>'
            f'<w:r><w:t>{NOME}</w:t></w:r></w:sdtContent></w:sdt>'))
        p.add_run(" no xulgado.")
        ultimo = doc.add_paragraph("Último parágrafo.")
        ultimo._p.addprevious(parse_xml(
            f'<w:sdt {NS}><w:sdtContent><w:p><w:r><w:t>Titular: {NOME}, DNI {DNI}</w:t></w:r></w:p>'
            '</w:sdtContent></w:sdt>'))
        doc.save(str(entrada))

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        self.assertRegex(texto, r"Comparece PERSOA_\d+ no xulgado\.")
        self.assertRegex(texto, r"Titular: PERSOA_\d+, DNI (\[DNI\]|PERSOA_\d+)")

    def test_campo_hyperlink_mailto_non_deixa_o_correo_e_page_queda(self):
        entrada = self.dir / "campos.docx"
        doc = docx.Document()
        p = doc.add_paragraph("Escriba a ")
        for xml in (
            '<w:r {ns}><w:fldChar w:fldCharType="begin"/></w:r>',
            '<w:r {ns}><w:instrText xml:space="preserve"> HYPERLINK "mailto:xmcarballo@example.com" </w:instrText></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="separate"/></w:r>',
            '<w:r {ns}><w:t>este enderezo</w:t></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="end"/></w:r>',
        ):
            p._p.append(parse_xml(xml.format(ns=NS)))
        pe = doc.sections[0].footer.paragraphs[0]
        pe.add_run("Páxina ")
        for xml in (
            '<w:r {ns}><w:fldChar w:fldCharType="begin"/></w:r>',
            '<w:r {ns}><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="separate"/></w:r>',
            '<w:r {ns}><w:t>1</w:t></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="end"/></w:r>',
        ):
            pe._p.append(parse_xml(xml.format(ns=NS)))
        p3 = doc.add_paragraph("Ver ")
        for xml in (
            '<w:r {ns}><w:fldChar w:fldCharType="begin"/></w:r>',
            '<w:r {ns}><w:instrText xml:space="preserve"> HYPERLINK \\l "_Toc1" </w:instrText></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="separate"/></w:r>',
            '<w:r {ns}><w:t>o apartado primeiro</w:t></w:r>',
            '<w:r {ns}><w:fldChar w:fldCharType="end"/></w:r>',
        ):
            p3._p.append(parse_xml(xml.format(ns=NS)))
        p2 = doc.add_paragraph("Data: ")
        p2._p.append(parse_xml(
            f'<w:fldSimple {NS} w:instr=" AUTHOR \\* MERGEFORMAT "><w:r><w:t>{NOME}</w:t></w:r></w:fldSimple>'))
        doc.save(str(entrada))

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        todo = _todo_o_paquete(saida)
        self.assertNotIn("xmcarballo", todo)
        self.assertIn("este enderezo", texto)
        rodape = next(n for n in _nomes(saida) if n.startswith("word/footer"))
        self.assertIn("PAGE", _parte(saida, rodape), "o número de páxina segue sendo un campo")
        self.assertIn('HYPERLINK \\l "_Toc1"', _parte(saida, "word/document.xml"), "ligazón interna dun índice")


class TestOutrasPartesDocx(_Base):
    def test_partes_do_paquete_con_nomes(self):
        """Propiedades personalizadas, lista de persoas (autores de
        comentarios), miniatura, glosario, datos XML personalizados,
        variables do documento, modelo adxunto e texto alternativo."""
        entrada = self.dir / "paquete.docx"
        doc = docx.Document()
        p = doc.add_paragraph("Corpo sen datos. ")
        p.add_run().add_picture(__import__("io").BytesIO(_png()), width=docx.shared.Inches(0.5))
        doc.save(str(entrada))
        # Texto alternativo da imaxe (Word antigo gardaba aquí a ruta do ficheiro).
        with zipfile.ZipFile(entrada) as zf:
            corpo = zf.read("word/document.xml").decode("utf-8")
            axustes = zf.read("word/settings.xml").decode("utf-8")
            aplicacion = zf.read("docProps/app.xml").decode("utf-8")
        aplicacion = re.sub(r"<TitlesOfParts>.*?</TitlesOfParts>|(?=</Properties>)", (
            '<TitlesOfParts><vt:vector size="1" baseType="lpstr">'
            f"<vt:lpstr>Demanda de {NOME}</vt:lpstr></vt:vector></TitlesOfParts>"), aplicacion, count=1, flags=re.S)
        if "xmlns:vt=" not in aplicacion:
            aplicacion = aplicacion.replace(
                "<Properties ",
                '<Properties xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes" ', 1)
        corpo = re.sub(r'(<wp:docPr [^>]*?)(/?>)', rf'\1 descr="Foto de {NOME}" title="{NOME}"\2', corpo, count=1)
        axustes = axustes.replace(
            "</w:settings>",
            f'<w:attachedTemplate r:id="rIdModelo"/><w:docVars><w:docVar w:name="cliente" w:val="{NOME}"/>'
            "</w:docVars></w:settings>")
        if "xmlns:r=" not in axustes.split(">", 2)[1]:
            axustes = axustes.replace(
                "<w:settings ",
                '<w:settings xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ', 1)
        temporal = Path(str(entrada) + ".tmp")
        with zipfile.ZipFile(entrada) as zin, zipfile.ZipFile(temporal, "w") as zout:
            for info in zin.infolist():
                if info.filename == "word/document.xml":
                    zout.writestr(info, corpo)
                elif info.filename == "word/settings.xml":
                    zout.writestr(info, axustes)
                elif info.filename == "docProps/app.xml":
                    zout.writestr(info, aplicacion)
                else:
                    zout.writestr(info, zin.read(info.filename))
            zout.writestr(
                "word/_rels/settings.xml.rels",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rIdModelo" Type="{REL_TEMPLATE}" '
                'Target="file:///C:/Users/xmcarballo/Modelos/Normal.dotm" TargetMode="External"/>'
                '</Relationships>')
        shutil.move(str(temporal), str(entrada))

        _engadir_ao_paquete(entrada, [
            ("docProps/custom.xml", (
                '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
                'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
                '<property fmtid="{D5CDD505-2E9C-101B-9397-08002B2CF9AE}" pid="2" name="Cliente">'
                f'<vt:lpwstr>{NOME}</vt:lpwstr></property></Properties>').encode(),
             "application/vnd.openxmlformats-officedocument.custom-properties+xml", REL_CUSTOM_PROPS, "package"),
            ("word/people.xml", (
                '<w15:people xmlns:w15="http://schemas.microsoft.com/office/word/2012/wordml">'
                f'<w15:person w15:author="{NOME}"><w15:presenceInfo w15:providerId="AD" '
                'w15:userId="xmcarballo@example.com"/></w15:person></w15:people>').encode(),
             f"{CT_WML}people+xml", REL_PEOPLE, "document"),
            ("docProps/miniatura.jpeg", _png(), "Default:jpeg=image/jpeg", REL_THUMBNAIL, "package"),
            ("word/glossary/document.xml", (
                f'<w:glossaryDocument xmlns:w="{W}"><w:docParts><w:docPart><w:docPartBody>'
                f'<w:p><w:r><w:t>Bloque: {NOME}, DNI {DNI}</w:t></w:r></w:p>'
                '</w:docPartBody></w:docPart></w:docParts></w:glossaryDocument>').encode(),
             f"{CT_WML}document.glossary+xml", REL_GLOSSARY, "document"),
            ("customXml/item9.xml", f"<datos><titular>{NOME}</titular><dni>{DNI}</dni></datos>".encode(),
             None, REL_CUSTOM_XML, "document"),
        ])

        saida, _ = self._anonimizar(entrada, copia_md=False)

        self._sen_datos(saida)
        todo = _todo_o_paquete(saida)
        self.assertNotIn("xmcarballo", todo)
        self.assertNotIn("docProps/miniatura.jpeg", _nomes(saida))
        self.assertNotIn("docProps/thumbnail.jpeg", _nomes(saida))
        self.assertIn("w:drawing", _parte(saida, "word/document.xml"))
        docx.Document(str(saida))  # segue abrindo


# -- .odt -------------------------------------------------------------------------

class TestNotasECadrosOdt(_Base):
    def _gardar(self, doc, nome: str) -> Path:
        entrada = self.dir / nome
        doc.save(str(entrada))
        return entrada

    def _nota(self, clase: str) -> Path:
        doc = OpenDocumentText()
        p = P(text="Escrito de alegacións presentado no prazo")
        nota = Note(id="ftn1", noteclass=clase)
        nota.addElement(NoteCitation(text="1"))
        corpo = NoteBody()
        corpo.addElement(P(text=f"Declaración de {NOME}, DNI {DNI}."))
        nota.addElement(corpo)
        p.addElement(nota)
        p.addText(" e asinado.")
        doc.text.addElement(p)
        doc.text.addElement(P(text="Segundo parágrafo sen datos."))
        return self._gardar(doc, f"nota_{clase}.odt")

    def _comprobar_nota(self, clase: str) -> None:
        entrada = self._nota(clase)
        texto_lido, _ = cargar_documento_estruturado(str(entrada))
        self.assertEqual(texto_lido.count(APELIDOS), 1, "a nota non se le dúas veces")
        self.assertIn("presentado no prazo e asinado.", texto_lido)

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        self.assertRegex(texto, r"Declaración de PERSOA_\d+, DNI (\[DNI\]|PERSOA_\d+)")
        contido = _parte(saida, "content.xml")
        self.assertIn("text:note-citation", contido)
        self.assertIn("text:note-body", contido)
        self.assertRegex(contido, r"<text:note-body><text:p>Declaración de PERSOA_\d+")
        md = Path(str(saida) + ".md").read_text(encoding="utf-8")
        self.assertRegex(md, r"Declaración de PERSOA_\d+")
        cargar_odt(str(saida))

    def test_nota_ao_pe_odt(self):
        self._comprobar_nota("footnote")

    def test_nota_final_odt(self):
        self._comprobar_nota("endnote")

    def test_nota_dentro_dun_span_odt(self):
        doc = OpenDocumentText()
        p = P(text="Escrito ")
        span = Span(text="con nota")
        nota = Note(id="ftn1", noteclass="footnote")
        nota.addElement(NoteCitation(text="1"))
        corpo = NoteBody()
        corpo.addElement(P(text=f"Testemuña: {NOME}."))
        nota.addElement(corpo)
        span.addElement(nota)
        p.addElement(span)
        p.addText(f" de {NOME}.")
        doc.text.addElement(p)
        entrada = self._gardar(doc, "nota_span.odt")

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        contido = _parte(saida, "content.xml")
        self.assertIn("text:note-body", contido)
        self.assertRegex(texto, r"Testemuña: PERSOA_\d+\.")

    def test_cadro_de_texto_odt_e_texto_alternativo(self):
        doc = OpenDocumentText()
        p = P(text="Parágrafo co cadro.")
        marco = Frame(width="6cm", height="2cm", anchortype="paragraph", name="Marco1")
        marco.addElement(TituloSvg(text=f"Cadro de {NOME}"))
        marco.addElement(DescSvg(text=f"Datos de {NOME}"))
        caixa = TextBox()
        caixa.addElement(P(text=f"Contacto: {NOME}, DNI {DNI}"))
        marco.addElement(caixa)
        p.addElement(marco)
        doc.text.addElement(p)
        entrada = self._gardar(doc, "cadro.odt")
        texto_lido, _ = cargar_documento_estruturado(str(entrada))
        self.assertEqual(texto_lido.count(APELIDOS), 1)

        saida, texto = self._anonimizar(entrada)

        self._sen_datos(saida)
        contido = _parte(saida, "content.xml")
        self.assertIn("draw:text-box", contido)
        self.assertRegex(contido, r"Contacto: PERSOA_\d+")

    def test_autor_de_cambios_mailto_e_miniatura_odt(self):
        doc = OpenDocumentText()
        cambios = TrackedChanges()
        rexion = ChangedRegion(qattributes={("http://www.w3.org/XML/1998/namespace", "id"): "ct1"})
        borrado = Deletion()
        info = ChangeInfo()
        info.addElement(CreatorOdt(text=NOME))
        info.addElement(DateOdt(text="2026-11-27T10:00:00"))
        borrado.addElement(info)
        borrado.addElement(P(text=f"Texto borrado de {NOME}, DNI {DNI}."))
        rexion.addElement(borrado)
        cambios.addElement(rexion)
        doc.text.addElement(cambios)
        p = P(text="Escriba a ")
        p.addElement(LigazonOdt(href="mailto:xmcarballo@example.com", text="este enderezo"))
        doc.text.addElement(p)
        doc.addThumbnail(_png())
        entrada = self._gardar(doc, "cambios.odt")
        self.assertIn("Thumbnails/thumbnail.png", _nomes(entrada))

        saida, _ = self._anonimizar(entrada)

        self._sen_datos(saida)
        self.assertNotIn("xmcarballo", _todo_o_paquete(saida))
        self.assertNotIn("Thumbnails/thumbnail.png", _nomes(saida))


# -- obxectos incrustados, gráficos e SmartArt ----------------------------------------

def _png_qr(contido: str) -> bytes:
    modulos = cv2.QRCodeEncoder.create().encode(contido)
    con_marxe = np.pad(modulos, 4, constant_values=255)
    grande = np.kron(con_marxe, np.ones((8, 8), dtype=np.uint8))
    return cv2.imencode(".png", grande)[1].tobytes()


def _avisos_non_anonimizado(informe: dict) -> list:
    return [r for r in informe["risco_residual"] if r["tipo"] == "contido_non_anonimizado"]


class TestObxectosEGraficos(_Base):
    def _docx_con_ole(self, vista_previa: bytes) -> Path:
        """Obxecto OLE incrustado (un Excel, por exemplo) coma o garda Word:
        `w:object` cunha vista previa VML (`v:imagedata`) e o propio obxecto
        (`o:OLEObject`) nun binario aparte (`word/embeddings`)."""
        entrada = self.dir / "ole.docx"
        doc = docx.Document()
        p = doc.add_paragraph("Táboa incrustada: ")
        p._p.append(parse_xml(
            f'<w:r {NS}><w:object><v:shape id="Obx1" style="width:100pt;height:100pt">'
            '<v:imagedata r:id="rIdProba1"/></v:shape>'
            '<o:OLEObject Type="Embed" ProgID="Excel.Sheet.12" ShapeID="Obx1" DrawAspect="Content" '
            'ObjectID="_1" r:id="rIdProba0"/></w:object></w:r>'))
        doc.save(str(entrada))
        _engadir_ao_paquete(entrada, [
            ("word/embeddings/oleObject1.bin", f"Titular: {NOME}, DNI {DNI}".encode("utf-16-le"),
             "application/vnd.openxmlformats-officedocument.oleObject",
             "http://schemas.openxmlformats.org/officeDocument/2006/relationships/oleObject", "document"),
            ("word/media/vista.png", vista_previa, "Default:png=image/png",
             "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", "document"),
        ])
        return entrada

    def test_obxecto_ole_quitase_e_queda_a_sua_imaxe(self):
        entrada = self._docx_con_ole(_png())
        saida, _ = self._anonimizar(entrada, copia_md=False)
        self.assertNotIn(APELIDOS.encode("utf-16-le").decode("utf-8", errors="ignore"), _todo_o_paquete(saida))
        self.assertFalse(any(n.startswith("word/embeddings/") for n in _nomes(saida)))
        corpo = _parte(saida, "word/document.xml")
        self.assertNotIn("OLEObject", corpo)
        self.assertIn("v:imagedata", corpo, "a imaxe do obxecto queda")
        self.assertIn("word/media/vista.png", _nomes(saida))
        with zipfile.ZipFile(saida) as zf:
            self.assertEqual(zf.read("word/media/vista.png"), _png())
        docx.Document(str(saida))

    def test_obxecto_ole_cuxa_imaxe_e_un_qr(self):
        entrada = self._docx_con_ole(_png_qr(f"DNI {DNI}"))
        saida, _ = self._anonimizar(entrada, copia_md=False)
        self.assertFalse(any(n.startswith("word/embeddings/") for n in _nomes(saida)))
        with zipfile.ZipFile(saida) as zf:
            imaxe = cv2.imdecode(np.frombuffer(zf.read("word/media/vista.png"), np.uint8), cv2.IMREAD_GRAYSCALE)
        self.assertFalse(cv2.QRCodeDetector().detectMulti(imaxe)[0], "o QR queda tapado")

    def test_grafico_e_smartart_avisanse(self):
        entrada = self.dir / "grafico.docx"
        doc = docx.Document()
        doc.add_paragraph("Escrito cun gráfico e un organigrama.")
        doc.save(str(entrada))
        _engadir_ao_paquete(entrada, [
            ("word/charts/chart1.xml", (
                '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><c:chart><c:title><c:tx>'
                f'<c:rich><a:p><a:r><a:t>Ingresos de {NOME}</a:t></a:r></a:p></c:rich></c:tx></c:title>'
                '</c:chart></c:chartSpace>').encode(),
             "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
             "http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart", "document"),
            ("word/diagrams/data1.xml", (
                '<dgm:dataModel xmlns:dgm="http://schemas.openxmlformats.org/drawingml/2006/diagram" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><dgm:ptLst><dgm:pt modelId="1">'
                f'<dgm:t><a:p><a:r><a:t>{NOME}</a:t></a:r></a:p></dgm:t></dgm:pt></dgm:ptLst>'
                '</dgm:dataModel>').encode(),
             "application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml",
             "http://schemas.openxmlformats.org/officeDocument/2006/relationships/diagramData", "document"),
        ])

        saida = self.dir / "grafico.anonimizado.docx"
        _texto, informe = anonimizar_e_gardar(str(entrada), str(saida), self.rexistro)

        avisos = _avisos_non_anonimizado(informe)
        self.assertEqual(len(avisos), 2, avisos)
        self.assertTrue(all(a["confianza"] == "alta" for a in avisos))
        textos = " ".join(a["texto"] for a in avisos)
        self.assertIn("gráfico", textos)
        self.assertIn("SmartArt", textos)

    def test_documento_sen_graficos_non_avisa(self):
        entrada = self.dir / "simple.docx"
        doc = docx.Document()
        doc.add_paragraph("Escrito sen nada máis.")
        doc.save(str(entrada))
        _texto, informe = anonimizar_e_gardar(str(entrada), str(self.dir / "simple.anon.docx"), self.rexistro)
        self.assertEqual(_avisos_non_anonimizado(informe), [])

    def test_obxecto_incrustado_odt_avisase(self):
        from odf.draw import Object as ObxectoOdt
        from odf.opendocument import OpenDocumentChart

        doc = OpenDocumentText()
        p = P(text="Escrito cun gráfico.")
        marco = Frame(width="6cm", height="4cm", anchortype="paragraph")
        marco.addElement(ObxectoOdt(href=doc.addObject(OpenDocumentChart())))
        p.addElement(marco)
        doc.text.addElement(p)
        entrada = self.dir / "obxecto.odt"
        doc.save(str(entrada))

        _texto, informe = anonimizar_e_gardar(str(entrada), str(self.dir / "obxecto.anon.odt"), self.rexistro)

        avisos = _avisos_non_anonimizado(informe)
        self.assertEqual(len(avisos), 1, avisos)
        self.assertEqual(avisos[0]["confianza"], "alta")


# -- Reductor de tokens (mesmo motor de lectura e copia .md) ------------------------

class TestReductor(_Base):
    def test_nota_ao_pe_no_md_do_reductor(self):
        """Sen anonimizar, a nota entra no .md (a persoa véa no documento);
        anonimizando, entra anonimizada."""
        from anonimizador import conversor

        entrada = TestNotasDocx._docx_con_nota(self, "footnote")
        cartafol = self.dir / "entrada"
        cartafol.mkdir()
        shutil.move(str(entrada), str(cartafol / entrada.name))
        for anonimizar in (False, True):
            saida = self.dir / f"saida_{anonimizar}"
            conversor.converter(str(cartafol), anonimizar=anonimizar, saida=str(saida), rexistro=self.rexistro)
            md = "\n".join(p.read_text(encoding="utf-8") for p in saida.rglob("*.md"))
            self.assertIn("Declaración de", md)
            if anonimizar:
                self.assertNotIn(APELIDOS, md)
                self.assertNotIn(DNI, md)
                self.assertRegex(md, r"Declaración de PERSOA_\d+")
            else:
                self.assertIn(APELIDOS, md)

    def test_grafico_non_conta_coma_fuga_no_reductor(self):
        """O .md do Reductor non leva o texto dos gráficos: o aviso do
        Anonimizador sobre eles non se conta alí coma posible fuga."""
        from anonimizador import conversor

        cartafol = self.dir / "entrada"
        cartafol.mkdir()
        doc = docx.Document()
        doc.add_paragraph("Escrito cun gráfico.")
        doc.save(str(cartafol / "grafico.docx"))
        _engadir_ao_paquete(cartafol / "grafico.docx", [(
            "word/charts/chart1.xml",
            b'<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"/>',
            "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart", "document")])
        saida = self.dir / "saida"
        resultado = conversor.converter(str(cartafol), anonimizar=True, saida=str(saida), rexistro=self.rexistro)
        md = "\n".join(p.read_text(encoding="utf-8") for p in saida.rglob("*.md"))
        self.assertNotIn("posibles_fugas", md)
        self.assertNotIn(conversor._liña_fugas(1).strip(), md)


if __name__ == "__main__":
    unittest.main()
