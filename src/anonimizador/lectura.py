"""Lectura de documentos (.docx, .odt, .pdf, imaxes e texto) e utilidades
de texto que comparten a escritura (`pipeline`) e a copia Markdown
(`copia_md`). Sen dependencias do NER (spaCy): ler un documento ou xerar o
seu Markdown non necesita cargar o modelo nin ter spaCy instalado.
Movido sen cambios dende `pipeline.py`, que reexporta os nomes antigos.
"""

from __future__ import annotations

from pathlib import Path

import docx
from docx.opc.part import PartFactory, XmlPart
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from odf import teletype
from odf.element import Element as ElementoOdt
from odf.element import Text as TextoOdt
from odf.namespaces import DRAWNS, TABLENS, TEXTNS
from odf.office import Annotation as AnotacionOdt
from odf.opendocument import load as cargar_odt
from odf.text import H as TituloOdt
from odf.text import LineBreak as SaltoLiñaOdt
from odf.text import P as ParagrafoOdt
from odf.text import S as EspazosOdt
from odf.text import Tab as TabuladorOdt

from . import follas_anonimizadas, imaxes, taboas_pdf
from .pdf_estrutura import cargar_pdf_estruturado

# Qnames ODF reutilizados en varios sitios (percorrido de parágrafos e
# títulos, exclusión de anotacións do texto dun parágrafo...).
_QNAME_PARAGRAFO_ODT = ParagrafoOdt().qname
_QNAME_TITULO_ODT = TituloOdt(outlinelevel=1).qname
_QNAME_ANOTACION_ODT = AnotacionOdt().qname
_QNAME_SALTO_ODT = SaltoLiñaOdt().qname
_QNAME_TABULADOR_ODT = TabuladorOdt().qname
_QNAME_ESPAZOS_ODT = EspazosOdt().qname
_QNAMES_ESPAZADO_ODT = (_QNAME_SALTO_ODT, _QNAME_TABULADOR_ODT, _QNAME_ESPAZOS_ODT)
_QNAME_NOTA_ODT = (TEXTNS, "note")
_QNAMES_ESTRUTURA_ODT = (_QNAME_NOTA_ODT, _QNAME_ANOTACION_ODT, _QNAME_PARAGRAFO_ODT, _QNAME_TITULO_ODT)


def _paragrafos_dun_contedor_docx(contedor) -> list:
    """`contedor` pode ser o documento completo, unha cabeceira/pé de
    páxina ou unha celda de táboa -- en python-docx todos comparten a
    mesma interface (`.paragraphs`/`.tables`), así que a mesma función
    serve para calquera deles, incluídas táboas ANIÑADAS dentro doutras
    táboas (unha celda tamén ten `.tables` propias)."""
    paragrafos = list(contedor.paragraphs)
    for tabla in contedor.tables:
        paragrafos.extend(_paragrafos_de_taboa_docx(tabla))
    return paragrafos


def _paragrafos_de_taboa_docx(tabla) -> list:
    """As celdas combinadas (horizontal ou verticalmente) aparecen
    REPETIDAS en `fila.cells` -- é o MESMO obxecto/elemento XML varias
    veces -- así que se deduplica por identidade do elemento `w:tc` para
    non duplicar parágrafos nin desaliñar o texto conxunto."""
    paragrafos = []
    celdas_vistas = set()
    for fila in tabla.rows:
        for celda in fila.cells:
            id_celda = id(celda._tc)
            if id_celda in celdas_vistas:
                continue
            celdas_vistas.add(id_celda)
            paragrafos.extend(_paragrafos_dun_contedor_docx(celda))
    return paragrafos


def _cabeceiras_e_pes_docx(documento) -> list:
    """Cabeceiras e pés de páxina de TODAS as seccións: por defecto,
    primeira páxina e páxinas pares/impares. Acceder a `.paragraphs` ou
    `.tables` dunha cabeceira/pé que NON ten definición propia (está
    "ligada á anterior", `is_linked_to_previous`) créaa baleira coma
    efecto colateral de python-docx -- por iso se comproba antes e só se
    devolven as que xa teñen contido propio."""
    contedores = []
    for seccion in documento.sections:
        for hf in (
            seccion.header, seccion.footer,
            seccion.first_page_header, seccion.first_page_footer,
            seccion.even_page_header, seccion.even_page_footer,
        ):
            if not hf.is_linked_to_previous:
                contedores.append(hf)
    return contedores


def _paragrafos_docx(documento) -> list:
    """`documento.paragraphs`/`documento.tables` só devolven o CORPO do
    documento -- as cabeceiras e pés de páxina (de calquera sección,
    incluídas primeira páxina e páxinas pares) viven en partes .docx
    separadas e quedarían fóra, conservando os datos persoais orixinais
    aínda que o corpo quedase ben anonimizado."""
    paragrafos = _paragrafos_dun_contedor_docx(documento)
    for contedor in _cabeceiras_e_pes_docx(documento):
        paragrafos.extend(_paragrafos_dun_contedor_docx(contedor))
    paragrafos.extend(_paragrafos_extra_docx(documento, paragrafos))
    return paragrafos


def _aceptar_control_de_cambios_docx(elemento_raiz) -> None:
    """Normaliza o control de cambios (revisión de Word) dun XML .docx
    ANTES de extraer texto del -- política: ACEPTAR as insercións (`w:ins`,
    o seu contido aínda NON pasara por `paragraph.text`/`paragraph.runs`,
    así que quedaba fóra da detección enteiramente) e ELIMINAR as
    delecións (`w:del`/`w:delText`, cuxo texto queda no XML aínda que xa
    non se vexa en Word ao aceptar cambios). Tras esta normalización xa
    non quedan `w:ins`/`w:del` -- `_paragrafos_docx`/`_anacos_docx` len en
    o resto coma texto normal.

    `w:moveTo`/`w:moveFrom` (un "mover texto" rastrexado) son o MESMO caso
    ca `w:ins`/`w:del` -- `w:moveTo` (destino, cos `w:r`/`w:t` normais do
    texto movido) queda tan invisible para `paragraph.text` coma un
    `w:ins`, e `w:moveFrom` (orixe, con `w:delText`) coma un `w:del` --
    así que se tratan igual: desenvolver `w:moveTo`, eliminar
    `w:moveFrom`. Antes non se tocaban: un nome movido con "Aceptar todos
    os cambios" en Word escapaba enteiro, sen detectar nin no destino
    (invisible) nin na orixe (xa aceptada, non debería quedar). Non se
    tocan os marcadores `w:moveFromRangeStart/End` (sen texto propio) nin
    marcas de cambio de formato coma `w:rPrChange`."""
    for elemento in list(elemento_raiz.iter(qn("w:ins"))) + list(elemento_raiz.iter(qn("w:moveTo"))):
        pai = elemento.getparent()
        if pai is None:
            continue
        for fillo in list(elemento):
            elemento.addprevious(fillo)
        pai.remove(elemento)

    for elemento in list(elemento_raiz.iter(qn("w:del"))) + list(elemento_raiz.iter(qn("w:moveFrom"))):
        pai = elemento.getparent()
        if pai is not None:
            pai.remove(elemento)


def _limpar_autores_de_cambios_docx(elemento_raiz) -> None:
    """O nome de quen fixo un cambio rastrexado vai no atributo `w:author`
    -- ademais de `w:ins`/`w:del` (xa tratados en
    `_aceptar_control_de_cambios_docx`), tamén pode aparecer en marcas de
    cambio de formato (`w:rPrChange`, `w:pPrChange`...) que NON se
    eliminan (só cambian formato, non texto). Báleirase ese atributo en
    calquera elemento que o teña."""
    atributo_author = qn("w:author")
    for elemento in elemento_raiz.iter():
        if atributo_author in elemento.attrib:
            elemento.set(atributo_author, "")


def _partes_docx_con_texto(documento) -> list:
    """As partes .docx que poden conter texto de persoas: o documento
    principal, as cabeceiras/pés de páxina (primeiro as que percorre
    `_cabeceiras_e_pes_docx`, despois calquera outra do paquete, aínda que
    ningunha sección a use: segue dentro do ficheiro) e as notas ao pé e
    finais (`word/footnotes.xml`, `word/endnotes.xml`; 1.1.3: antes
    quedaban intactas). Os comentarios trátanse á parte (baléiranse)."""
    partes = [documento.part]
    partes.extend(hf.part for hf in _cabeceiras_e_pes_docx(documento))
    for tipos in (_TIPOS_CABECEIRA_PE_DOCX, _TIPOS_NOTAS_DOCX):
        for parte in documento.part.package.iter_parts():
            if parte.content_type in tipos and parte not in partes and hasattr(parte, "element"):
                partes.append(parte)
    return partes


# -- partes e estruturas do .docx fóra dos parágrafos "normais" (1.1.3) --------
#
# Caso real que o motivou: unha nota ao pé cun nome e un DNI quedaba intacta
# en `word/footnotes.xml` (python-docx non le esa parte) e os cadros de texto
# non se lían. Agora: (1) as notas cárganse coma XML; (2) os envoltorios que
# agochan runs ao texto do parágrafo (controis de contido, etiquetas
# intelixentes...) desenvólvense; (3) os campos con instrucións que poden
# levar datos (HYPERLINK "mailto:...", AUTHOR...) quedan só co seu
# resultado, que se le coma texto; (4) os parágrafos que non devolven os
# contedores de python-docx (notas, cadros de texto) engádense ao final.

_CT_WML = "application/vnd.openxmlformats-officedocument.wordprocessingml."
_TIPOS_CABECEIRA_PE_DOCX = (_CT_WML + "header+xml", _CT_WML + "footer+xml")
_TIPOS_NOTAS_DOCX = (_CT_WML + "footnotes+xml", _CT_WML + "endnotes+xml")

# python-docx garda as partes que non coñece coma bytes (`Part`), sen XML que
# se poida percorrer nin reescribir. Rexistradas coma `XmlPart`, cárganse
# coma árbore (cos mesmos elementos `CT_P`/`CT_R` ca o corpo) e ao gardar
# serialízase a árbore modificada.
for _tipo in _TIPOS_NOTAS_DOCX:
    PartFactory.part_type_for.setdefault(_tipo, XmlPart)

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"

# Envoltorios cuxo contido son runs ou parágrafos normais, pero que
# `paragraph.text`/`document.paragraphs` (python-docx) NON percorren: o seu
# texto non se lía e quedaba intacto na saída. Desenvólvense (o contido
# pasa ao sitio do envoltorio); as propiedades do envoltorio descártanse.
_ENVOLTORIOS_DOCX = {
    _W + "sdt": _W + "sdtContent",   # control de contido (en liña, de bloque, de fila ou de cela)
    _W + "smartTag": None,
    _W + "customXml": None,
    _W + "dir": None,
    _W + "bdo": None,
}
_PROPIEDADES_ENVOLTORIOS_DOCX = (_W + "smartTagPr", _W + "customXmlPr")

# Campos que se conservan coma campo: a súa instrución non leva texto do
# usuario (números de páxina, datas, referencias cruzadas, índices). O seu
# resultado, se é un campo complexo, son runs normais e lese coma texto.
_CAMPOS_SEGUROS_DOCX = {
    "PAGE", "NUMPAGES", "SECTIONPAGES", "SECTION", "SEQ", "DATE", "TIME",
    "CREATEDATE", "SAVEDATE", "PRINTDATE", "EDITTIME", "NUMWORDS", "NUMCHARS",
    "LISTNUM", "AUTONUM", "AUTONUMLGL", "AUTONUMOUT", "REF", "PAGEREF",
    "NOTEREF", "STYLEREF", "TOC", "INDEX", "TOA",
}
# `w:fldSimple` garda o resultado DENTRO do campo, onde non se le: só se
# conserva se o resultado é un número (o resto desenvólvese en runs normais).
_CAMPOS_SIMPLES_SEGUROS_DOCX = {"PAGE", "NUMPAGES", "SECTIONPAGES", "SECTION"}


def _palabra_campo(instrucion: str) -> str:
    partes = instrucion.strip().split()
    return partes[0].upper().lstrip("\\") if partes else ""


def _campo_seguro(instrucion: str) -> bool:
    """Un `HYPERLINK \\l "marcador"` só leva a un marcador do propio
    documento (as entradas dun índice, por exemplo): sen enderezo, seguro."""
    partes = instrucion.strip().split()
    if len(partes) > 1 and partes[0].upper() == "HYPERLINK" and partes[1] == "\\l":
        return True
    return _palabra_campo(instrucion) in _CAMPOS_SEGUROS_DOCX


def _desenvolver(elemento, contido) -> None:
    """Pon os fillos de `contido` no sitio de `elemento` e quita `elemento`
    (con `contido` None, só o quita)."""
    pai = elemento.getparent()
    if pai is None:
        return
    for fillo in list(contido) if contido is not None else []:
        if fillo.tag in _PROPIEDADES_ENVOLTORIOS_DOCX:
            continue
        elemento.addprevious(fillo)
    pai.remove(elemento)


def _desenvolver_envoltorios_docx(elemento_raiz) -> None:
    for elemento in list(elemento_raiz.iter(*_ENVOLTORIOS_DOCX)):
        etiqueta_contido = _ENVOLTORIOS_DOCX[elemento.tag]
        contido = elemento if etiqueta_contido is None else elemento.find(etiqueta_contido)
        _desenvolver(elemento, contido)


def _desligar_campos_docx(elemento_raiz) -> None:
    """Campos complexos (`w:fldChar` begin/separate/end + `w:instrText`) e
    simples (`w:fldSimple`): a instrución non se le coma texto, pero queda no
    ficheiro (`HYPERLINK "mailto:..."`, `AUTHOR`, `MERGEFIELD`, a ruta dun
    `INCLUDETEXT`...). Os que non están en `_CAMPOS_SEGUROS_DOCX` quedan só
    co seu resultado (coma "desvincular campo" en Word); os datos do
    formulario (`w:ffData`, texto por defecto) van co `w:fldChar` inicial."""
    pila, quitar = [], []
    for elemento in elemento_raiz.iter(_W + "fldChar", _W + "instrText"):
        if elemento.tag == _W + "instrText":
            if pila and pila[-1]["fase"] == "instrucion":
                pila[-1]["elementos"].append(elemento)
                pila[-1]["instrucion"].append(elemento.text or "")
            else:
                quitar.append(elemento)
            continue
        tipo = elemento.get(_W + "fldCharType")
        if tipo == "begin":
            pila.append({"elementos": [elemento], "instrucion": [], "fase": "instrucion"})
        elif not pila:
            quitar.append(elemento)
        elif tipo == "separate":
            pila[-1]["elementos"].append(elemento)
            pila[-1]["fase"] = "resultado"
        elif tipo == "end":
            campo = pila.pop()
            campo["elementos"].append(elemento)
            if not _campo_seguro("".join(campo["instrucion"])):
                quitar.extend(campo["elementos"])
    for campo in pila:  # campos sen pechar
        quitar.extend(campo["elementos"])
    for elemento in quitar:
        pai = elemento.getparent()
        if pai is not None:
            pai.remove(elemento)

    for campo in list(elemento_raiz.iter(_W + "fldSimple")):
        if _palabra_campo(campo.get(_W + "instr") or "") not in _CAMPOS_SIMPLES_SEGUROS_DOCX:
            _desenvolver(campo, campo)


def _quitar_copias_vml_docx(elemento_raiz) -> None:
    """Un cadro de texto de Word 2010+ vai en `mc:AlternateContent`: o
    DrawingML no `mc:Choice` e unha COPIA en VML no `mc:Fallback` (para
    programas antigos), co mesmo texto. Lelas as dúas duplicaría o texto
    na revisión; deixar a copia sen tocar sería unha fuga. Quítase o
    `mc:Fallback` que leve texto (Word, LibreOffice e python-docx usan o
    `mc:Choice`)."""
    for alternativa in list(elemento_raiz.iter(_MC_FALLBACK)):
        if next(alternativa.iter(_W + "p", _W + "t"), None) is not None:
            alternativa.getparent().remove(alternativa)


def _normalizar_parte_docx(elemento_raiz) -> None:
    _aceptar_control_de_cambios_docx(elemento_raiz)
    _limpar_autores_de_cambios_docx(elemento_raiz)
    _desenvolver_envoltorios_docx(elemento_raiz)
    _desligar_campos_docx(elemento_raiz)
    _quitar_copias_vml_docx(elemento_raiz)


_TIPOS_NON_ANONIMIZADOS_DOCX = {
    "application/vnd.openxmlformats-officedocument.drawingml.chart+xml": "grafico",
    "application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml": "smartart",
}


def _contido_non_anonimizado_docx(documento) -> dict:
    """Gráficos e SmartArt: o seu texto (títulos, series, caixas do
    organigrama) non se le nin se anonimiza e queda no ficheiro de saída.
    Non se borran (perderíase contido sen que se note): avísase na revisión
    (`pipeline._avisos_non_anonimizado`). Os obxectos OLE non contan: ao
    gardar quítase o ficheiro incrustado e queda só a súa imaxe."""
    contas = {}
    for parte in documento.part.package.iter_parts():
        clase = _TIPOS_NON_ANONIMIZADOS_DOCX.get(parte.content_type)
        if clase:
            contas[clase] = contas.get(clase, 0) + 1
    return contas


class _ContedorParte:
    """Pai mínimo para un `Paragraph` de python-docx que non colga de
    ningún contedor da súa API (nota, cadro de texto): só fai falta `.part`."""

    def __init__(self, parte):
        self.part = parte


def _nota_separadora(paragrafo_xml) -> bool:
    """Os separadores das notas (`w:type="separator"`...) non son texto."""
    for antepasado in paragrafo_xml.iterancestors(_W + "footnote", _W + "endnote"):
        return antepasado.get(_W + "type") is not None
    return False


def _paragrafos_extra_docx(documento, xa_lidos: list) -> list:
    """Parágrafos que NON devolven os contedores de python-docx: notas ao pé
    e finais, cadros de texto (VML `w:pict` e DrawingML `wps:txbx`, no corpo,
    en táboas ou en cabeceiras) e calquera outro `w:p` aniñado. En orde de
    documento, parte a parte."""
    vistos = {p._p for p in xa_lidos}
    extra = []
    for parte in _partes_docx_con_texto(documento):
        contedor = _ContedorParte(parte)
        for paragrafo_xml in parte.element.iter(_W + "p"):
            if paragrafo_xml in vistos or _nota_separadora(paragrafo_xml):
                continue
            vistos.add(paragrafo_xml)
            extra.append(Paragraph(paragrafo_xml, contedor))
    return extra


def _paragrafos_odt(documento) -> list:
    """`documento.getElementsByType(P)` só atopa parágrafos (`text:p`) --
    deixa fóra os TÍTULOS (`text:h`, A9), que en ODF son un elemento
    DISTINTO aínda que conteñan texto normal coma calquera parágrafo.
    Percorre a árbore enteira en orde de documento (`documento.topnode`
    xa inclúe tanto o corpo coma as páxinas mestras -- así se atopan
    tamén as cabeceiras/pés de páxina, definidos en `styles.xml`) e
    recolle parágrafos E títulos xuntos, na orde en que aparecen.

    As anotacións (`office:annotation`, comentarios de revisión) NON se
    percorren aquí -- o seu contido trátase á parte en
    `_limpar_anotacions_odt` (ver esa función para o porqué): se se
    incluísen tamén coma parágrafos normais, o seu texto contaríase
    DÚAS veces (dentro do parágrafo que as contén E coma entrada propia),
    desaliñando as coordenadas -- ver tamén `_fillos_de_texto_odt`, que
    exclúe as anotacións do texto do parágrafo que as contén polo mesmo
    motivo."""
    tags = (_QNAME_PARAGRAFO_ODT, _QNAME_TITULO_ODT)
    resultado = []

    def percorrer(no):
        for fillo in no.childNodes:
            if not isinstance(fillo, ElementoOdt):
                continue
            if fillo.qname == _QNAME_ANOTACION_ODT:
                continue
            if fillo.qname in tags:
                resultado.append(fillo)
            percorrer(fillo)

    percorrer(documento.topnode)
    return resultado


def _fillos_de_texto_odt(paragrafo) -> list:
    """Fillos DIRECTOS dun parágrafo/título que aportan texto propio --
    exclúe as anotacións (`office:annotation`), que son unha marca
    estrutural (autor + parágrafo propio de comentario) e non texto do
    parágrafo que as contén (ver A9). Reutilízase tanto para LER o texto
    orixinal (`_texto_paragrafo_odt`) coma para escribir por tramos
    (`_aplicar_substitucions_paragrafo_odt`) -- así as anotacións quedan
    SEMPRE fóra da detección e da reescritura, e só se tocan á parte en
    `_limpar_anotacions_odt`."""
    return [
        fillo for fillo in paragrafo.childNodes
        if not (isinstance(fillo, ElementoOdt) and fillo.qname == _QNAME_ANOTACION_ODT)
    ]


def _texto_fillo_odt(fillo) -> str:
    """Texto que aporta un fillo directo dun parágrafo/título.
    `teletype.extractText` só converte os saltos de liña manuais
    (`text:line-break`), os tabuladores (`text:tab`) e os espazos
    repetidos (`text:s`) cando van DENTRO do elemento que se lle pasa (un
    span): pasándolle o propio salto devolve "". Por iso un salto fillo
    directo do parágrafo desaparecía e as palabras de cada lado chegaban
    pegadas á detección -- "representación de" + salto + "Antía Varela
    Doval" líase "deAntía Varela Doval" e "Antía" quedaba á vista."""
    if isinstance(fillo, TextoOdt):
        return fillo.data
    if not isinstance(fillo, ElementoOdt):
        return ""
    if fillo.qname == _QNAME_SALTO_ODT:
        return "\n"
    if fillo.qname == _QNAME_TABULADOR_ODT:
        return "\t"
    if fillo.qname == _QNAME_ESPAZOS_ODT:
        return " " * int(fillo.getAttribute("c") or 1)
    if _e_estrutura_odt(fillo):
        return ""
    if _ten_estruturas_odt(fillo):
        return "".join(_texto_fillo_odt(neto) for neto in fillo.childNodes)
    return teletype.extractText(fillo)


def _e_estrutura_odt(no) -> bool:
    """Elementos dentro dun parágrafo que levan os SEUS PROPIOS parágrafos
    (ou ningún texto do parágrafo): notas ao pé e finais (`text:note`),
    anotacións, marcos e debuxos (`draw:*`: cadros de texto, imaxes,
    formas) e parágrafos aniñados. O seu texto non é do parágrafo que os
    contén: os seus parágrafos lense á parte (`_paragrafos_odt`). Antes
    (1.1.3) `teletype.extractText` metía o texto da nota ou do cadro DENTRO
    do parágrafo (lido dúas veces) e, ao reescribilo, a nota ou o cadro
    quedaba convertido en texto solto."""
    return isinstance(no, ElementoOdt) and (
        no.qname in _QNAMES_ESTRUTURA_ODT or no.qname[0] == DRAWNS
    )


def _ten_estruturas_odt(no) -> bool:
    return any(
        _e_estrutura_odt(fillo) or (isinstance(fillo, ElementoOdt) and _ten_estruturas_odt(fillo))
        for fillo in no.childNodes
    )


def _texto_paragrafo_odt(paragrafo) -> str:
    """Texto dun parágrafo/título coma `teletype.extractText`, pero sen
    contar o contido das anotacións (ver `_fillos_de_texto_odt`)."""
    return "".join(_texto_fillo_odt(fillo) for fillo in _fillos_de_texto_odt(paragrafo))


EXTENSIONS_SOPORTADAS = (".pdf", ".docx", ".odt", ".txt", ".md", *imaxes.FORMATOS)


def _cela_docx(paragrafo) -> tuple | None:
    """(táboa, fila, columna) do parágrafo, ou None se non está nunha táboa."""
    cela = next(paragrafo._p.iterancestors(qn("w:tc")), None)
    if cela is None:
        return None
    fila = next(cela.iterancestors(qn("w:tr")))
    columna = 0
    for anterior in cela.itersiblings(qn("w:tc"), preceding=True):  # unha cela combinada ocupa varias columnas
        ancho = anterior.find(f"{qn('w:tcPr')}/{qn('w:gridSpan')}")
        columna += int(ancho.get(qn("w:val"))) if ancho is not None else 1
    return next(fila.iterancestors(qn("w:tbl"))), fila, columna


def _cela_odt(paragrafo) -> tuple | None:
    def subir(no, *nomes):
        while no is not None and getattr(no, "qname", None) not in [(TABLENS, n) for n in nomes]:
            no = no.parentNode
        return no

    cela = subir(paragrafo, "table-cell")
    fila = subir(cela, "table-row")
    if fila is None:
        return None
    columna = 0
    for irma in fila.childNodes:
        if irma is cela:
            break
        if getattr(irma, "qname", None) in ((TABLENS, "table-cell"), (TABLENS, "covered-table-cell")):
            columna += int(irma.getAttrNS(TABLENS, "number-columns-repeated") or 1)
    return subir(fila, "table"), fila, columna


def _celas_de_taboas(texto: str, paragrafos: list, textos: list, cela_de) -> dict:
    """`celas_datos_persoais` das táboas dun .docx/.odt: as xiradas ("Nombre |
    Manuel | Lucía", `taboas_pdf.celas_xiradas`) e, no resto das filas, as
    normais (`celas_por_filas`). {} se non hai ningunha con datos de persoas, e
    o documento trátase coma sempre."""
    taboas: dict = {}  # id da táboa -> {id da fila: {columna: [(inicio, fin)] de cada liña}}
    vivos = []  # que non se reutilicen os `id` mentres se percorre (lxml crea os proxies ao voo)
    inicio = 0
    for paragrafo, t in zip(paragrafos, textos):
        onde = cela_de(paragrafo)
        if onde is not None:
            vivos.append(onde)
            taboa, fila, columna = onde
            liñas = taboas.setdefault(id(taboa), {}).setdefault(id(fila), {}).setdefault(columna, [])
            a = inicio
            for liña in t.split("\n"):  # tamén os saltos de liña dentro do parágrafo
                if liña.strip():
                    liñas.append((a, a + len(liña)))
                a += len(liña) + 1
        inicio += len(t) + 1
    celas = []
    for numero, filas in enumerate(taboas.values(), 1):
        filas = list(filas.values())
        valores = [(i, {c: "\n".join(texto[a:b] for a, b in liñas) for c, liñas in fila.items()})
                   for i, fila in enumerate(filas)]
        xiradas, ocupadas = taboas_pdf.celas_xiradas(valores)
        normais = taboas_pdf.celas_por_filas([(i, fila) for i, fila in valores if i not in ocupadas])
        for base, atopadas in ((0, xiradas), (5 * 10**7, normais)):
            for x in atopadas:
                pezas = filas[x.fila][x.columna]
                celas.append(taboas_pdf.CelaDatoPersoal(
                    x.tipo, pezas if x.liña is None else [pezas[x.liña]], numero * 10**8 + base + x.persoa,
                    x.nome_completo))
    if not celas:
        return {}
    return {"celas_datos_persoais": celas + taboas_pdf.celas_de_texto_delimitado(texto)}


def cargar_documento_estruturado(ruta: str):
    """Para `.docx`/`.odt` devolve (texto_plano, contexto), onde `contexto`
    garda o necesario para escribir de volta conservando o formato
    orixinal (`gardar_documento_estruturado`), incluíndo o texto orixinal
    de cada parágrafo (para poder distribuír as substitucións por "anaco"
    -- run ou span -- respectando a mestura de formatos dentro del). Para
    calquera outro formato, devolve (texto_plano, None)."""
    ruta_p = Path(ruta)
    sufixo = ruta_p.suffix.lower()

    if sufixo == ".docx":
        documento = docx.Document(str(ruta_p))
        # Normalizar o control de cambios ANTES de ler o texto -- se non,
        # o texto insertado quedaría fóra da detección (A8) e as marcas
        # de autor/delección quedarían no XML de saída sen tocar.
        # O mesmo para envoltorios, campos e copias VML dos cadros de texto
        # (ver `_normalizar_parte_docx`), en todas as partes con texto.
        for parte in _partes_docx_con_texto(documento):
            _normalizar_parte_docx(parte.element)
        paragrafos = _paragrafos_docx(documento)
        textos_orixinais = [p.text for p in paragrafos]
        texto = "\n".join(textos_orixinais)
        return texto, {
            "tipo": "docx", "documento": documento,
            "paragrafos": paragrafos, "textos_orixinais": textos_orixinais,
            "non_anonimizado": _contido_non_anonimizado_docx(documento),
            **_celas_de_taboas(texto, paragrafos, textos_orixinais, _cela_docx),
        }

    if sufixo == ".odt":
        documento = cargar_odt(str(ruta_p))
        paragrafos = _paragrafos_odt(documento)
        textos_orixinais = [_texto_paragrafo_odt(p) for p in paragrafos]
        texto = "\n".join(textos_orixinais)
        # Obxectos incrustados (`Object N/`: gráficos, fórmulas, outros
        # documentos): non se len; avísase coma cos gráficos do .docx.
        obxectos = len(documento.childobjects)
        return texto, {
            "tipo": "odt", "documento": documento,
            "paragrafos": paragrafos, "textos_orixinais": textos_orixinais,
            "non_anonimizado": {"obxecto": obxectos} if obxectos else {},
            **_celas_de_taboas(texto, paragrafos, textos_orixinais, _cela_odt),
        }

    if sufixo == ".pdf":
        return cargar_pdf_estruturado(str(ruta_p))

    if sufixo in imaxes.FORMATOS:
        return imaxes.cargar(str(ruta_p))

    if sufixo in follas_anonimizadas.FORMATOS:  # .csv/.xlsx/.ods: cela a cela, para escribilos de volta
        return follas_anonimizadas.cargar(str(ruta_p))

    return ruta_p.read_text(encoding="utf-8"), None


def cargar_texto(ruta: str) -> str:
    return cargar_documento_estruturado(ruta)[0]


# -- utilidades de texto compartidas coa escritura e coa copia .md ---------

def _aplicar_substitucions_a_texto(texto: str, substitucions: list) -> str:
    resultado = texto
    for inicio, fin, novo in sorted(substitucions, key=lambda s: s[0], reverse=True):
        resultado = resultado[:inicio] + novo + resultado[fin:]
    return resultado


def _agrupar_liñas_por_paragrafo(partes: list, textos_orixinais: list) -> list:
    """Un parágrafo pode ocupar MÁIS DUNHA "liña" (separada por "\n") do
    texto plano se o seu propio texto orixinal xa contiña un salto de
    liña MANUAL (Shift+Enter en Word/LibreOffice, moi habitual nun só
    parágrafo dun enderezo ou bloque de sinatura -- "Rúa Maior 5\\nVigo,
    36001" É UN SÓ parágrafo con dúas liñas). Bug real atopado nunha carta:
    tratar "1 liña = 1 parágrafo" facía que ese documento sempre fallase
    coa conta de parágrafos desaliñada e caese no respaldo de texto plano,
    perdendo o .docx/.odt orixinal, aínda SEN editar nada a man. Agrupa
    `partes` (xa separadas por "\\n") en tantos anacos coma parágrafos,
    respectando cantas liñas ocupaba cada un orixinalmente, e reconstrúe
    cada un unindo as súas liñas de novo -- así un salto interno tamén se
    conserva se non se edita, e detéctase igual coma antes se se edita
    (borrando ou engadindo unha liña dentro dese mesmo parágrafo)."""
    n_liñas = [t.count("\n") + 1 for t in textos_orixinais]
    resultado = []
    cursor = 0
    for n in n_liñas:
        resultado.append("\n".join(partes[cursor:cursor + n]))
        cursor += n
    return resultado
