"""Follas de cálculo (.csv e .xlsx) anonimizadas CONSERVANDO o formato.

Antes un `.csv` entraba coma texto plano (`read_text`) e saía coma
`.anonimizado.txt`, e un `.xlsx` nin se podía ler (binario). Aquí cada cela
é un tramo do texto que se anonimiza (`contexto["pezas"]`), e ao gardar o
valor anonimizado de cada tramo volve á súa cela.

Texto que ve o NER e a revisión: unha liña por fila, as celas separadas por
tabulador (só as que teñen texto); no .xlsx, antes das filas de cada folla,
unha liña co nome da folla, e despois delas unha por cada comentario. As
substitucións pártense por cela (`limites`), así que nunca se escriben
nunha cela allea nin desaliñan as filas.

Columnas de dato persoal: se a cabeceira dunha columna é un rótulo coñecido
("Nombre", "Apellidos", "DNI/NIE"...; `taboas_pdf.papel_da_cabeceira`), as
súas celas van ao NER coma `celas_datos_persoais` -- a mesma detección por
columna cás táboas dos PDF.

.csv: reescríbese co mesmo delimitador, fin de liña e codificación (se o
texto anonimizado xa non cabe nesa codificación, UTF-8 con BOM); as mesmas
filas e columnas, cela a cela. Non ten escondites (`ESCONDITES.md`).

.xlsx: o libro de saída CONSTRÚESE DE NOVO e só leva o que se copia aquí
expresamente (lista branca), nunca unha copia do paquete orixinal:
  - Copia: todas as follas (tamén as agochadas, co seu estado) co nome
    anonimizado; os valores das celas (o texto e os números anonimizados;
    datas e booleanos tal cal); o estilo das celas (letra, recheo, bordos,
    aliñación, protección) e o formato numérico (salvo os que levan texto
    literal: ver `_formato_numerico_seguro`); celas combinadas, ancho e alto
    e estado agochado de columnas e filas, paneis fixos; os comentarios
    (texto anonimizado, SEN autor).
  - Fórmulas: só se conservan as que non levan texto literal nin
    referencias a outras follas, libros ou nomes (`_formula_segura`); as
    demais quedan co valor que gardou o programa, anonimizado coma
    calquera outra cela (se non o gardou, a cela queda baleira).
  - Borra (non se copia): metadatos (`docProps`: autor, empresa...),
    comentarios con fíos e lista de persoas (`threadedComments`,
    `persons`), nomes definidos, gráficos, imaxes, formas e caixas de
    texto, ligazóns (queda só o texto da cela), validacións de datos,
    formato condicional, filtros, cabeceiras e pés de impresión,
    configuración de impresión, ligazóns externas, macros e calquera
    parte que openpyxl non entenda.
Sen dependencias do NER: isto só le e escribe (o NER vai en `pipeline`).
"""

from __future__ import annotations

import bisect
import csv
import datetime
import io
import re
from copy import copy
from dataclasses import dataclass
from pathlib import Path

FORMATOS = (".csv", ".xlsx")
TIPOS = tuple(f[1:] for f in FORMATOS)

# Filas onde se busca a cabeceira dunha táboa (igual ca nas táboas dos PDF).
_FILAS_CABECEIRA_MAXIMAS = 3
# Nome dunha folla de Excel: ata 31 caracteres e sen []:*?/\
_NOME_FOLLA_PROHIBIDO = re.compile(r"[\[\]:*?/\\]")
_MAX_NOME_FOLLA = 31


@dataclass
class Peza:
    """Tramo [inicio, fin) do texto que vai a unha cela, ao nome dunha folla
    ou a un comentario. `clase`: "cela", "titulo" ou "comentario"."""
    inicio: int
    fin: int
    clase: str
    folla: int
    fila: int = 0
    columna: int = 0
    orixinal: object = None  # o valor da cela (xlsx): un número que non cambia queda número


class _Texto:
    """Constrúe o texto e as pezas. Cada liña é unha lista de pezas
    separadas por tabulador."""

    def __init__(self):
        self.partes: list = []
        self.lonxitude = 0
        self.pezas: list = []
        self.liñas: list = []  # índices de pezas de cada liña

    def liña(self, pezas: list) -> None:
        """`pezas`: (texto, clase, folla, fila, columna, orixinal)."""
        if self.liñas:
            self._engadir("\n")
        indices = []
        for n, (texto, *resto) in enumerate(pezas):
            if n:
                self._engadir("\t")
            inicio = self.lonxitude
            self._engadir(texto)
            indices.append(len(self.pezas))
            self.pezas.append(Peza(inicio, self.lonxitude, *resto))
        self.liñas.append(indices)

    def _engadir(self, texto: str) -> None:
        self.partes.append(texto)
        self.lonxitude += len(texto)

    def texto(self) -> str:
        return "".join(self.partes)


class _Avisos:
    """O que o arquivo de saída xa non leva (ou leva cambiado), para
    avisalo: código -> cantas veces. `lista()` vai a `contexto["avisos"]`
    (e de aí a `informe["avisos_formato"]`); os textos, `textos_avisos`."""

    ORDE = (
        "agochado", "metadatos", "comentarios_autor", "comentarios_fios", "anotacions_autor", "nomes_definidos",
        "graficos", "imaxes", "formas", "obxectos", "ligazons", "ligazons_externas", "formulas_valor",
        "formulas_baleiras", "formato_numerico", "validacions", "formato_condicional", "filtros",
        "cabeceiras_pes", "proteccion", "cambios", "macros", "miniatura", "configuracion",
    )

    def __init__(self):
        self.contas: dict = {}

    def contar(self, codigo: str, n: int = 1) -> None:
        if n:
            self.contas[codigo] = self.contas.get(codigo, 0) + n

    def lista(self) -> list:
        return [(codigo, self.contas[codigo]) for codigo in self.ORDE if self.contas.get(codigo)]


def textos_avisos(avisos) -> list:
    """Textos para a persoa (no idioma da interface) dos `contexto["avisos"]`
    / `informe["avisos_formato"]`: só cantidades, nunca contido do arquivo."""
    from . import idioma

    return [idioma.t(f"follas.aviso.{codigo}", n=n) for codigo, n in (avisos or [])]


def _sen_retornos(texto: str) -> str:
    """Saltos de liña dentro dunha cela coma "\n": a revisión web devolve
    o texto con "\n" (o navegador manda "\r\n" e `web.confirmar` normalízao)
    e un "\r" deixaría o texto revisado sen casar co orixinal."""
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def _celas_datos_persoais(texto: str, pezas: list) -> list:
    """`CelaDatoPersoal` das columnas con cabeceira de dato persoal, folla a
    folla. A cabeceira búscase nas primeiras filas con texto."""
    from .taboas_pdf import CABECEIRA, CelaDatoPersoal, papel_da_cabeceira

    celas = []
    por_folla: dict = {}
    for peza in pezas:
        if peza.clase == "cela":
            por_folla.setdefault(peza.folla, {}).setdefault(peza.fila, []).append(peza)
    for folla, filas in por_folla.items():
        orde = sorted(filas)
        papeis, fila_cabeceira = {}, None
        for fila in orde[:_FILAS_CABECEIRA_MAXIMAS]:
            papeis = {p.columna: papel for p in filas[fila]
                      if (papel := papel_da_cabeceira(texto[p.inicio:p.fin], mixtas=True))}
            if papeis:
                fila_cabeceira = fila
                break
        if fila_cabeceira is None:
            continue
        for fila in orde:
            if fila < fila_cabeceira:
                continue
            for peza in filas[fila]:
                papel = papeis.get(peza.columna)
                if papel is None or peza.fin <= peza.inicio:
                    continue
                tipo = CABECEIRA if fila == fila_cabeceira else papel
                # `fila` única no documento: une "Apelidos | Nome" da mesma persoa.
                celas.append(CelaDatoPersoal(tipo, [(peza.inicio, peza.fin)], fila=folla * 10**7 + fila))
    return celas


def _contexto(tipo: str, construtor: _Texto, **resto) -> tuple:
    texto = construtor.texto()
    pezas = construtor.pezas
    return texto, {
        "tipo": tipo,
        "texto_orixinal": texto,
        "pezas": pezas,
        "liñas": construtor.liñas,
        "limites": [(p.inicio, p.fin) for p in pezas],
        "celas_datos_persoais": _celas_datos_persoais(texto, pezas),
        **resto,
    }


def cargar(ruta: str) -> tuple:
    """(texto, contexto) dun .csv ou .xlsx (ver o docstring do módulo)."""
    sufixo = Path(ruta).suffix.lower()
    if sufixo == ".csv":
        return _cargar_csv(ruta)
    if sufixo == ".xlsx":
        return _cargar_xlsx(ruta)
    raise ValueError(f"Formato de folla non soportado: {sufixo}")


def limites(contexto: dict) -> list:
    return contexto["limites"]


# -- valores finais de cada peza ----------------------------------------------

def _textos_por_substitucions(contexto: dict, substitucions: list) -> list:
    """Texto final de cada peza: as substitucións que a tocan, recortadas
    á peza. Calquera carácter dunha cela cuberto por unha substitución
    substitúese (nunca queda medio nome); o que caia entre celas
    (tabuladores, saltos) non se escribe en ningures."""
    orixinal = contexto["texto_orixinal"]
    ordenadas = sorted(substitucions, key=lambda s: (s[0], s[1]))
    inicios = [s[0] for s in ordenadas]
    fin_maximo = 0
    fins_ata = []  # fin máximo ata cada substitución (para saber onde empezar a buscar)
    for s in ordenadas:
        fin_maximo = max(fin_maximo, s[1])
        fins_ata.append(fin_maximo)
    textos = []
    for peza in contexto["pezas"]:
        a, b = peza.inicio, peza.fin
        primeira = bisect.bisect_right(fins_ata, a)
        ultima = bisect.bisect_left(inicios, b)
        locais = []
        for inicio, fin, novo in ordenadas[primeira:max(primeira, ultima)]:
            i2, f2 = max(inicio, a), min(fin, b)
            if i2 < f2:
                locais.append((i2 - a, f2 - a, novo))
        texto = orixinal[a:b]
        for inicio, fin, novo in sorted(locais, reverse=True):
            texto = texto[:inicio] + novo + texto[fin:]
        textos.append(texto)
    return textos


def _textos_por_liñas(contexto: dict, texto_final: str) -> list:
    """Texto final de cada peza dun texto editado a man na revisión: liña a
    liña e campo a campo (tabulador). Só se o texto orixinal non tiña
    saltos nin tabuladores dentro dunha cela e a estrutura segue igual; se
    non, ValueError (quen garda cae ás substitucións, coma no .docx)."""
    orixinal = contexto["texto_orixinal"]
    pezas = contexto["pezas"]
    if any(c in orixinal[p.inicio:p.fin] for p in pezas for c in "\t\n"):
        raise ValueError("unha cela ten saltos de liña ou tabuladores: non se pode ler o texto editado")
    liñas = texto_final.split("\n") if texto_final else []
    if len(liñas) != len(contexto["liñas"]):
        raise ValueError(f"o texto ten {len(liñas)} liña(s) e a folla agarda {len(contexto['liñas'])}")
    textos = [orixinal[p.inicio:p.fin] for p in pezas]
    for liña, indices in zip(liñas, contexto["liñas"]):
        campos = liña.split("\t")
        if len(campos) != len(indices):
            raise ValueError("unha fila do texto editado xa non ten as mesmas celas")
        for indice, campo in zip(indices, campos):
            textos[indice] = campo
    return textos


def textos_finais(contexto: dict, texto_final: str, substitucions: list | None) -> list:
    if substitucions is not None:
        from .lectura import _aplicar_substitucions_a_texto

        if _aplicar_substitucions_a_texto(contexto["texto_orixinal"], substitucions) == texto_final:
            return _textos_por_substitucions(contexto, substitucions)
    return _textos_por_liñas(contexto, texto_final)


def gardar(contexto: dict, texto_final: str, ruta_saida: str, substitucions: list | None = None) -> None:
    textos = textos_finais(contexto, texto_final, substitucions)
    if contexto["tipo"] == "csv":
        _gardar_csv(contexto, textos, ruta_saida)
    else:
        _gardar_xlsx(contexto, textos, ruta_saida)


def markdown(contexto: dict, texto_final: str, substitucions: list | None = None) -> str:
    """Copia Markdown da folla anonimizada: unha táboa por folla (o nome da
    folla de título no .xlsx) e os comentarios despois."""
    from .formatos._comun import _escapar_cela, _escapar_liña, taboa_ou_liñas

    textos = textos_finais(contexto, texto_final, substitucions)
    follas: dict = {}
    for peza, texto in zip(contexto["pezas"], textos):
        folla = follas.setdefault(peza.folla, {"titulo": None, "filas": {}, "comentarios": []})
        if peza.clase == "titulo":
            folla["titulo"] = texto
        elif peza.clase == "comentario":
            folla["comentarios"].append(texto)
        else:
            folla["filas"].setdefault(peza.fila, {})[peza.columna] = texto
    bloques = []
    for indice in sorted(follas):
        folla = follas[indice]
        if folla["titulo"] is not None:
            bloques.append("## " + _escapar_liña(folla["titulo"]))
        if folla["filas"]:
            columnas = sorted({c for fila in folla["filas"].values() for c in fila})
            filas = [[_escapar_cela(fila.get(c, "")) for c in columnas]
                     for _, fila in sorted(folla["filas"].items())]
            bloques.append(taboa_ou_liñas(filas))
        for comentario in folla["comentarios"]:
            bloques.append("> " + " ".join(comentario.split()))
    return "\n\n".join(b for b in bloques if b) + "\n"


# -- .csv ----------------------------------------------------------------------

def _decodificar(datos: bytes) -> tuple:
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            texto = datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
        if codificacion == "utf-8-sig" and not datos.startswith(b"\xef\xbb\xbf"):
            codificacion = "utf-8"
        return texto, codificacion
    return datos.decode("latin-1"), "latin-1"


def _cargar_csv(ruta: str) -> tuple:
    from .formatos.follas import _delimitador

    texto_ficheiro, codificacion = _decodificar(Path(ruta).read_bytes())
    delimitador = _delimitador(texto_ficheiro) if texto_ficheiro.strip() else ","
    csv.field_size_limit(2 ** 30)
    filas = list(csv.reader(io.StringIO(texto_ficheiro, newline=""), delimiter=delimitador))
    construtor = _Texto()
    for n_fila, fila in enumerate(filas):
        pezas = [(_sen_retornos(valor), "cela", 0, n_fila, n_columna, valor)
                 for n_columna, valor in enumerate(fila) if valor]
        if pezas:
            construtor.liña(pezas)
    return _contexto(
        "csv", construtor, filas=filas, codificacion=codificacion, delimitador=delimitador,
        fin_de_liña="\r\n" if "\r\n" in texto_ficheiro else "\n",
        salto_final=texto_ficheiro.endswith(("\n", "\r")), avisos=[],
    )


def _gardar_csv(contexto: dict, textos: list, ruta_saida: str) -> None:
    filas = [list(fila) for fila in contexto["filas"]]
    for peza, texto in zip(contexto["pezas"], textos):
        # Sen cambios, o valor orixinal (cos seus "\r\n" dentro da cela, se os tiña).
        filas[peza.fila][peza.columna] = peza.orixinal if texto == _sen_retornos(peza.orixinal) else texto
    saida = io.StringIO(newline="")
    escritor = csv.writer(saida, delimiter=contexto["delimitador"], lineterminator=contexto["fin_de_liña"],
                          quoting=csv.QUOTE_MINIMAL)
    escritor.writerows(filas)
    texto = saida.getvalue()
    if not contexto["salto_final"] and texto.endswith(contexto["fin_de_liña"]):
        texto = texto[:-len(contexto["fin_de_liña"])]
    codificacion = contexto["codificacion"]
    try:
        datos = texto.encode(codificacion)
    except UnicodeEncodeError:  # un código ou unha edición que non cabe en cp1252
        datos = texto.encode("utf-8-sig")
    Path(ruta_saida).write_bytes(datos)


# -- .xlsx ---------------------------------------------------------------------

_REFERENCIA_LOCAL = re.compile(r"\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|\$?\d+:\$?\d+")


def _formula_segura(formula) -> bool:
    """Unha fórmula que só leva funcións, operadores, números e
    referencias a celas DA MESMA FOLLA non garda ningún dato: recalcúlase
    das celas xa anonimizadas. Calquera texto literal (`="Ana Pena"`,
    `CELL("filename")`), referencia a outra folla ou libro (`Folla!A1`,
    `[1]`) ou nome definido fai que non o sexa."""
    from openpyxl.formula.tokenizer import Token, Tokenizer

    if not isinstance(formula, str) or not formula.startswith("="):
        return False
    try:
        tokens = Tokenizer(formula).items
    except Exception:  # noqa: BLE001 -- fórmula que non se entende: non é segura
        return False
    for token in tokens:
        if token.type != Token.OPERAND:
            continue
        if token.subtype == Token.TEXT:
            return False
        if token.subtype == Token.RANGE and not _REFERENCIA_LOCAL.fullmatch(token.value):
            return False
    return True


# Funcións que devolven datos do equipo (ruta do arquivo co nome de usuario,
# directorio, sistema): o seu valor gardado non pasa ao arquivo de saída.
# O recoñecedor de rutas (`recognizers._RUTA_USUARIO`, 28/11/2026) xa tapa o
# usuario de "C:\\Users\\AnaPena\\...", pero a ruta leva ademais cartafoles e
# o nome do arquivo ("...\\Clientes\\Ana Pena\\[Expediente Pena.xlsx]"), que
# poden ser nomes que o NER non ve pegados a "\\" e "[": decisión, seguir
# baleirándoas (ese valor non é contido escrito pola persoa, é do equipo).
_FUNCIONS_DO_EQUIPO = re.compile(r"\b(?:CELL|CELDA|INFO|INFORMACION|INFORMACIÓN)\s*\(", re.I)


def _texto_numero(valor) -> str:
    if isinstance(valor, int):
        return str(valor)
    if valor == int(valor) and abs(valor) < 1e15:
        return str(int(valor))
    return repr(valor)


def _plan_da_cela(cela, valor_gardado, avisos: "_Avisos | None" = None):
    """(texto para o NER ou None, valor que se escribe se non hai texto).
    O texto vai a unha peza; o valor, tal cal. Unha fórmula que non queda
    cóntase en `avisos` (cambiada polo seu valor, ou baleirada)."""
    from openpyxl.worksheet.formula import ArrayFormula, DataTableFormula

    avisos = avisos if avisos is not None else _Avisos()
    valor = cela.value
    if isinstance(valor, (ArrayFormula, DataTableFormula)) or cela.data_type == "f":
        if cela.data_type == "f" and _formula_segura(valor):
            return None, ("formula", valor)
        if _FUNCIONS_DO_EQUIPO.search(str(getattr(valor, "text", valor) or "")):
            avisos.contar("formulas_baleiras")
            return None, None  # CELL("filename"), INFO("directory"): rutas co usuario do equipo
        valor = valor_gardado  # o que mostraba o programa: anonimízase coma unha cela máis
        avisos.contar("formulas_baleiras" if valor is None or valor == "" else "formulas_valor")
    if valor is None:
        return None, None
    if isinstance(valor, bool) or isinstance(valor, (datetime.datetime, datetime.date, datetime.time,
                                                      datetime.timedelta)):
        return None, ("valor", valor)
    if isinstance(valor, (int, float)):
        return _texto_numero(valor), ("valor", valor)
    texto = str(valor)
    return (_sen_retornos(texto) if texto else None), ("valor", texto)


_PROPIEDADES_CON_DATOS = ("creator", "lastModifiedBy", "title", "subject", "keywords", "description", "category")
_CABECEIRAS_E_PES = ("oddHeader", "oddFooter", "evenHeader", "evenFooter", "firstHeader", "firstFooter")


def _avisos_do_paquete_xlsx(ruta: str, libro, avisos: _Avisos) -> None:
    """Avisos das partes do paquete que non se copian (mírase o zip: openpyxl
    non le as formas nin os fíos de comentarios)."""
    import zipfile

    with zipfile.ZipFile(ruta) as zf:
        nomes = zf.namelist()
        formas = 0
        for nome in nomes:
            if re.fullmatch(r"xl/drawings/drawing\d*\.xml", nome):
                xml = zf.read(nome).decode("utf-8", errors="ignore")
                formas += len(re.findall(r"<(?:\w+:)?sp[ >]", xml))
        app = zf.read("docProps/app.xml").decode("utf-8", errors="ignore") if "docProps/app.xml" in nomes else ""
        core = zf.read("docProps/core.xml").decode("utf-8", errors="ignore") if "docProps/core.xml" in nomes else ""
    avisos.contar("graficos", sum(1 for n in nomes if re.fullmatch(r"xl/charts/chart\d*\.xml", n)))
    avisos.contar("imaxes", sum(1 for n in nomes if n.startswith("xl/media/")))
    avisos.contar("formas", formas)
    avisos.contar("obxectos", sum(1 for n in nomes if n.startswith("xl/embeddings/")))
    avisos.contar("comentarios_fios", int(any(n.startswith(("xl/threadedComments/", "xl/persons/")) for n in nomes)))
    avisos.contar("ligazons_externas", sum(1 for n in nomes if re.fullmatch(r"xl/externalLinks/externalLink\d*\.xml", n)))
    avisos.contar("cambios", int(any(n.startswith("xl/revisions/") for n in nomes)))
    avisos.contar("macros", int(any(n.lower().endswith("vbaproject.bin") for n in nomes)))
    # Do core.xml, non de `libro.properties` (openpyxl pon "openpyxl" de autor se non hai).
    metadatos = re.search(r"<(?:\w+:)?(?:%s)\b[^>]*>\s*[^<\s]" % "|".join(_PROPIEDADES_CON_DATOS), core) \
        or "docProps/custom.xml" in nomes or re.search(r"<(?:Company|Manager)>[^<]", app)
    avisos.contar("metadatos", int(bool(metadatos)))
    nomes_definidos = len(libro.defined_names) + sum(len(getattr(f, "defined_names", {})) for f in libro.worksheets)
    avisos.contar("nomes_definidos", nomes_definidos)


def _avisos_da_folla_xlsx(folla, avisos: _Avisos) -> None:
    agochada = folla.sheet_state != "visible" \
        or any(d.hidden for d in folla.row_dimensions.values()) \
        or any(d.hidden for d in folla.column_dimensions.values())
    avisos.contar("agochado", int(agochada))
    avisos.contar("validacions", len(folla.data_validations.dataValidation))
    avisos.contar("formato_condicional", len(folla.conditional_formatting))
    avisos.contar("filtros", int(bool(folla.auto_filter.ref)))
    cabeceiras = any(getattr(getattr(folla.HeaderFooter, nome, None), parte, None) is not None
                     and getattr(getattr(folla.HeaderFooter, nome), parte).text
                     for nome in _CABECEIRAS_E_PES for parte in ("left", "center", "right"))
    avisos.contar("cabeceiras_pes", int(bool(cabeceiras)))
    avisos.contar("configuracion", int(bool(folla.print_title_rows or folla.print_title_cols or folla.print_area)))
    avisos.contar("proteccion", int(bool(folla.protection.sheet)))


def _cargar_xlsx(ruta: str) -> tuple:
    import openpyxl

    libro = openpyxl.load_workbook(ruta, data_only=False, keep_links=False)
    valores = openpyxl.load_workbook(ruta, data_only=True, keep_links=False)
    construtor = _Texto()
    avisos = _Avisos()
    _avisos_do_paquete_xlsx(ruta, libro, avisos)
    plan = {}  # (folla, fila, columna) -> ("formula"|"valor", valor) para as celas sen peza
    for n_folla, (folla, folla_valores) in enumerate(zip(libro.worksheets, valores.worksheets)):
        construtor.liña([(_sen_retornos(folla.title), "titulo", n_folla, 0, 0, folla.title)])
        _avisos_da_folla_xlsx(folla, avisos)
        comentarios = []
        filas: dict = {}
        for (fila, columna), cela in sorted(folla._cells.items()):
            texto, valor = _plan_da_cela(cela, folla_valores.cell(fila, columna).value, avisos)
            if cela.hyperlink is not None:
                avisos.contar("ligazons")
            if cela.has_style and _formato_numerico_seguro(cela.number_format) != cela.number_format:
                avisos.contar("formato_numerico")
            if cela.comment is not None and cela.comment.text and (cela.comment.author or "").strip():
                avisos.contar("comentarios_autor")
            if texto is not None:
                filas.setdefault(fila, []).append((texto, "cela", n_folla, fila, columna, valor[1]))
            elif valor is not None:
                plan[(n_folla, fila, columna)] = valor
            if cela.comment is not None and cela.comment.text:
                comentarios.append((_sen_retornos(cela.comment.text), "comentario", n_folla, fila, columna, None))
        for fila in sorted(filas):
            construtor.liña(filas[fila])
        for comentario in comentarios:
            construtor.liña([comentario])
    return _contexto("xlsx", construtor, libro=libro, plan=plan, avisos=avisos.lista())


def _formato_numerico_seguro(formato: str) -> str:
    """O formato numérico pode levar texto literal (`0" Ana Pena"`,
    `\\A\\n\\a`, `[$Ana]`): se este ten máis de tres letras, "General"
    (as unidades curtas -- "€", "kg", "EUR" -- quedan)."""
    literal = "".join(re.findall(r'"([^"]*)"', formato)) + "".join(re.findall(r"\\(.)", formato)) + \
        "".join(re.findall(r"\[\$([^\]-]*)", formato))
    if sum(c.isalpha() for c in literal) > 3:
        return "General"
    return formato


def _nome_folla(texto: str, usados: set, numero: int) -> str:
    nome = _NOME_FOLLA_PROHIBIDO.sub("_", texto).strip().strip("'")[:_MAX_NOME_FOLLA] or f"Folla{numero + 1}"
    base, contador = nome, 2
    while nome.lower() in usados:
        sufixo = f" ({contador})"
        nome = base[:_MAX_NOME_FOLLA - len(sufixo)] + sufixo
        contador += 1
    usados.add(nome.lower())
    return nome


def _copiar_estilo(orixe, destino) -> None:
    if not orixe.has_style:
        return
    destino.font = copy(orixe.font)
    destino.fill = copy(orixe.fill)
    destino.border = copy(orixe.border)
    destino.alignment = copy(orixe.alignment)
    destino.protection = copy(orixe.protection)
    destino.number_format = _formato_numerico_seguro(orixe.number_format)


def _escribir_valor(cela, valor, e_texto: bool = False) -> None:
    cela.value = valor
    if e_texto and isinstance(valor, str) and valor.startswith("="):
        cela.data_type = "s"  # texto que empeza por "=": non converter nunha fórmula


def _gardar_xlsx(contexto: dict, textos: list, ruta_saida: str) -> None:
    import openpyxl
    from openpyxl.comments import Comment

    libro = contexto["libro"]
    novo = openpyxl.Workbook()
    novo.remove(novo.active)
    titulos, valores, comentarios = {}, {}, {}
    for peza, texto in zip(contexto["pezas"], textos):
        if peza.clase == "titulo":
            titulos[peza.folla] = texto
        elif peza.clase == "comentario":
            comentarios[(peza.folla, peza.fila, peza.columna)] = texto
        else:
            orixinal = peza.orixinal
            if not isinstance(orixinal, str) and texto == _texto_numero(orixinal):
                valores[(peza.folla, peza.fila, peza.columna)] = (orixinal, False)
            elif isinstance(orixinal, str) and texto == _sen_retornos(orixinal):
                valores[(peza.folla, peza.fila, peza.columna)] = (orixinal, True)
            else:
                valores[(peza.folla, peza.fila, peza.columna)] = (texto, True)

    usados: set = set()
    for n_folla, folla in enumerate(libro.worksheets):
        destino = novo.create_sheet(_nome_folla(titulos.get(n_folla, ""), usados, n_folla))
        destino.sheet_state = folla.sheet_state
        for (fila, columna), cela in folla._cells.items():
            clave = (n_folla, fila, columna)
            if clave in valores:
                nova = destino.cell(fila, columna)
                _escribir_valor(nova, *valores[clave])
            elif clave in contexto["plan"]:
                clase, valor = contexto["plan"][clave]
                nova = destino.cell(fila, columna)
                _escribir_valor(nova, valor, e_texto=clase == "valor")
            elif cela.has_style:
                nova = destino.cell(fila, columna)
            else:
                continue
            _copiar_estilo(cela, nova)
        for clave, texto in comentarios.items():
            if clave[0] == n_folla and texto:
                destino.cell(clave[1], clave[2]).comment = Comment(texto, "")
        for rango in folla.merged_cells.ranges:
            destino.merge_cells(str(rango))
        for letra, dimension in folla.column_dimensions.items():
            nova = destino.column_dimensions[letra]
            nova.width = dimension.width
            nova.hidden = dimension.hidden
            nova.min, nova.max = dimension.min, dimension.max
        for numero, dimension in folla.row_dimensions.items():
            nova = destino.row_dimensions[numero]
            nova.height = dimension.height
            nova.hidden = dimension.hidden
        destino.freeze_panes = folla.freeze_panes

    if not novo.worksheets:
        novo.create_sheet("Folla1")
    if all(f.sheet_state != "visible" for f in novo.worksheets):
        novo.worksheets[0].sheet_state = "visible"  # Excel non abre un libro sen ningunha folla visible
    novo.active = next(i for i, f in enumerate(novo.worksheets) if f.sheet_state == "visible")
    # Metadatos en branco (openpyxl pon "openpyxl" coma autor).
    novo.properties.creator = None
    novo.properties.lastModifiedBy = None
    # As fórmulas conservadas non levan valor gardado: que o programa as calcule ao abrir.
    novo.calculation.fullCalcOnLoad = True
    novo.save(str(ruta_saida))
