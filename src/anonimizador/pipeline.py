"""Orquestra o fluxo completo descrito no informe (seccion 05):
inxesta -> deteccion -> resolucion de identidade -> rexistro -> substitucion
-> analise de efecto mosaico -> informe para revision humana.
"""

from __future__ import annotations

import bisect
import gc
import io
import os
import re
import shutil
import tempfile
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath

from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from lxml import etree
from odf import teletype
from odf.dc import Creator as AutorAnotacionOdt
from odf.dc import Description as DescricionMetaOdt
from odf.dc import Subject as AsuntoMetaOdt
from odf.dc import Title as TituloMetaOdt
from odf.element import Element as ElementoOdtBase
from odf.element import Text as TextoOdt
from odf.namespaces import XLINKNS
from odf.meta import InitialCreator as CreadorInicialMetaOdt
from odf.meta import Keyword as PalabraClaveMetaOdt
from odf.meta import PrintedBy as ImprimidoPorMetaOdt
from odf.meta import UserDefined as PersonalizadoMetaOdt
from odf.draw import A as LigazonDebuxoOdt
from odf.office import Annotation as AnotacionOdt
from odf.svg import Desc as DescricionSvgOdt
from odf.svg import Title as TituloSvgOdt
from odf.text import A as LigazonOdt
from odf.text import P as ParagrafoOdt

from PIL import Image, UnidentifiedImageError

from . import codigos, diagnostico, etapas, follas_anonimizadas, idioma, imaxes, mosaic, ner, nomes_ine, resolution
from .categoria_especial import escanear_categoria_especial
from .lector_imaxes import OcrFallido, Vixia
from .risco_residual import escanear_risco_residual
from .pdf_estrutura import _limites_paxinas, gardar_pdf_estruturado
from .recognizers import Entidade
from .temporales import DirectorioTemporal
from .registry import RexistroCorrespondencias, substituir_con_reintentos

# A lectura vive en `lectura.py` (sen NER). Os nomes que aquí non se usan
# reexpórtanse para quen os importa de `pipeline` (web, cli, tests...).
from .lectura import (  # noqa: F401
    EXTENSIONS_SOPORTADAS,
    _QNAMES_ESPAZADO_ODT,
    _aceptar_control_de_cambios_docx,
    _agrupar_liñas_por_paragrafo,
    _aplicar_substitucions_a_texto,
    _cabeceiras_e_pes_docx,
    _e_estrutura_odt,
    _fillos_de_texto_odt,
    _limpar_autores_de_cambios_docx,
    _paragrafos_de_taboa_docx,
    _paragrafos_docx,
    _paragrafos_dun_contedor_docx,
    _paragrafos_odt,
    _partes_docx_con_texto,
    _ten_estruturas_odt,
    _texto_fillo_odt,
    _texto_paragrafo_odt,
    cargar_documento_estruturado,
    cargar_texto,
)

_CONFIG_POR_DEFECTO = str(Path(__file__).resolve().parents[2] / "config" / "entidades.yaml")

_ETIQUETA_REDACCION = {
    "TELEFONO": "TELEFONO",
    "EMAIL": "EMAIL",
    "MATRICULA": "MATRICULA",
    "EXPEDIENTE": "EXPEDIENTE",
    "ENDEREZO": "ENDEREZO",
    "COLEXIADO": "COLEXIADO",
    "PASAPORTE": "PASAPORTE",
    "DOCUMENTO_IDENTIDADE": "DOCUMENTO_IDENTIDADE",  # columna "DNI/NIE/PAS", "NRP"... dunha táboa PDF
    "CSV": "CSV",
    "REFERENCIA": "REFERENCIA",
    "IBAN": "IBAN",
    "TARXETA": "TARXETA",
    "REF_CATASTRAL": "REF_CATASTRAL",
    "SEGURIDADE_SOCIAL": "SEGURIDADE_SOCIAL",
    "USUARIO": "USUARIO",  # usuario do equipo nunha ruta (C:\Users\<usuario>\...)
}

FORMATOS_CON_ESTRUTURA = (".docx", ".odt", ".pdf", *imaxes.FORMATOS, *follas_anonimizadas.FORMATOS)
# O que o anonimizador sabe ler. As follas (.csv/.xlsx/.ods) non están en
# `lectura.EXTENSIONS_SOPORTADAS`: no Reductor (sen anonimizar) segue lendoas
# `formatos.follas`, que as converte en táboas Markdown.
EXTENSIONS_ANONIMIZABLES = (*EXTENSIONS_SOPORTADAS, *follas_anonimizadas.FORMATOS)


def conserva_formato(contexto: dict | None, ruta_saida: str) -> bool:
    """Se `ruta_saida` pide o mesmo formato có documento cargado (entón
    gárdase con `gardar_documento_estruturado`, non coma texto plano)."""
    if not contexto:
        return False
    if contexto.get("imaxe"):
        return imaxes.conserva_formato(contexto, ruta_saida)
    return Path(ruta_saida).suffix.lower() == "." + contexto["tipo"]


def _anacos_docx(paragrafo) -> list:
    """Devolve TODOS os "anacos" (elementos `w:r`) que aportan texto a
    `paragrafo.text`, en orde de documento -- incluídos os que van dentro
    dun `w:hyperlink`. `paragraph.text` (python-docx) xa inclúe o texto
    dos hyperlinks, pero `paragraph.runs` NON inclúe eses `w:r` (só os que
    penden DIRECTAMENTE do parágrafo) -- iso descolocaba as substitucións
    cando había un hyperlink no medio dun parágrafo. Os elementos `w:r`
    teñen `.text` (get/set) igual cós obxectos `Run`, así que serven
    directamente coma "anaco" para `_distribuir_por_anacos`."""
    anacos = []
    for elemento in paragrafo._p.xpath("w:r | w:hyperlink"):
        if elemento.tag == qn("w:r"):
            anacos.append(elemento)
        else:  # w:hyperlink
            anacos.extend(elemento.xpath("w:r"))
    return anacos


def _anacos_coinciden_co_texto_docx(paragrafo, texto_orixinal: str) -> bool:
    """Ver A7: antes de confiar nas coordenadas por tramos, comproba que
    os "anacos" (`_anacos_docx`) reconstrúen EXACTAMENTE o texto orixinal
    do parágrafo tal como se leu (`paragraph.text`). Se non coincide --
    unha estrutura non anticipada coma un campo (`w:fldSimple`) ou
    similar -- é máis seguro caer á reserva ca arriscar unha
    substitución descolocada."""
    return "".join(anaco.text for anaco in _anacos_docx(paragrafo)) == texto_orixinal


def _limpar_hyperlinks_mailto_docx(documento) -> None:
    """O TEXTO visible dun `w:hyperlink` xa se detecta e substitúe coma
    calquera outro (ver `_anacos_docx`, A7), pero o seu DESTINO real vive
    á parte, en `word/_rels/document.xml.rels` (ou no `.rels` da
    cabeceira/pé correspondente) coma atributo `Target` da relación --
    "Contacto" pode quedar ben anonimizado no texto mentres o propio
    hyperlink segue apuntando a
    `mailto:xmcastro@example.com?subject=DNI%2012345678Z`. python-docx non
    ten API pública para editar unha relación xa creada (`_Relationship`
    só garda `_target` coma atributo interno) -- baléirase directamente,
    mesmo principio ca `part._blob` en `_limpar_metadatos_docx`. Só se
    tocan as relacións `mailto:`: as demais (ligazóns a outros
    documentos, anchors internos...) non levan un dato persoal directo no
    propio destino."""
    for parte in _partes_docx_con_texto(documento):
        for relacion in parte.rels.values():
            if (
                relacion.is_external
                and relacion.reltype == RT.HYPERLINK
                and relacion.target_ref.lower().startswith("mailto:")
            ):
                relacion._target = "mailto:"


def _limpar_comentarios_docx(documento) -> None:
    """Os comentarios de revisión (`word/comments.xml`) NON pasan pola
    detección de datos persoais igual có corpo do documento -- adoitan ser
    notas internas que poden mencionar directamente ás partes ("o DNI que
    di Xoana que..."). Decisión (documentada tamén no informe final):
    baléiranse por completo -- autor, iniciais e texto -- en vez de
    tentar analizalos, conservando só a marca de referencia no corpo (así
    non hai que tocar máis a estrutura do documento). Non se crea unha
    parte de comentarios nova se o documento non tiña ningunha."""
    try:
        documento.part.part_related_by(RT.COMMENTS)
    except KeyError:
        return
    for comentario in documento.comments:
        comentario.author = ""
        comentario.initials = None
        for paragrafo in comentario.paragraphs:
            _substituir_texto_paragrafo_docx(paragrafo, "")


def _limpar_metadatos_docx(documento) -> None:
    """`docProps/core.xml` (autor, quen editou por última vez, título...)
    ten API propia en python-docx (`core_properties`). `docProps/app.xml`
    (Compañía, Xestor/Manager) NON a ten -- edítase o XML cru do part
    directamente, mesmo principio ca coas imaxes en
    `_redactar_imaxes_docx` (`part._blob` non ten setter público pero é o
    atributo real que le `.blob`)."""
    propiedades = documento.core_properties
    propiedades.author = ""
    propiedades.last_modified_by = ""
    propiedades.title = ""
    propiedades.subject = ""
    propiedades.keywords = ""
    propiedades.comments = ""
    propiedades.category = ""

    for part in documento.part.package.iter_parts():
        if part.partname != "/docProps/app.xml":
            continue
        arbore = etree.fromstring(part.blob)
        for elemento in arbore.iter():
            if etree.QName(elemento).localname in ("Company", "Manager"):
                elemento.text = ""
            # Word copia aquí o título do documento (1.1.3).
            if etree.QName(elemento).localname == "TitlesOfParts":
                for valor in elemento.iter():
                    if etree.QName(valor).localname in ("lpstr", "lpwstr"):
                        valor.text = ""
        part._blob = etree.tostring(
            arbore, xml_declaration=True, encoding="UTF-8", standalone=True
        )


_REL_OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
_RELS_QUE_SE_QUITAN_DOCX = (
    # Lista de persoas (autores de comentarios e cambios, co seu correo).
    "http://schemas.microsoft.com/office/2011/relationships/people",
    # Glosario: bloques de creación e autotexto gardados no documento; non se
    # ven nin se len.
    _REL_OFFICE + "glossaryDocument",
    # Datos XML personalizados: os controis de contido ligados a eles
    # (`w:dataBinding`) volverían encher o texto co dato orixinal ao abrir.
    _REL_OFFICE + "customXml",
)
_REL_MINIATURA = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"
_NS_VT = "{http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes}"
_O_TITLE = "{urn:schemas-microsoft-com:office:office}title"


def _limpar_outras_partes_docx(documento) -> None:
    """Outras partes do paquete con datos que non son texto do documento
    (1.1.3): lista de persoas, glosario e datos XML personalizados
    (quítanse), miniatura da primeira páxina (quítase), propiedades
    personalizadas (`docProps/custom.xml`: baléiranse os valores de texto),
    variables do documento, modelo adxunto (a súa ruta leva o usuario de
    Windows) e combinación de correspondencia en `word/settings.xml`
    (quítanse) e texto alternativo de imaxes e cadros (`descr`, `title`;
    Word antigo gardaba aí a ruta do ficheiro: baléirase)."""
    parte_documento = documento.part
    for rid, relacion in list(parte_documento.rels.items()):
        if relacion.reltype in _RELS_QUE_SE_QUITAN_DOCX:
            parte_documento.rels.pop(rid)
            continue
        if relacion.reltype == RT.SETTINGS and not relacion.is_external:
            axustes = relacion.target_part
            for etiqueta in ("w:docVars", "w:attachedTemplate", "w:mailMerge"):
                for elemento in list(axustes.element.iter(qn(etiqueta))):
                    elemento.getparent().remove(elemento)
            for rid_axuste, relacion_axuste in list(axustes.rels.items()):
                if relacion_axuste.is_external:
                    axustes.rels.pop(rid_axuste)

    paquete = parte_documento.package
    for rid, relacion in list(paquete.rels.items()):
        if relacion.reltype == _REL_MINIATURA:
            paquete.rels.pop(rid)

    for part in paquete.iter_parts():
        if part.partname != "/docProps/custom.xml":
            continue
        arbore = etree.fromstring(part.blob)
        for elemento in arbore.iter(_NS_VT + "lpwstr", _NS_VT + "lpstr", _NS_VT + "bstr"):
            elemento.text = ""
        part._blob = etree.tostring(arbore, xml_declaration=True, encoding="UTF-8", standalone=True)

    for parte in _partes_docx_con_texto(documento):
        for elemento in parte.element.iter():
            if not isinstance(elemento.tag, str):
                continue
            for atributo in ("descr", "title", "alt", _O_TITLE):
                if elemento.get(atributo):
                    elemento.set(atributo, "")


_NS_O = "{urn:schemas-microsoft-com:office:office}"
_RELS_OBXECTOS_DOCX = (RT.OLE_OBJECT, RT.PACKAGE, RT.CONTROL)


def _quitar_obxectos_incrustados_docx(documento) -> None:
    """Obxectos OLE (un Excel, un PDF, outro Word dentro do documento) e
    controis ActiveX: o ficheiro incrustado pode levar calquera dato e non
    se pode anonimizar. Quítase o obxecto (`o:OLEObject`, `w:objectEmbed`,
    `w:objectLink`, `w:control`) e o seu ficheiro; queda a súa imaxe
    (`v:imagedata`), que xa pasa polo detector de QR e códigos de barras
    (`_redactar_imaxes_docx`). No documento vese igual; só deixa de
    abrirse con dobre clic (1.1.3)."""
    for parte in _partes_docx_con_texto(documento):
        for elemento in list(parte.element.iter(
            _NS_O + "OLEObject", qn("w:objectEmbed"), qn("w:objectLink"), qn("w:control"),
        )):
            elemento.getparent().remove(elemento)
        for rid, relacion in list(parte.rels.items()):
            if relacion.reltype in _RELS_OBXECTOS_DOCX:
                parte.rels.pop(rid)


_TEXTOS_NON_ANONIMIZADO = {
    "grafico": "revisar.non_anonimizado_graficos",
    "smartart": "revisar.non_anonimizado_smartart",
    "obxecto": "revisar.non_anonimizado_obxectos",
}


def _avisos_non_anonimizado(contexto: dict | None) -> list:
    """Avisos de alta confianza (cóntanse coma posibles fugas na revisión,
    no resumo e na cabeceira do Reductor) para o contido que queda no
    ficheiro sen anonimizar: gráficos e SmartArt (.docx), obxectos
    incrustados (.odt). Ver `lectura._contido_non_anonimizado_docx`."""
    if not contexto:
        return []
    return [
        {
            "tipo": "contido_non_anonimizado",
            "texto": idioma.t(_TEXTOS_NON_ANONIMIZADO[clase], n=n),
            "confianza": "alta",
            "contexto": idioma.t("revisar.non_anonimizado_motivo"),
        }
        for clase, n in contexto.get("non_anonimizado", {}).items()
        if n
    ]


def _limpar_outras_partes_odt(documento) -> None:
    """Autores en todo o documento (`dc:creator`: tamén o de cada cambio
    rexistrado, `text:tracked-changes`, non só o das anotacións), destino
    `mailto:` das ligazóns (o texto visible xa se anonimiza), texto
    alternativo de marcos e imaxes (`svg:title`, `svg:desc`) e miniatura
    da primeira páxina (`Thumbnails/thumbnail.png`, que odfpy conserva ao
    gardar) -- 1.1.3."""
    for clase in (AutorAnotacionOdt, TituloSvgOdt, DescricionSvgOdt):
        for elemento in documento.getElementsByType(clase):
            while elemento.childNodes:
                elemento.childNodes[0].parentNode = None
                del elemento.childNodes[0]
    for clase in (LigazonOdt, LigazonDebuxoOdt):
        for ligazon in documento.getElementsByType(clase):
            destino = ligazon.getAttrNS(XLINKNS, "href") or ""
            if destino.lower().startswith("mailto:"):
                ligazon.setAttrNS(XLINKNS, "href", "mailto:")
    documento.thumbnail = None


def _limpar_anotacions_odt(documento) -> None:
    """As anotacións (comentarios de revisión, `office:annotation`) NON
    pasan pola detección de datos persoais igual có resto do documento --
    mesma decisión ca cos comentarios .docx (`_limpar_comentarios_docx`):
    baléiranse por completo -- autor (`dc:creator`) e contido de texto --
    en vez de tentar analizalas, conservando só a marca de referencia no
    texto."""
    for anotacion in documento.getElementsByType(AnotacionOdt):
        for autor in anotacion.getElementsByType(AutorAnotacionOdt):
            while autor.childNodes:
                autor.childNodes[0].parentNode = None
                del autor.childNodes[0]
        for paragrafo in anotacion.getElementsByType(ParagrafoOdt):
            while paragrafo.childNodes:
                paragrafo.childNodes[0].parentNode = None
                del paragrafo.childNodes[0]


def _limpar_metadatos_odt(documento) -> None:
    """`meta.xml` garda datos persoais coma quen creou o documento
    orixinalmente (`meta:initial-creator`), quen fixo o último cambio
    (`dc:creator` -- en ODF é ese o seu significado, "último autor", NON
    "autor orixinal"), quen o imprimiu por última vez, título, descrición,
    asunto, palabras clave e campos personalizados -- báleiranse todos,
    mesmo principio cós campos equivalentes de `docProps/core.xml` en
    .docx (`_limpar_metadatos_docx`)."""
    clases_a_baleirar = (
        CreadorInicialMetaOdt, AutorAnotacionOdt, ImprimidoPorMetaOdt,
        TituloMetaOdt, DescricionMetaOdt, AsuntoMetaOdt,
        PalabraClaveMetaOdt, PersonalizadoMetaOdt,
    )
    for clase in clases_a_baleirar:
        for elemento in documento.meta.getElementsByType(clase):
            while elemento.childNodes:
                elemento.childNodes[0].parentNode = None
                del elemento.childNodes[0]


# -- escritura conservando formato ------------------------------------------

def _distribuir_por_anacos(textos_anacos: list, substitucions_locais: list) -> list:
    """Reparte `substitucions_locais` (inicio, fin, texto_novo; coordenadas
    locais ao conxunto de anacos, sen solaparse) entre os "anacos" de texto
    dun parágrafo (runs de .docx ou spans/nodos de texto de .odt), cada un
    co seu propio formato. Devolve unha lista paralela co texto novo de
    cada anaco: o texto de substitución insírese enteiro no anaco onde
    EMPEZA a mención orixinal (herda ese formato); os anacos que só cobren
    a continuación dunha mesma substitución quedan baleiros nesa parte."""
    limites = []
    cursor = 0
    for t in textos_anacos:
        limites.append((cursor, cursor + len(t)))
        cursor += len(t)

    resultado = []
    for texto_orix, (inicio_anaco, fin_anaco) in zip(textos_anacos, limites):
        partes = []
        pos = inicio_anaco
        while pos < fin_anaco:
            activa = next((s for s in substitucions_locais if s[0] <= pos < s[1]), None)
            if activa:
                s_inicio, s_fin, s_texto = activa
                if s_inicio == pos:
                    partes.append(s_texto)
                pos = min(s_fin, fin_anaco)
            else:
                candidatos = [s[0] for s in substitucions_locais if pos < s[0] < fin_anaco]
                seguinte = min(candidatos) if candidatos else fin_anaco
                partes.append(texto_orix[pos - inicio_anaco:seguinte - inicio_anaco])
                pos = seguinte
        resultado.append("".join(partes))
    return resultado


def _limites_paragrafos(textos: list) -> list:
    limites = []
    cursor = 0
    for t in textos:
        limites.append((cursor, cursor + len(t)))
        cursor += len(t) + 1  # +1 polo "\n" que separa parágrafos
    return limites


_FILLOS_TEXTO_RUN_DOCX = tuple(qn(t) for t in ("w:t", "w:tab", "w:cr", "w:noBreakHyphen", "w:ptab", "w:br"))


def _escribir_texto_anaco_docx(anaco, texto_novo: str) -> None:
    """Cambia o texto dun `w:r` SEN tocar o que non é texto. O setter de
    python-docx (`CT_R.text = ...`) baleira o run enteiro: borraba a chamada
    a unha nota (`w:footnoteReference`), a súa marca (`w:footnoteRef`), cadros
    de texto (`w:pict`, `mc:AlternateContent`), imaxes (`w:drawing`), partes
    de campos (`w:fldChar`, `w:instrText`) e saltos de páxina -- e facíao
    en TODOS os runs de cada parágrafo, cambiase o seu texto ou non (1.1.3).
    Agora só se reescribe se o texto cambia, e só os fillos que dan texto
    (`w:t`, `w:tab`, saltos de liña...); o texto novo vai onde estaba o
    primeiro deles (ou ao final do run, se non tiña ningún)."""
    if anaco.text == texto_novo:
        return
    textuais = [
        fillo for fillo in anaco
        if fillo.tag in _FILLOS_TEXTO_RUN_DOCX and (fillo.tag == qn("w:t") or str(fillo))
    ]
    temporal = OxmlElement("w:r")
    temporal.text = texto_novo
    novos = list(temporal)
    if textuais:
        for novo in novos:
            textuais[0].addprevious(novo)
        for vello in textuais:
            anaco.remove(vello)
    else:
        for novo in novos:
            anaco.append(novo)


def _substituir_texto_paragrafo_docx(paragrafo, texto_novo: str) -> None:
    """Reserva: todo o parágrafo queda co formato do primeiro "anaco".
    Úsase só cando non se poden aplicar substitucións por tramos (ex. o
    letrado editou ese parágrafo na interface de revisión). Usa
    `_anacos_docx` (non `paragrafo.runs`) para baleirar TAMÉN os `w:r`
    que van dentro dun hyperlink -- se non, o texto orixinal do
    hyperlink quedaría sen tocar mentres o resto do parágrafo xa leva o
    texto novo (ver A7)."""
    anacos = _anacos_docx(paragrafo)
    if not anacos:
        if texto_novo:
            paragrafo.add_run(texto_novo)
        return
    _escribir_texto_anaco_docx(anacos[0], texto_novo)
    for anaco in anacos[1:]:
        _escribir_texto_anaco_docx(anaco, "")


def _aplicar_substitucions_paragrafo_docx(paragrafo, substitucions_locais: list) -> None:
    """Conserva o formato de cada "anaco" por separado: só se reescribe o
    texto que cambia, dentro do anaco onde xa estaba. Usa `_anacos_docx`
    para incluír tamén os `w:r` dentro de hyperlinks (ver A7)."""
    anacos = _anacos_docx(paragrafo)
    if not anacos:
        return
    textos = [a.text for a in anacos]
    novos = _distribuir_por_anacos(textos, substitucions_locais)
    for anaco, novo in zip(anacos, novos):
        _escribir_texto_anaco_docx(anaco, novo)


def _substituir_texto_paragrafo_odt(paragrafo, texto_novo: str) -> None:
    """Reserva: mesmo criterio ca a versión .docx. NON toca unha eventual
    anotación (`office:annotation`) que sexa fillo directo -- o seu
    contido trátase á parte, sempre, en `_limpar_anotacions_odt`
    (ver `_fillos_de_texto_odt`/A9).

    Nota técnica: non se usa `paragrafo.removeChild()` para baleirar o
    paragrafo porque odfpy falla ao tentar actualizar as súas caches
    internas cando o fillo é un nodo de texto plano nun documento cargado
    de disco; manipular `childNodes` directamente evita ese fallo.

    `teletype.addTextToElement` volve escribir os "\\n", "\\t" e espazos
    repetidos coma salto, tabulador e `text:s` (ver `_texto_fillo_odt`).

    As notas, marcos e debuxos (`_e_estrutura_odt`, 1.1.3) non se perden:
    sepáranse antes de baleirar o parágrafo e volven ao final del (os
    seus parágrafos trátanse por separado)."""
    estruturas = []
    for fillo in _fillos_de_texto_odt(paragrafo):
        estruturas.extend(_estruturas_de_odt(fillo))
        fillo.parentNode = None
        paragrafo.childNodes.remove(fillo)
    if texto_novo:
        teletype.addTextToElement(paragrafo, texto_novo)
    for estrutura in estruturas:
        pai = estrutura.parentNode
        if pai is not None and estrutura in pai.childNodes:
            pai.childNodes.remove(estrutura)
        estrutura.parentNode = None
        paragrafo.addElement(estrutura, check_grammar=False)


def _estruturas_de_odt(no) -> list:
    """`no` se é unha estrutura (`_e_estrutura_odt`) ou as de máis arriba
    que leve dentro (nunha nota dentro dun span, por exemplo)."""
    if _e_estrutura_odt(no):
        return [no]
    if not hasattr(no, "childNodes"):
        return []
    resultado = []
    for fillo in no.childNodes:
        resultado.extend(_estruturas_de_odt(fillo))
    return resultado


def _substitucions_dun_tramo(substitucions_locais: list, inicio: int, fin: int) -> list:
    """As substitucións que tocan o tramo [inicio, fin), en coordenadas do
    tramo -- co mesmo criterio ca `_distribuir_por_anacos`: o texto novo vai
    onde empeza a mención; o resto do que cubre, baleiro."""
    resultado = []
    for s_inicio, s_fin, s_texto in substitucions_locais:
        if s_fin <= inicio or s_inicio >= fin:
            continue
        resultado.append((
            max(s_inicio, inicio) - inicio,
            min(s_fin, fin) - inicio,
            s_texto if s_inicio >= inicio else "",
        ))
    return resultado


def _aplicar_substitucions_paragrafo_odt(paragrafo, substitucions_locais: list) -> None:
    """Conserva o formato de cada fillo directo do parágrafo por separado
    -- un nodo de texto plano ou un "span" con estilo propio (que pode
    conter varios apelidos con formatos distintos dentro dunha mesma
    frase). Un nodo de texto plano reescríbese cambiando `.data`
    directamente; un "span" baléirase e reescríbese coma na reserva, pero
    SO o seu contido -- o seu propio estilo non se toca. Unha eventual
    anotación fillo directo QUEDA FÓRA (ver `_fillos_de_texto_odt`).

    Un salto, tabulador ou `text:s` fillo directo (ver `_texto_fillo_odt`)
    queda tal cal se ningunha substitución o toca; se o cobre unha, cámbiase
    polo seu texto novo (baleiro ou o código, se a mención empeza nel)."""
    _aplicar_substitucions_fillos_odt(paragrafo, _fillos_de_texto_odt(paragrafo), substitucions_locais)


def _aplicar_substitucions_fillos_odt(pai, fillos: list, substitucions_locais: list) -> None:
    """Ver `_aplicar_substitucions_paragrafo_odt`. Un fillo que non cambia
    non se toca. Unha nota, marco ou debuxo (`_e_estrutura_odt`) non aporta
    texto e non se toca nunca; un span que leva dentro algún deles trátase
    coma o parágrafo, fillo a fillo, para non convertelo en texto solto."""
    if not fillos:
        return
    textos = [_texto_fillo_odt(fillo) for fillo in fillos]
    novos = _distribuir_por_anacos(textos, substitucions_locais)
    cursor = 0
    for fillo, texto, novo in zip(fillos, textos, novos):
        inicio, cursor = cursor, cursor + len(texto)
        if novo == texto or not isinstance(fillo, (TextoOdt, ElementoOdtBase)):
            continue
        if isinstance(fillo, TextoOdt):
            fillo.data = novo
        elif _e_estrutura_odt(fillo):
            continue
        elif fillo.qname in _QNAMES_ESPAZADO_ODT:
            indice = pai.childNodes.index(fillo)
            fillo.parentNode = None
            if novo:
                nodo = TextoOdt(novo)
                nodo.parentNode = pai
                pai.childNodes[indice] = nodo
            else:
                del pai.childNodes[indice]
        elif _ten_estruturas_odt(fillo):
            _aplicar_substitucions_fillos_odt(
                fillo, list(fillo.childNodes), _substitucions_dun_tramo(substitucions_locais, inicio, cursor))
        else:
            while fillo.childNodes:
                fillo.childNodes[0].parentNode = None
                del fillo.childNodes[0]
            if novo:
                teletype.addTextToElement(fillo, novo)


_LADOS_MINIMOS_CON_TEXTO = (60, 16)  # píxeles (lado longo, lado curto): menos é unha icona


def _clave_de_mencion(mencion: str) -> tuple:
    """As mesmas palabras en calquera orde: "Pereiro Souto, Brais" é
    "Brais Pereiro Souto"."""
    return tuple(sorted(re.findall(r"\w+", nomes_ine.normalizar(mencion))))


def _codigos_por_mencion(texto: str, substitucions: list | None) -> dict:
    """{mención orixinal: código} das substitucións do texto do documento."""
    return {
        _clave_de_mencion(texto[a:b]): novo
        for a, b, novo in substitucions or []
    }


def _redactar_texto_da_imaxe(datos: bytes, codigos_do_documento: dict) -> bytes | None:
    """Anonimiza o que se LE nunha imaxe incrustada nun .docx/.odt (unha
    captura pegada), no mesmo formato. Quen tamén sae no texto do documento
    leva o seu código; o resto, a etiqueta xenérica (non pasa pola pantalla
    de revisión nin polo rexistro). Devolve None se non hai nada que tapar
    ou o formato non se pode ler (EMF, WMF, SVG)."""
    try:
        with Image.open(io.BytesIO(datos)) as imaxe:
            formato, lados = imaxe.format, sorted(imaxe.size, reverse=True)
    except (UnidentifiedImageError, OSError):
        return None
    sufixo = next((s for s, f in imaxes.FORMATOS.items() if f == formato), None)
    if sufixo is None or any(lado < minimo for lado, minimo in zip(lados, _LADOS_MINIMOS_CON_TEXTO)):
        return None

    lingua = idioma.actual()
    with DirectorioTemporal() as directorio:
        entrada = Path(directorio) / f"entrada{sufixo}"
        entrada.write_bytes(datos)
        texto, contexto = imaxes.cargar(str(entrada))
        try:
            entidades, _ = ner.detectar(texto, celas=contexto.get("celas_datos_persoais"))
            substitucions = []
            for e in entidades:
                if e.etiqueta == "PERSOA":
                    etiqueta = "PERSONA" if lingua == "es" else "PERSOA"
                elif e.etiqueta == "DNI_NIE":
                    etiqueta = "DNI_NIE"
                elif e.etiqueta in _ETIQUETA_REDACCION:
                    etiqueta = idioma.etiqueta(_ETIQUETA_REDACCION[e.etiqueta], lingua)
                else:
                    continue
                novo = codigos_do_documento.get(_clave_de_mencion(e.texto), f"[{etiqueta}]")
                substitucions.append((e.inicio, e.fin, novo))
            if not substitucions:
                return None
            substitucions = _clamp_substitucions_a_limites(substitucions, _limites_por_contexto(contexto))
            saida = Path(directorio) / f"saida{sufixo}"
            imaxes.gardar(contexto, _aplicar_substitucions_a_texto(texto, substitucions), str(saida), substitucions)
            return saida.read_bytes()
        finally:
            contexto["documento"].close()


def _redactar_imaxe_incrustada(datos: bytes, codigos_do_documento: dict) -> bytes | None:
    """Texto lido na imaxe e, despois, códigos QR/de barras. None: queda igual."""
    nova = _redactar_texto_da_imaxe(datos, codigos_do_documento)
    sen_codigo = codigos.redactar_imaxe_se_ten_codigo(nova or datos)
    return sen_codigo if sen_codigo is not None else nova


def _redactar_imaxes_docx(documento, codigos_do_documento: dict | None = None) -> None:
    """Percorre TÓDALAS imaxes de TODO o paquete .docx -- `document.part.
    related_parts` só devolve as relacións DIRECTAS do documento
    principal, o que deixaría fóra imaxes en cabeceiras/pés de páxina
    (viven na súa propia HeaderPart/FooterPart, cunhas relacións á parte;
    comprobado que iter_parts() si as atopa, related_parts non) -- e
    substitúe polo branco+etiqueta calquera que conteña un QR ou código
    de barras. `part._blob` non ten setter público en python-docx, pero é
    o atributo real que le `.blob` -- reescribilo directamente xa queda
    recollido ao gardar o documento."""
    for part in list(documento.part.package.iter_parts()):
        if not getattr(part, "content_type", "").startswith("image/"):
            continue
        nova_imaxe = _redactar_imaxe_incrustada(part.blob, codigos_do_documento or {})
        if nova_imaxe is not None:
            part._blob = nova_imaxe


def _redactar_imaxes_odt(documento, codigos_do_documento: dict | None = None) -> None:
    """`documento.Pictures` (odfpy) garda cada imaxe incrustada coma
    {ruta: (tipo, bytes, mimetype)} -- tanto as que xa había ao cargar
    coma as engadidas de novo. Reescribir esa entrada xa abonda, non fai
    falta tocar os propios elementos `draw:image` do XML."""
    for ruta, (tipo, datos, mime) in list(documento.Pictures.items()):
        nova_imaxe = _redactar_imaxe_incrustada(datos, codigos_do_documento or {})
        if nova_imaxe is not None:
            documento.Pictures[ruta] = (tipo, nova_imaxe, mime)


def gardar_documento_estruturado(
    contexto: dict, texto_final: str, ruta_saida: str, substitucions: list | None = None
) -> None:
    """Escribe `texto_final` de volta no documento orixinal.

    Cando se pasan `substitucions` (inicio, fin, texto_novo; coordenadas do
    texto plano completo, tal como as produce `anonimizar_texto_detallado`)
    e o parágrafo non foi tocado á man na revisión, aplícanse por tramos
    -- conservando a mestura de formatos DENTRO dese parágrafo. Se un
    parágrafo si foi editado (o texto xa non coincide co que se obtería
    aplicando as substitucións orixinais), ou non se pasan `substitucions`,
    ese parágrafo cae na reserva: todo el queda co formato do seu primeiro
    anaco de texto.

    Lanza ValueError se o número de liñas do texto (posiblemente editado)
    xa non coincide co número de parágrafos orixinais -- engadir ou quitar
    saltos de liña desaliñaría a escritura, así que non se intenta.

    Para PDF (`contexto["tipo"] == "pdf"`) delega en
    `pdf_estrutura.gardar_pdf_estruturado`, que traballa por páxina en vez
    de por parágrafo -- ver ese módulo para o porqué."""
    if contexto.get("imaxe"):
        imaxes.gardar(contexto, texto_final, ruta_saida, substitucions)
        return
    if contexto["tipo"] == "pdf":
        gardar_pdf_estruturado(contexto, texto_final, ruta_saida, substitucions)
        return
    if contexto["tipo"] in follas_anonimizadas.TIPOS:
        follas_anonimizadas.gardar(contexto, texto_final, ruta_saida, substitucions)
        return

    partes = texto_final.split("\n")
    paragrafos = contexto["paragrafos"]
    textos_orixinais = contexto["textos_orixinais"]
    n_liñas_esperadas = sum(t.count("\n") + 1 for t in textos_orixinais)
    if len(partes) != n_liñas_esperadas:
        raise ValueError(
            f"o texto ten {len(partes)} liña(s) pero o documento orixinal agarda "
            f"{n_liñas_esperadas} (contando saltos de liña manuais dentro de cada "
            f"parágrafo, en {len(paragrafos)} paragrafo(s)) -- non se pode conservar "
            "o formato (evita engadir ou quitar liñas ao revisar o texto)"
        )
    partes = _agrupar_liñas_por_paragrafo(partes, textos_orixinais)

    limites = _limites_paragrafos(textos_orixinais) if substitucions is not None else None

    substituir_por_tramos = (
        _aplicar_substitucions_paragrafo_docx if contexto["tipo"] == "docx"
        else _aplicar_substitucions_paragrafo_odt
    )
    substituir_todo = (
        _substituir_texto_paragrafo_docx if contexto["tipo"] == "docx"
        else _substituir_texto_paragrafo_odt
    )
    # En .docx, ademais de coincidir o texto, os "anacos" (w:r, incluídos
    # os de hyperlinks) teñen que RECONSTRUÍR exactamente o texto
    # orixinal -- se non (estrutura non anticipada), non é seguro
    # aplicar por tramos e cae á reserva (ver A7).
    anacos_coinciden = (
        _anacos_coinciden_co_texto_docx if contexto["tipo"] == "docx"
        else lambda paragrafo, texto_orixinal: True
    )

    for i, (paragrafo, texto_novo) in enumerate(zip(paragrafos, partes)):
        substitucions_locais = None
        if substitucions is not None:
            p_inicio, p_fin = limites[i]
            locais = [
                (s[0] - p_inicio, s[1] - p_inicio, s[2])
                for s in substitucions
                if p_inicio <= s[0] and s[1] <= p_fin
            ]
            if (
                _aplicar_substitucions_a_texto(textos_orixinais[i], locais) == texto_novo
                and anacos_coinciden(paragrafo, textos_orixinais[i])
            ):
                substitucions_locais = locais

        if substitucions_locais is not None:
            substituir_por_tramos(paragrafo, substitucions_locais)
        else:
            substituir_todo(paragrafo, texto_novo)

    # Pasadas independentes do texto por parágrafo: QR/códigos de barras
    # incrustados coma IMAXE, metadatos do paquete (autor, título...) e
    # comentarios/anotacións de revisión -- nada disto forma parte de
    # ningún parágrafo nin substitución, así que se limpa á parte, SEMPRE
    # (mesmo principio ca en `pdf_estrutura._redactar_codigos_da_paxina`).
    codigos_do_documento = _codigos_por_mencion("\n".join(textos_orixinais), substitucions)
    if contexto["tipo"] == "docx":
        _redactar_imaxes_docx(contexto["documento"], codigos_do_documento)
        _limpar_hyperlinks_mailto_docx(contexto["documento"])
        _limpar_comentarios_docx(contexto["documento"])
        _limpar_metadatos_docx(contexto["documento"])
        _limpar_outras_partes_docx(contexto["documento"])
        _quitar_obxectos_incrustados_docx(contexto["documento"])
    else:
        _redactar_imaxes_odt(contexto["documento"], codigos_do_documento)
        _limpar_anotacions_odt(contexto["documento"])
        _limpar_metadatos_odt(contexto["documento"])
        _limpar_outras_partes_odt(contexto["documento"])

    contexto["documento"].save(str(ruta_saida))


# -- anonimizacion ------------------------------------------------------

def _limites_por_contexto(contexto: dict | None) -> list | None:
    if not contexto:
        return None
    if contexto["tipo"] == "pdf":
        return _limites_paxinas(contexto["paxinas"])
    if contexto["tipo"] in follas_anonimizadas.TIPOS:
        return follas_anonimizadas.limites(contexto)  # cela a cela
    # Por liña, non por parágrafo: unha mención que cruza un salto de liña
    # manual dentro do parágrafo ("Antía Varela" + Maiús+Intro + "Doval")
    # quitaríalle unha liña ao texto e `gardar_documento_estruturado` xa
    # non podería escribilo.
    return _limites_paragrafos("\n".join(contexto["textos_orixinais"]).split("\n"))


def _clamp_substitucions_a_limites(substitucions: list, limites: list) -> list:
    """Se unha substitución cruza a fronteira entre dous "contedores"
    (liñas en .docx/.odt, páxinas en .pdf) -- entre parágrafos ou páxinas
    practicamente sempre un erro de detección do NER/patróns esparexendo
    unha mención máis alá do que debería; entre liñas dun parágrafo pode
    ser un nome real partido cun salto manual --, pártese en anacos, un por cada contedor que toca. Isto evita desaliñar
    o número de parágrafos/páxinas do documento orixinal (o que faría
    fallar `gardar_documento_estruturado`/`gardar_pdf_estruturado` xa na
    primeira comprobación, mesmo SEN que un letrado editase nada a man).
    Cada anaco redáctase co MESMO código, así que nunca queda un anaco sen
    redactar."""
    # Os límites van en orde e sen solaparse: buscar co bisect, non percorrer
    # todos (unha folla de cálculo ten miles de celas e de substitucións).
    fins = [b for _, b in limites]
    resultado = []
    for inicio, fin, novo in substitucions:
        tocados = []
        for i in range(bisect.bisect_right(fins, inicio), len(limites)):
            a, b = limites[i]
            if a >= fin:
                break
            if fin > a and inicio < b:
                tocados.append((a, b))
        if len(tocados) <= 1:
            resultado.append((inicio, fin, novo))
            continue
        for a, b in tocados:
            i2, f2 = max(inicio, a), min(fin, b)
            if i2 < f2:
                resultado.append((i2, f2, novo))
    return resultado


def ler_fragmentos(bruto: str) -> list:
    """Cadro "engadir ou xeneralizar" da revisión: un fragmento por liña;
    "texto => substituto" xeneraliza (o substituto vai tal cal), "texto" só
    anonimízao coma persoa (código PERSOA_ novo, o mesmo en todas as súas
    aparicións). Liñas baleiras ignóranse."""
    fragmentos = []
    for liña in (bruto or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not liña.strip():
            continue
        texto, separador, substituto = liña.partition("=>")
        texto = texto.strip()
        if texto:
            fragmentos.append((texto, substituto.strip() if separador else None))
    return fragmentos


def aplicar_decisions(
    texto: str,
    substitucions: list,
    rexistro: RexistroCorrespondencias,
    codigos_descartados: set,
    fragmentos: list,
    contexto: dict | None = None,
) -> tuple:
    """Revisión humana por DECISIÓNS: parte sempre do texto ORIXINAL e das
    substitucións automáticas, nunca dun texto libre editado -- así o
    documento de saída conserva SEMPRE o formato (o PDF non cae a .txt).

    - `codigos_descartados`: persoas que quen revisa marcou coma "non é
      persoa" -> as súas substitucións quítanse (o texto queda á vista).
    - `fragmentos`: [(texto, substituto | None)] (ver `ler_fragmentos`).
      Cada aparición enteira (non dentro doutra palabra) que non estea xa
      tapada substitúese; sen substituto, cun código de persoa novo.

    Devolve (texto_final, substitucions, codigos_novos)."""
    novas = [s for s in substitucions if s[2] not in codigos_descartados]
    codigos_novos = []
    for fragmento, substituto in fragmentos:
        ocupado = sorted((a, b) for a, b, _ in novas)
        aparicions = [
            (m.start(), m.end()) for m in re.finditer(r"(?<!\w)" + re.escape(fragmento) + r"(?!\w)", texto)
            if not any(m.start() < b and a < m.end() for a, b in ocupado)
        ]
        if not aparicions:
            continue
        if substituto is None:
            mencions = [Entidade(a, b, texto[a:b], "PERSOA") for a, b in aparicions]
            codigo, _, _, _ = rexistro.resolver_ou_crear(resolution.Grupo(representante=fragmento, mencions=mencions))
            codigo = idioma.codigo_visible(codigo)
            codigos_novos.append(codigo)
            substituto = codigo
        novas.extend((a, b, substituto) for a, b in aparicions)
    limites = _limites_por_contexto(contexto)
    if limites is not None:
        novas = _clamp_substitucions_a_limites(novas, limites)
    return _aplicar_substitucions_a_texto(texto, novas), novas, codigos_novos


def anonimizar_texto_detallado(
    texto: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
    contexto: dict | None = None,
) -> tuple:
    """Coma `anonimizar_texto`, pero devolve tamén a lista de substitucións
    (inicio, fin, texto_novo) en coordenadas do texto orixinal completo --
    necesaria para escribir de volta un .docx/.odt/.pdf conservando o
    formato orixinal (`gardar_documento_estruturado`). Cando se pasa
    `contexto`, calquera substitución que cruce unha fronteira de
    parágrafo/páxina pártese en anacos (`_clamp_substitucions_a_limites`)
    para non desaliñar a estrutura do documento xa desde aquí."""
    etapas.etapa("detectar")
    entidades, doc = ner.detectar(texto, celas=(contexto or {}).get("celas_datos_persoais"))
    etapas.etapa("agrupar")
    grupos = resolution.agrupar(entidades, texto)
    # Cada aparición física dun documento ten UN só titular aquí (A16: se
    # recibise dúas substitucións coas mesmas coordenadas, a segunda
    # aplicaríase sobre o texto xa modificado e corrompería os veciños).
    titular_do_documento = resolution.documentos_por_grupo(grupos, entidades, texto)
    documentos = [e for e in entidades if id(e) in titular_do_documento]
    lingua = idioma.actual()  # unha soa vez: todo o documento co mesmo prefixo e etiquetas

    substitucions = []  # (inicio, fin, texto_substituto)
    informe_persoas = []

    etapas.etapa("codigos")
    for grupo in grupos:
        codigo, marcado, motivo, posibles_coincidencias = rexistro.resolver_ou_crear(grupo)
        # O rexistro garda PERSOA_n; o documento e a pantalla levan o prefixo do idioma.
        codigo = idioma.codigo_visible(codigo, lingua)
        posibles_coincidencias = [idioma.codigo_visible(c, lingua) for c in posibles_coincidencias or []]
        for mencion in grupo.mencions:
            substitucions.append((mencion.inicio, mencion.fin, codigo))
        for d in documentos:
            if titular_do_documento[id(d)] is grupo:
                substitucions.append((d.inicio, d.fin, codigo))
        informe_persoas.append({
            "codigo": codigo,
            "mencions": [m.texto for m in grupo.mencions],
            "marcado_para_revision": marcado,
            "motivo": idioma.codigos_visibles_no_texto(motivo, lingua) if motivo else motivo,
            "posibles_coincidencias": posibles_coincidencias,
        })

    documentos_cubertos = {id(d) for d in documentos}
    outras_directas = []
    exentos_cargo_publico = []
    for e in entidades:
        etiqueta_saida = _ETIQUETA_REDACCION.get(e.etiqueta)
        if id(e) in documentos_cubertos:
            if e.etiqueta != "DNI_NIE":  # o informe segue amosando pasaportes e documentos de táboa
                outras_directas.append({"tipo": e.etiqueta, "texto": e.texto})
            continue
        if etiqueta_saida:
            substitucions.append((e.inicio, e.fin, f"[{idioma.etiqueta(etiqueta_saida, lingua)}]"))
            outras_directas.append({"tipo": e.etiqueta, "texto": e.texto})
        elif e.etiqueta == "DNI_NIE":
            substitucions.append((e.inicio, e.fin, "[DNI_NIE]"))
            outras_directas.append({"tipo": e.etiqueta, "texto": e.texto})
        elif e.etiqueta == "PERSOA_EXENTA_CARGO_PUBLICO":
            # Non se anonimiza (criterio AEPD, ver ner.py `_CARGOS_EXENTOS_RE`)
            # -- queda no informe para que un letrado poida revisar e corrixir
            # a man se a exención automática se aplicou mal.
            exentos_cargo_publico.append({"texto": e.texto, "cargo": e.cargo})

    limites = _limites_por_contexto(contexto)
    if limites is not None:
        substitucions = _clamp_substitucions_a_limites(substitucions, limites)

    texto_anonimizado = _aplicar_substitucions_a_texto(texto, substitucions)

    etapas.etapa("riscos")
    riscos_mosaico = mosaic.analizar(texto_anonimizado, ner.cargar_modelo(), ficheiro_config)

    # Rede de seguridade final: NON é un recoñecedor máis, é un escaneo
    # do texto XA anonimizado en busca de patróns que aínda parezan datos
    # persoais -- ningunha combinación de spaCy + patróns pode garantir
    # cubrir tódolos formatos posibles nun documento real (ver
    # `risco_residual.py`). Sepárase por confianza para que o letrado
    # saiba distinguir "case seguro un fallo" de "revisión opcional".
    risco_residual = escanear_risco_residual(texto_anonimizado)
    categoria_especial = escanear_categoria_especial(texto_anonimizado)

    informe = {
        "persoas": informe_persoas,
        "identificadores_directos": outras_directas,
        "exentos_cargo_publico": exentos_cargo_publico,
        "riscos_mosaico": [
            {"tipo": r.tipo, "frase": r.frase, "detalle": r.detalle} for r in riscos_mosaico
        ],
        "risco_residual": _avisos_non_anonimizado(contexto) + [
            {"tipo": r.tipo, "texto": r.texto, "confianza": r.confianza, "contexto": r.contexto}
            for r in risco_residual
        ],
        "categoria_especial": [
            {"categoria": a.categoria, "termo": a.termo, "contexto": a.contexto}
            for a in categoria_especial
        ],
        # O que o arquivo de saída xa non leva (follas: gráficos, ligazóns,
        # fórmulas cambiadas polo valor...): [(código, cantos)], para avisar
        # (`follas_anonimizadas.textos_avisos`). Só cantidades, nunca contido.
        "avisos_formato": [list(a) for a in (contexto or {}).get("avisos") or []],
    }
    return texto_anonimizado, informe, substitucions


def anonimizar_texto(
    texto: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
) -> tuple:
    texto_anonimizado, informe, _ = anonimizar_texto_detallado(texto, rexistro, ficheiro_config)
    return texto_anonimizado, informe


def anonimizar_ficheiro(ruta_entrada: str, rexistro: RexistroCorrespondencias, ficheiro_config: str = _CONFIG_POR_DEFECTO) -> tuple:
    texto = cargar_texto(ruta_entrada)
    return anonimizar_texto(texto, rexistro, ficheiro_config)


def nome_ficheiro_anonimizado(
    nome_orixinal: str,
    rexistro: RexistroCorrespondencias,
    persoas_do_documento: list | None = None,
) -> str:
    """Anonimiza nomes de persoas, DNI/NIE e outros identificadores directos
    que aparezan no propio NOME DO FICHEIRO -- caso real atopado cos
    documentos dun expediente real: un ficheiro chamado coma a persoa á
    que se refire ("Certificado poder Jose Luis Lopez Barbazan.pdf") deixaría
    o nome real á vista aínda que o CONTIDO quedase ben anonimizado.

    `persoas_do_documento` (opcional) é `informe["persoas"]` xa calculado
    para o CONTIDO deste mesmo ficheiro (`anonimizar_texto_detallado`) --
    se un nome do ficheiro coincide cunha mención xa resolta aí, reutilízase
    ESE código directamente, sen volver pasar por `resolver_ou_crear`.

    A17 (revisión 21/09/2026): antes desta función SEMPRE resolvía os
    nomes do propio ficheiro coma un texto illado, sen ningunha relación
    co contido -- e coma `resolver_ou_crear` NUNCA fusiona automaticamente
    só por coincidir o nome (protección xeral contra homónimos entre
    documentos DISTINTOS, ver `registry.resolver_ou_crear`), cada chamada
    creaba un código NOVO. Resultado: o contido dicía "PERSOA_000005" pero
    o nome de ficheiro dicía "PERSOA_000006", e chamar isto outra vez
    (coma faille o zip, que tamén anonimiza cartafoles) daba "PERSOA_000007".
    Coma este é o MESMO documento, non hai risco de confundir dúas persoas
    distintas: se o nome xa se viu no contido, é seguro reutilizar o
    código sen crear un rexistro novo.

    Sen `persoas_do_documento` (chamada solta, sen contido de referencia)
    compórtase coma antes: créase código novo coa lóxica conservadora de
    sempre.

    "_"/"-" trócanse por espazos SÓ para a detección (1 carácter por 1,
    non desprazan posicións -- mesmo truco ca coa suavización de
    maiúsculas en `ner.py`), xa que son os separadores máis habituais en
    nomes de ficheiro ("Jose_Luis_Lopez_Barbazan.pdf"); o resto do nome
    (partes non detectadas) mantense tal cal, separadores incluídos."""
    ruta = Path(nome_orixinal)
    stem_orixinal = ruta.stem
    stem_normalizado = stem_orixinal.replace("_", " ").replace("-", " ")

    entidades, _ = ner.detectar(stem_normalizado)
    if not entidades:
        return nome_orixinal

    codigo_por_nome = {}
    for persoa in persoas_do_documento or []:
        for mencion in persoa.get("mencions", []):
            codigo_por_nome[resolution.normalizar(mencion)] = persoa["codigo"]

    dnis = [e for e in entidades if e.etiqueta == "DNI_NIE"]
    grupos = resolution.agrupar(entidades, stem_normalizado)
    substitucions = []
    dnis_xa_substituidos_ids = set()  # mesma protección ca A16, ver anonimizar_texto_detallado

    for grupo in grupos:
        codigo = codigo_por_nome.get(resolution.normalizar(grupo.representante))
        if not codigo:
            codigo, _, _, _ = rexistro.resolver_ou_crear(grupo)
            codigo = idioma.codigo_visible(codigo)
        for mencion in grupo.mencions:
            substitucions.append((mencion.inicio, mencion.fin, codigo))
        if grupo.dni:
            for d in dnis:
                if id(d) in dnis_xa_substituidos_ids:
                    continue
                if d.texto == grupo.dni or d.texto.upper().replace("-", "") == grupo.dni:
                    substitucions.append((d.inicio, d.fin, codigo))
                    dnis_xa_substituidos_ids.add(id(d))

    # Un DNI SOLTO (sen nome de persoa preto para agrupalo dentro do propio
    # nome de ficheiro, coma "DNI 30014811Z escaneado.pdf") queda por
    # defecto coma "[DNI_NIE]" xenérico -- `resolution.agrupar` esixe un
    # nome preto para poder ligalo a unha persoa. Se ese DNI xa está
    # rexistrado (a persoa xa apareceu no contido do documento, por
    # exemplo), mellor usar o código da persoa, coherente co resto dos
    # seus documentos.
    dnis_cubertos = {s[0] for s in substitucions}
    for d in dnis:
        if d.inicio in dnis_cubertos:
            continue
        codigo = rexistro.codigo_por_dni(d.texto)
        if codigo:
            codigo = idioma.codigo_visible(codigo)
        substitucions.append((d.inicio, d.fin, codigo or "[DNI_NIE]"))

    if not substitucions:
        return nome_orixinal

    novo_stem = _aplicar_substitucions_a_texto(stem_orixinal, substitucions)
    return novo_stem + ruta.suffix


def _anonimizar_cartafoles_ruta(
    cartafol: PurePosixPath,
    rexistro: RexistroCorrespondencias,
    persoas_do_documento: list | None = None,
) -> PurePosixPath:
    """Anonimiza CADA compoñente dun camiño de cartafol por separado,
    mantendo a estrutura de subcartafoles (A10) -- reutiliza
    `nome_ficheiro_anonimizado` para cada compoñente, mesma lóxica ca no
    nome do propio ficheiro: un cartafol chamado coma unha persoa
    ("Cliente Xosé Manuel Carballo Portela/nota.txt") deixaría o nome real
    á vista aínda que o ficheiro final xa quedase ben anonimizado."""
    return PurePosixPath(
        *(
            nome_ficheiro_anonimizado(compoñente, rexistro, persoas_do_documento)
            for compoñente in cartafol.parts
        )
    )


def ruta_saida_por_defecto(
    ruta_entrada: str,
    cartafol_saida: str | None = None,
    rexistro: RexistroCorrespondencias | None = None,
    persoas_do_documento: list | None = None,
    ruta_provisional_propia: str | None = None,
) -> str:
    """Para .docx/.odt/.pdf/imaxes/.csv/.xlsx/.ods e .zip mantén a mesma extensión (conserva formato,
    ou estrutura de cartafoles no caso do zip), e un .md segue sendo .md;
    para calquera outro formato de entrada, garda coma .txt plano. Sen `cartafol_saida`, o
    ficheiro final vai canda o orixinal (comportamento de sempre); con el,
    vai nese cartafol en vez de alí. Se se pasa `rexistro`, o NOME do
    ficheiro tamén se anonimiza (`nome_ficheiro_anonimizado`) -- útil
    cando o propio nome do ficheiro orixinal xa menciona a persoa ou o
    seu DNI. `persoas_do_documento` (opcional, `informe["persoas"]` do
    CONTIDO xa procesado deste mesmo ficheiro) evita que o nome de
    ficheiro reciba un código distinto ao do contido (A17).

    `ruta_provisional_propia` (opcional): a ruta que XA se usou para
    escribir provisionalmente ESTE MESMO ficheiro (patrón "escribir a un
    nome provisional, logo calcular o nome final e renomear" que usan
    `web._procesar_automatico` e `cli.main`) -- non conta coma colisión
    contra si mesma na comprobación de A18, xa que ese ficheiro
    provisional vai desaparecer (renomearse) nesta mesma chamada."""
    ruta_p = Path(ruta_entrada)
    sufixo = ruta_p.suffix.lower()
    nome_ficheiro = ruta_p.name
    if rexistro is not None:
        nome_ficheiro = nome_ficheiro_anonimizado(nome_ficheiro, rexistro, persoas_do_documento)
    stem = Path(nome_ficheiro).stem
    if sufixo in FORMATOS_CON_ESTRUTURA or sufixo in (".zip", ".md"):
        extension_saida = ".anonimizado" + sufixo
    else:
        extension_saida = ".anonimizado.txt"
    cartafol = Path(cartafol_saida) if cartafol_saida else ruta_p.parent

    # A18 (revisión 21/09/2026): ao procesar TODO un cartafol cara a un
    # `cartafol_saida` PLANO (sen manter a estrutura de subcartafoles),
    # dous ficheiros de entrada con distinto camiño pero o MESMO nome
    # (p.ex. "A/demanda.pdf" e "B/demanda.pdf") calculaban exactamente a
    # mesma ruta de saída -- o segundo sobrescribía o primeiro EN SILENCIO,
    # sen aviso ningún, perda real de contido xa anonimizado. Se a ruta xa
    # existe (doutro ficheiro deste mesmo lote, xa escrito), engádese un
    # contador ata atopar unha ruta libre -- nunca se sobrescribe nada xa
    # escrito por esta mesma execución.
    ruta_propia = Path(ruta_provisional_propia).resolve() if ruta_provisional_propia else None
    ruta_saida = cartafol / (stem + extension_saida)
    contador = 2
    while ruta_saida.exists() and ruta_saida.resolve() != ruta_propia:
        ruta_saida = cartafol / (f"{stem}-{contador}" + extension_saida)
        contador += 1
    return str(ruta_saida)


# Copia Markdown dunha pasada anterior (`copia_md.ruta_copia`):
# "demanda.anonimizado.pdf.md".
_COPIA_MD_ANTERIOR = re.compile(r"\.anonimizado\.[^.]+$")


def listar_ficheiros_soportados(cartafol: str) -> tuple[list, list]:
    """Percorre `cartafol` recursivamente (informe: "que anonimice todos
    os arquivos do cartafol"). Devolve (soportados, omitidos) coma listas
    de rutas absolutas ordenadas -- cada soportado procésase coma un
    documento á parte, cunha sesión de revisión propia, igual ca se se
    tivese indicado un por un.

    Os resultados dunha pasada anterior (`<nome>.anonimizado.<ext>`, ver
    `ruta_saida_por_defecto`) NON se volven procesar como entrada -- se se
    repite un cartafol co mesmo cartafol de saída (ou sen ningún: saen
    canda o orixinal), senón se anonimizarían as propias copias xa
    anonimizadas e o cartafol encheríase de `.anonimizado.anonimizado`.
    O mesmo coas copias Markdown (`demanda.anonimizado.pdf.md`). Van a
    `omitidos`.

    Os `.zip` van en `soportados` (`EXTENSIONS_ENTRADA`): quen procesa o
    lote ábreos con `preparar_zip`/`gardar_zip_preparado`; un
    `.anonimizado.zip` anterior vai a `omitidos` coma os demais."""
    raiz = Path(cartafol)
    soportados, omitidos = [], []
    for ruta in sorted(raiz.rglob("*")):
        if ruta.is_dir():
            continue
        stem = ruta.stem.lower()
        if (ruta.suffix.lower() in EXTENSIONS_ENTRADA and not stem.endswith(".anonimizado")
                and not _COPIA_MD_ANTERIOR.search(stem)):
            soportados.append(str(ruta))
        else:
            omitidos.append(str(ruta))
    return soportados, omitidos


# Un .zip (dado directamente ou atopado dentro dun cartafol) procésase en dúas
# fases: `preparar_zip` anonimiza o CONTIDO de cada documento a un temporal, no
# seu sitio da orde do lote; `gardar_zip_preparado` pon despois os nomes
# (entradas, cartafoles internos) e escribe o zip de saída. Quen procesa un
# cartafol chama á segunda ao rematar o lote enteiro: así un nome de persoa no
# nome do zip ou dun cartafol interno nunca crea un código no rexistro ANTES
# de que apareza no contido dun documento posterior (os códigos e o aviso de
# posible homónimo saen igual ca sen o zip -- ver `nome_ficheiro_anonimizado`).

MAX_DESCOMPRIMIDO = 2 * 1024**3  # bytes que un lote descomprime en total dos .zip (contra zip bombs)
EXTENSIONS_ENTRADA = (*EXTENSIONS_ANONIMIZABLES, ".zip")  # o que se procesa dentro dun cartafol


class ZipRexeitado(Exception):
    """Un .zip que non se abre enteiro: `motivo` é "zip_demasiado_grande",
    "zip_cifrado" (con contrasinal), "zip_ilexible" (danado) ou
    "ocr_parado" (o lector de imaxes cae unha e outra vez). Non se escribe
    nada del, nin a medias."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


class LimiteDescompresion:
    """Bytes que aínda se poden descomprimir neste lote (compartido por
    todos os .zip dun mesmo cartafol)."""

    def __init__(self, maximo: int | None = None):
        self.queda = MAX_DESCOMPRIMIDO if maximo is None else maximo


def _ruta_segura_zip(nome: str) -> PurePosixPath:
    """Ruta dunha entrada dun .zip sen `..`, raíz nin unidade (`C:`): os
    nomes do zip de saída saen desta ruta, así que un `../../x.pdf` nunca
    leva a que, ao descomprimir o zip anonimizado, algo caia fóra do seu
    cartafol."""
    partes = []
    for parte in nome.replace("\\", "/").split("/"):
        if parte in ("", ".", "..") or _UNIDADE.fullmatch(parte):
            continue
        # `C:nota.txt` (unidade relativa), `a:b` (fluxo alternativo en NTFS) e
        # `<>"|?*`: en Windows o nome cambiaría ao escribir ou descomprimir e
        # podería pisar outra entrada. Windows tamén quita o punto ou espazo final.
        parte = _CARACTERES_INVALIDOS.sub("_", parte).rstrip(" .")
        partes.append(parte or "_")
    return PurePosixPath(*partes) if partes else PurePosixPath("_")


_UNIDADE = re.compile(r"[A-Za-z]:")
_CARACTERES_INVALIDOS = re.compile(r'[<>:"|?*\x00-\x1f]')


def _escribir_no_zip(zip_saida: zipfile.ZipFile, orixe: Path, nome: str) -> None:
    """Copia `orixe` ao zip co nome `nome` TAL CAL: `ZipFile.write` pasaría o
    nome por `os.path.splitdrive`/`normpath` (en Windows `C:x` -> `x`), e
    entón a comprobación de nomes repetidos xa non valería."""
    info = zipfile.ZipInfo(nome, date_time=time.localtime()[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    info.file_size = orixe.stat().st_size  # para que decida zip64 se fai falla
    with orixe.open("rb") as entrada, zip_saida.open(info, "w") as saida:
        shutil.copyfileobj(entrada, saida, 1 << 20)


# Temporais propios, co PID do proceso que os creou detrás do prefixo:
# "anonimizador-zip-1234-xxxx" (no temporal do sistema: o orixinal que se
# está a procesar e os anonimizados á espera dos nomes) e
# ".anonimizando-1234-xxxx.zip.tmp" (no cartafol de saída, mentres se
# escribe o zip).
_PREFIXO_TEMPORAL = "anonimizador-zip-"
_PREFIXO_SAIDA_TEMPORAL = ".anonimizando-"
# Temporais de zip que este proceso está a usar agora (os do propio proceso
# que non estean aquí xa son órfos: un borrado que fallou antes). O bloqueo
# evita borrar un recén creado por outro fío antes de que se apunte.
_TEMPORAIS_EN_USO: set = set()
_BLOQUEO_TEMPORAIS = threading.Lock()


def _proceso_vivo(pid: int) -> bool:
    """Se o proceso `pid` segue vivo. Na dúbida (sen permiso para
    preguntar, erro calquera), vivo: nunca se borra o temporal doutro
    proceso aberto. Un PID reutilizado por outro programa tamén conta coma
    vivo (o temporal queda para máis adiante: o lado seguro)."""
    if pid == os.getpid():
        return True
    try:
        if os.name == "nt":
            return _proceso_vivo_windows(pid)
        os.kill(pid, 0)  # POSIX: o sinal 0 só pregunta (en Windows mataría o proceso)
    except ProcessLookupError:
        return False
    except Exception:  # noqa: BLE001
        return True
    return True


def _proceso_vivo_windows(pid: int) -> bool:
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    manexo = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not manexo:
        return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER: non hai tal proceso
    try:
        codigo = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(manexo, ctypes.byref(codigo)):
            return True
        return codigo.value == 259  # STILL_ACTIVE
    finally:
        kernel32.CloseHandle(manexo)


def limpar_temporais_orfos(cartafol: Path, prefixo: str) -> None:
    """Borra en `cartafol` os temporais propios (`prefixo` + PID) dun proceso
    que xa non existe: se o programa morreu a medias (pechar a xanela,
    apagar), alí pode quedar un orixinal dun zip ou un zip a medio escribir.
    Os doutra instancia aberta (ou do propio proceso) non se tocan; os que
    non levan o prefixo, tampouco. Nunca falla: o que non se poida borrar
    queda para a próxima vez."""
    patron = re.compile(re.escape(prefixo) + r"(\d+)-")
    try:
        entradas = list(cartafol.iterdir())
    except OSError:
        return
    with _BLOQUEO_TEMPORAIS:
        for ruta in entradas:
            coincide = patron.match(ruta.name)
            if not coincide:
                continue
            pid = int(coincide.group(1))
            if pid == os.getpid():
                # Do propio proceso: só os temporais de zip que xa non se usan
                # (un borrado que fallou antes); nunca un zip a medio escribir.
                if prefixo != _PREFIXO_TEMPORAL or str(ruta) in _TEMPORAIS_EN_USO:
                    continue
            elif _proceso_vivo(pid):
                continue
            try:
                if ruta.is_dir() and not ruta.is_symlink():
                    shutil.rmtree(ruta, ignore_errors=True)
                else:
                    ruta.unlink(missing_ok=True)
            except OSError:
                pass


def _pechar_contexto(contexto) -> None:
    """Pecha o documento de PyMuPDF dun contexto (PDF), se o hai. Nunca falla."""
    documento = contexto.get("documento") if isinstance(contexto, dict) else None
    if documento is not None and type(documento).__module__.split(".")[0] in ("pymupdf", "fitz"):
        try:
            documento.close()
        except Exception:  # noqa: BLE001
            pass


def _anonimizar_entrada_zip(preparado, zip_entrada, info, ruta, numero, rexistro, ficheiro_config, copia_md,
                            vixia) -> None:
    """Extrae UN documento do zip ao temporal (nome neutro), anonimízao e
    borra o orixinal. Se non se pode ler ou anonimizar, queda omitido
    (`documento_ilexible`, ou `ocr_fallou` se caeu o lector de imaxes):
    nunca entra no zip de saída."""
    from . import markdown_ia

    nome = info.filename
    sufixo = ruta.suffix.lower()
    cartafol = preparado.dir / str(numero)
    cartafol.mkdir()
    tmp_entrada = cartafol / ("documento" + sufixo)
    contexto = None
    try:
        with zip_entrada.open(info) as orixe, tmp_entrada.open("wb") as saida:
            shutil.copyfileobj(orixe, saida, 1 << 20)
        with vixia.ficheiro():
            texto, contexto = cargar_documento_estruturado(str(tmp_entrada))
            texto_anon, informe, substitucions = anonimizar_texto_detallado(
                texto, rexistro, ficheiro_config, contexto=contexto
            )
            # ANTES de gardar: gardar un PDF redacta `contexto["documento"]` no sitio.
            texto_md = markdown_ia.copia_do_anonimizador(
                contexto, texto_anon, substitucions, sufixo) if copia_md else None
            if contexto and sufixo in FORMATOS_CON_ESTRUTURA:
                extension = ".anonimizado" + sufixo
                tmp_saida = cartafol / ("anonimizado" + sufixo)
                gardar_documento_estruturado(contexto, texto_anon, str(tmp_saida), substitucions)
            else:
                extension = ".anonimizado.md" if sufixo == ".md" else ".anonimizado.txt"
                tmp_saida = cartafol / "anonimizado.txt"
                tmp_saida.write_text(texto_anon, encoding="utf-8")
        tmp_md = None
        if texto_md is not None:  # a disco: un lote pode ter moitos zips grandes
            tmp_md = cartafol / "copia.md"
            tmp_md.write_text(texto_md, encoding="utf-8")
    except Exception as e:  # noqa: BLE001 -- un documento roto non entra no zip nin para os demais
        import traceback
        traceback.print_exc()
        preparado.omitir(nome, "ocr_fallou" if isinstance(e, OcrFallido) else "documento_ilexible")
        preparado.fallos.append(diagnostico.fallo(e))
        return
    finally:
        # Pechar o documento (PyMuPDF ten o PDF aberto: en Windows non se
        # podería borrar, WinError 32) e borrar o orixinal xa. Se aínda así
        # non se pode, queda para `limpar()`: nunca é un erro do zip.
        _pechar_contexto(contexto)
        contexto = None
        _borrar_con_reintentos(tmp_entrada)
    preparado.entradas.append((nome, ruta, extension, tmp_saida, tmp_md, informe))


class ZipPreparado:
    """Contido xa anonimizado dun .zip, en temporais, á espera dos nomes
    (`gardar_zip_preparado`). `limpar()` borra os temporais."""

    def __init__(self, ruta_entrada: str):
        self.ruta_entrada = ruta_entrada
        # Prefixo co PID: `limpar_temporais_orfos` recoñéceo se o proceso morre.
        with _BLOQUEO_TEMPORAIS:
            self._tmp = DirectorioTemporal(prefix=f"{_PREFIXO_TEMPORAL}{os.getpid()}-")
            self.dir = Path(self._tmp.name)
            _TEMPORAIS_EN_USO.add(str(self.dir))
        self.entradas = []  # (nome orixinal, ruta segura, extensión de saída, ficheiro anonimizado, copia .md ou None, informe)
        self.omitidos = []  # nomes orixinais das entradas que NON van no zip de saída
        self.motivos = {}  # nome orixinal -> motivo da omisión
        self.omisions = []  # (nome orixinal, motivo), unha por entrada omitida
        self.fallos = []  # `diagnostico.fallo` das entradas que deron erro

    def omitir(self, nome: str, motivo: str) -> None:
        self.omitidos.append(nome)
        self.motivos[nome] = motivo
        self.omisions.append((nome, motivo))

    @property
    def informes(self) -> dict:
        """Informe de cada documento, por nome. Un zip pode ter dúas
        entradas co MESMO nome: a segunda e seguintes levan " (2)", " (3)"...
        para que ningún informe (nin o seu aviso de fugas) tape a outro."""
        return {clave: informe for clave, (*_, informe) in zip(self.claves(), self.entradas)}

    def claves(self) -> list:
        """Nome único de cada entrada (ver `informes`), na orde do zip."""
        usadas, claves = set(), []
        for nome, *_ in self.entradas:
            clave, n = nome, 1
            while clave in usadas:  # tamén se xa hai unha entrada chamada "x (2)"
                n += 1
                clave = f"{nome} ({n})"
            usadas.add(clave)
            claves.append(clave)
        return claves

    def persoas(self) -> list:
        """Persoas de todos os documentos do zip (para os nomes)."""
        return [p for *_, informe in self.entradas for p in informe["persoas"]]

    def limpar(self) -> bool:
        """Borra os temporais (con reintentos, sen lanzar nunca:
        `DirectorioTemporal`). Devolve False se o cartafol `dir` non se
        puido borrar enteiro: quen chama debe dicilo (pode levar o orixinal
        que se estaba a procesar ou documentos xa anonimizados); bórrao
        `limpar_temporais_orfos` noutra execución."""
        self._tmp.cleanup()
        with _BLOQUEO_TEMPORAIS:
            _TEMPORAIS_EN_USO.discard(str(self.dir))
        return not self.dir.exists()


def preparar_zip(
    ruta_entrada: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
    copia_md: bool = False,
    limite: LimiteDescompresion | None = None,
    vixia: Vixia | None = None,
) -> ZipPreparado:
    """Fase 1 dun .zip: le e anonimiza o CONTIDO de cada documento soportado
    (.pdf, .docx, .odt, .txt, .md e imaxes) a temporais. Os nomes, despois
    (`gardar_zip_preparado`).

    Primeiro descomprímese todo (e compróbase): un zip danado, con
    contrasinal ou que descomprimiría máis do que queda en `limite` lanza
    `ZipRexeitado` sen anonimizar nada. Despois, un documento concreto que
    non se pode ler ou anonimizar queda fóra do zip de saída (omitido, co
    motivo), sen parar os demais. Non van nunca no zip de saída: o que non
    se pode analizar (`formato`), os metadatos de macOS (`__MACOSX/`,
    `._*`) e un .zip dentro do zip (`zip_dentro_de_zip`: só se abre un
    nivel).

    Antes de nada bórranse os temporais órfos que deixase este programa se
    morreu a medias noutra execución (`limpar_temporais_orfos`)."""
    limpar_temporais_orfos(Path(tempfile.gettempdir()), _PREFIXO_TEMPORAL)
    limite = limite or LimiteDescompresion()
    vixia = vixia or Vixia()  # a do lote, se o zip vai nun
    preparado = ZipPreparado(ruta_entrada)
    try:
        try:
            zip_entrada = zipfile.ZipFile(ruta_entrada)
        except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, EOFError) as e:
            raise ZipRexeitado("zip_ilexible") from e
        candidatos = []
        with zip_entrada:
            for info in zip_entrada.infolist():
                if info.is_dir():
                    continue
                nome = info.filename
                ruta = _ruta_segura_zip(nome)
                sufixo = ruta.suffix.lower()
                if "__MACOSX" in ruta.parts or ruta.name.startswith("._"):
                    preparado.omitir(nome, "metadatos_macos")
                elif sufixo == ".zip":
                    preparado.omitir(nome, "zip_dentro_de_zip")
                elif sufixo not in EXTENSIONS_ANONIMIZABLES:
                    preparado.omitir(nome, "formato")
                elif info.flag_bits & 0x1:
                    raise ZipRexeitado("zip_cifrado")
                else:
                    candidatos.append((info, ruta))
            if sum(info.file_size for info, _ in candidatos) > limite.queda:
                raise ZipRexeitado("zip_demasiado_grande")
            # 1) Comprobar o zip enteiro SEN escribir nada a disco: CRC e
            # tamaño real. Un zip danado ou que mente rexéitase antes de
            # anonimizar nada.
            usados = 0
            try:
                for info, _ in candidatos:
                    with zip_entrada.open(info) as orixe:
                        while bloque := orixe.read(1 << 20):
                            usados += len(bloque)
                            # Defensa por se a libraría entregase máis do declarado
                            # (CPython non: corta no `file_size` e dá CRC mal).
                            if usados > limite.queda:
                                raise ZipRexeitado("zip_demasiado_grande")
            except ZipRexeitado:
                raise
            except Exception as e:  # noqa: BLE001 -- CRC mal, datos truncados...: zip danado
                raise ZipRexeitado("zip_ilexible") from e
            limite.queda -= usados

            # 2) Cada orixinal extráese xusto antes de procesalo e bórrase
            # despois: se o programa morre a medias, no temporal queda como
            # moito un orixinal (con nome neutro), non o zip enteiro.
            for numero, (info, ruta) in enumerate(candidatos):
                if vixia.parado:
                    raise ZipRexeitado("ocr_parado")
                _anonimizar_entrada_zip(
                    preparado, zip_entrada, info, ruta, numero, rexistro, ficheiro_config, copia_md, vixia)
    except BaseException:
        preparado.limpar()
        raise
    return preparado


def _borrar_con_reintentos(ruta: Path) -> bool:
    """Borra `ruta` reintentando un pouco: en Windows un antivirus ou o
    indexador poden telo aberto un instante (PermissionError). Devolve se
    xa non existe."""
    for intento in range(6):
        try:
            ruta.unlink(missing_ok=True)
            return True
        except OSError:
            if intento == 5:
                return False
            gc.collect()
            time.sleep(0.25)
    return False


def gardar_zip_preparado(
    preparado: ZipPreparado,
    ruta_saida: str,
    rexistro: RexistroCorrespondencias,
) -> dict:
    """Fase 2 dun .zip: anonimiza os nomes das entradas e dos cartafoles
    internos (compoñente a compoñente, A10) e escribe o zip de saída coa
    mesma estrutura, máis a copia .md de cada documento se se pediu. Para os
    nomes úsanse as persoas de todos os documentos do zip (primeiro as do
    propio documento): un cartafol "Cliente Xosé Carballo/" recibe o
    código co que Xosé Carballo aparece dentro. Dous nomes que quedan
    iguais despois de anonimizar levan contador (nunca se pisan).

    Escríbese primeiro a un temporal de nome neutro no mesmo cartafol
    (`.anonimizando-*.zip.tmp`) e só ao rematar enteiro substitúe a
    `ruta_saida` (`substituir_con_reintentos`: PermissionError transitorio
    en Windows). Se algo falla (tamén esa substitución), bórrase o temporal
    e un `ruta_saida` que xa existise queda tal cal: nunca un zip a medias
    nin un completo anterior pisado por un incompleto. Non borra os
    temporais do contido (`preparado.limpar()`)."""
    from . import copia_md as modulo_copia_md

    persoas_zip = preparado.persoas()
    usados = set()
    saidas = []  # nome no zip de saída de cada entrada, na orde de `preparado.entradas`
    destino = Path(ruta_saida)
    limpar_temporais_orfos(destino.parent, _PREFIXO_SAIDA_TEMPORAL)
    descritor, nome_tmp = tempfile.mkstemp(
        prefix=f"{_PREFIXO_SAIDA_TEMPORAL}{os.getpid()}-", suffix=".zip.tmp", dir=destino.parent)
    os.close(descritor)
    tmp_zip = Path(nome_tmp)
    try:
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zip_saida:
            for nome, ruta, extension, tmp_saida, tmp_md, informe in preparado.entradas:
                persoas = persoas_zip + informe["persoas"]  # as propias, as últimas: gañan
                stem = PurePosixPath(nome_ficheiro_anonimizado(ruta.name, rexistro, persoas)).stem
                cartafol = _anonimizar_cartafoles_ruta(ruta.parent, rexistro, persoas)
                nome_saida = str(cartafol / (stem + extension))
                contador = 2
                while nome_saida.casefold() in usados:
                    nome_saida = str(cartafol / (f"{stem}-{contador}" + extension))
                    contador += 1
                usados.add(nome_saida.casefold())
                _escribir_no_zip(zip_saida, tmp_saida, nome_saida)
                saidas.append(nome_saida)
                nome_copia = modulo_copia_md.ruta_copia(nome_saida)
                if tmp_md is not None and nome_copia:
                    _escribir_no_zip(zip_saida, tmp_md, nome_copia)
                    usados.add(nome_copia.casefold())
        substituir_con_reintentos(tmp_zip, destino)
    except BaseException:
        _borrar_con_reintentos(tmp_zip)
        raise
    claves = preparado.claves()
    return {
        # Un por entrada, na orde do zip (tamén se hai nomes repetidos).
        "documentos": [
            {"nome": nome, "saida": saida, "informe": informe}
            for (nome, *_, informe), saida in zip(preparado.entradas, saidas)
        ],
        "ficheiros": preparado.informes,  # por nome único (`ZipPreparado.claves`)
        "saidas": dict(zip(claves, saidas)),
        "omitidos": list(preparado.omitidos),
        "motivos": dict(preparado.motivos),
        "omisions": list(preparado.omisions),  # (nome, motivo), tamén con nomes repetidos
    }


def anonimizar_zip(
    ruta_entrada: str,
    ruta_saida: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
    copia_md: bool = False,
    limite: LimiteDescompresion | None = None,
) -> dict:
    """Anonimiza cada ficheiro soportado (.pdf, .docx, .odt, .txt, .md e
    imaxes) dentro dun .zip, mantendo a estrutura de cartafoles: as dúas
    fases (`preparar_zip` e `gardar_zip_preparado`) seguidas.

    Conserva o formato e a extensión orixinais para .docx/.odt/.pdf e as
    imaxes coma en `anonimizar_e_gardar` (`pdf_estrutura.py` para o caso de
    PDF, con ou sen texto nativo; `imaxes.py`). O orixinal NUNCA se inclúe
    no zip de saída baixo ningún concepto -- só a versión xa anonimizada.

    Calquera outro tipo de ficheiro (planos CAD, HEIC...) NON se pode
    analizar en busca de datos persoais e por seguridade NON se inclúe no
    zip de saída -- queda listado en `omitidos` do informe devolto (e o
    motivo en `motivos`), para que quede constancia explícita do que non se
    puido revisar.

    Os nomes de CARTAFOL tamén se anonimizan compoñente a compoñente
    (`_anonimizar_cartafoles_ruta`) -- un cartafol chamado coma unha
    persoa ("Cliente Xosé Manuel Carballo Portela/nota.txt") deixaría o
    nome real á vista aínda que o ficheiro final quedase ben anonimizado
    (A10). As entradas de metadatos do propio ZIP xerados por macOS
    (`__MACOSX/` e ficheiros `._*`) NON se tentan procesar -- son copias
    de metadatos de Finder, non documentos reais -- e quedan en
    `omitidos`.

    Con `copia_md`, cada documento leva ao lado, dentro do zip, a súa copia
    Markdown (`markdown_ia.copia_do_anonimizador`). Un zip que non se pode
    abrir enteiro lanza `ZipRexeitado` e non escribe nada."""
    preparado = preparar_zip(ruta_entrada, rexistro, ficheiro_config, copia_md, limite)
    try:
        return gardar_zip_preparado(preparado, ruta_saida, rexistro)
    finally:
        preparado.limpar()


def anonimizar_e_gardar(
    ruta_entrada: str,
    ruta_saida: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
    copia_md: bool = False,
) -> tuple:
    """Anonimiza `ruta_entrada` e garda en `ruta_saida`. Conserva o formato
    orixinal (incluída a mestura de formatos dentro de cada parágrafo)
    cando a entrada é .docx/.odt/.pdf/imaxe/.csv/.xlsx/.ods E a saída pide a mesma extensión; en
    calquera outro caso garda coma texto plano. Con `copia_md`, garda
    ademais a copia Markdown (`markdown_ia.copia_do_anonimizador`) en
    `<ruta_saida>.md`."""
    texto_anonimizado, informe, _ = anonimizar_e_gardar_detallado(
        ruta_entrada, ruta_saida, rexistro, ficheiro_config, copia_md=copia_md
    )
    return texto_anonimizado, informe


def anonimizar_e_gardar_detallado(
    ruta_entrada: str,
    ruta_saida: str,
    rexistro: RexistroCorrespondencias,
    ficheiro_config: str = _CONFIG_POR_DEFECTO,
    copia_md: bool = False,
) -> tuple:
    """Coma `anonimizar_e_gardar`, pero devolve tamén as substitucións (as
    necesita a revisión posterior dun documento procesado en automático)."""
    from . import copia_md as modulo_copia_md
    from . import markdown_ia

    texto, contexto = cargar_documento_estruturado(ruta_entrada)
    texto_anonimizado, informe, substitucions = anonimizar_texto_detallado(
        texto, rexistro, ficheiro_config, contexto=contexto
    )
    # ANTES de gardar: gardar un PDF redacta `contexto["documento"]` no sitio.
    texto_md = markdown_ia.copia_do_anonimizador(
        contexto, texto_anonimizado, substitucions, Path(ruta_entrada).suffix) if copia_md else None

    if conserva_formato(contexto, ruta_saida):
        gardar_documento_estruturado(contexto, texto_anonimizado, ruta_saida, substitucions)
    else:
        Path(ruta_saida).write_text(texto_anonimizado, encoding="utf-8")
    if texto_md is not None:
        modulo_copia_md.escribir(texto_md, ruta_saida)

    return texto_anonimizado, informe, substitucions
