"""Follas de cálculo (.csv, .xlsx e .ods) anonimizadas CONSERVANDO o formato.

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
.ods: coma o .xlsx, constrúese de novo (lista branca): ver a sección .ods
máis abaixo.

Avisos: o que o arquivo de saída xa non leva (ou leva cambiado) cóntase en
`contexto["avisos"]` [(código, cantos)]; `pipeline` pásao a
`informe["avisos_formato"]` e `textos_avisos` dá os textos (web, liña de
comandos, Reductor). Só cantidades, nunca contido do arquivo.

Rutas co usuario do equipo nas celas ("C:\\Users\\AnaPena\\..."): tápaas
o recoñecedor común (`recognizers._RUTA_USUARIO`), coma en calquera formato.
Sen dependencias do NER: isto só le e escribe (o NER vai en `pipeline`).
"""

from __future__ import annotations

import bisect
import csv
import datetime
import io
import re
from copy import copy
from dataclasses import dataclass, replace
from pathlib import Path

FORMATOS = (".csv", ".xlsx", ".ods")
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


# Avisos que falan do arquivo de saída: cando só sae o .md (Reductor), alí o
# agochado vese, así que levan texto propio ("follas.aviso_md.*").
_AVISOS_PROPIOS_DO_MD = frozenset({"agochado", "filtros"})


def textos_avisos(avisos, so_md: bool = False) -> list:
    """Textos para a persoa (no idioma da interface) dos `contexto["avisos"]`
    / `informe["avisos_formato"]`: só cantidades, nunca contido do arquivo.
    `so_md`: non se escribe ningunha folla de saída, só o .md (Reductor)."""
    from . import idioma

    return [idioma.t(f"follas.{'aviso_md' if so_md and codigo in _AVISOS_PROPIOS_DO_MD else 'aviso'}.{codigo}",
                     n=n) for codigo, n in (avisos or [])]


def _sen_retornos(texto: str) -> str:
    """Saltos de liña dentro dunha cela coma "\n": a revisión web devolve
    o texto con "\n" (o navegador manda "\r\n" e `web.confirmar` normalízao)
    e un "\r" deixaría o texto revisado sen casar co orixinal."""
    return texto.replace("\r\n", "\n").replace("\r", "\n")


def _celas_datos_persoais(texto: str, pezas: list) -> list:
    """`CelaDatoPersoal` das celas de dato persoal, folla a folla. Primeiro
    as táboas xiradas (`taboas_pdf.celas_xiradas`: rótulos en columna, unha
    persoa por columna); o resto das filas, por columnas (`_celas_por_columna`)."""
    from .taboas_pdf import CelaDatoPersoal, celas_xiradas

    celas = []
    por_folla: dict = {}
    for peza in pezas:
        if peza.clase == "cela":
            por_folla.setdefault(peza.folla, {}).setdefault(peza.fila, []).append(peza)
    for folla, filas in por_folla.items():
        orde = sorted(filas)
        xiradas, ocupadas = celas_xiradas(
            [(fila, {p.columna: texto[p.inicio:p.fin] for p in filas[fila]}) for fila in orde])
        if not xiradas:
            celas += _celas_por_columna(texto, folla, filas, orde)
            continue
        peza_en = {(p.fila, p.columna): p for fila in ocupadas for p in filas.get(fila, ())}
        for x in xiradas:
            p = peza_en[x.fila, x.columna]
            # Persoas numeradas por riba de calquera fila posible (Excel: 1.048.576).
            celas.append(CelaDatoPersoal(x.tipo, [(p.inicio, p.fin)], folla * 10**7 + 5 * 10**6 + x.persoa,
                                         x.nome_completo))
        tramo: list = []
        for fila in [*orde, None]:
            if fila is not None and fila not in ocupadas:
                tramo.append(fila)
            elif tramo:
                celas += _celas_por_columna(texto, folla, filas, tramo)
                tramo = []
    return celas


def _celas_por_columna(texto: str, folla: int, filas: dict, orde: list) -> list:
    """As celas das columnas de dato persoal das filas `orde`: pola cabeceira
    (búscase nas primeiras filas con texto) e, nas columnas das que non di
    nada ou se non a hai, polo contido (`papeis_da_taboa`)."""
    from .taboas_pdf import CABECEIRA, CelaDatoPersoal, papeis_da_taboa, papel_da_cabeceira

    papeis, fila_cabeceira = {}, None
    for fila in orde[:_FILAS_CABECEIRA_MAXIMAS]:
        papeis = {p.columna: papel for p in filas[fila]
                  if (papel := papel_da_cabeceira(texto[p.inicio:p.fin], mixtas=True))}
        if papeis:
            fila_cabeceira = fila
            break
    desde = orde if fila_cabeceira is None else orde[orde.index(fila_cabeceira):]
    ancho = 1 + max(p.columna for fila in desde for p in filas[fila])
    valores = []
    for fila in desde:
        valores.append([""] * ancho)
        for p in filas[fila]:
            valores[-1][p.columna] = texto[p.inicio:p.fin]
    extra, primeira = papeis_da_taboa(valores) if len(valores) > 1 else ([], 1)
    papeis = {**{c: papel for c, papel in enumerate(extra) if papel}, **papeis}
    if not papeis:
        return []
    if fila_cabeceira is None and primeira:
        fila_cabeceira = orde[0]
    celas = []
    for fila in orde:
        if fila_cabeceira is not None and fila < fila_cabeceira:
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
    """(texto, contexto) dun .csv, .xlsx ou .ods (ver o docstring do módulo)."""
    sufixo = Path(ruta).suffix.lower()
    if sufixo == ".csv":
        return _cargar_csv(ruta)
    if sufixo == ".xlsx":
        return _cargar_xlsx(ruta)
    if sufixo == ".ods":
        return _cargar_ods(ruta)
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
    elif contexto["tipo"] == "ods":
        _gardar_ods(contexto, textos, ruta_saida)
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
        if _FUNCIONS_DO_EQUIPO.search(str(getattr(valor, "text", valor) or "")):
            avisos.contar("formulas_baleiras")
            return None, None  # CELL("filename"), INFO("directory"): rutas co usuario do equipo
        if cela.data_type == "f" and _formula_segura(valor):
            return None, ("formula", valor)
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


def _avisos_da_folla_xlsx(folla, folla_valores, visibilidade, avisos: _Avisos) -> None:
    agochada = folla.sheet_state != "visible" \
        or any(d.hidden for d in folla.row_dimensions.values()) \
        or any(d.hidden for d in folla.column_dimensions.values()) \
        or visibilidade.ten_contido_invisible(folla, folla_valores)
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

    from .formatos.visibilidade import VisibilidadeXlsx

    libro = openpyxl.load_workbook(ruta, data_only=False, keep_links=False)
    valores = openpyxl.load_workbook(ruta, data_only=True, keep_links=False)
    construtor = _Texto()
    avisos = _Avisos()
    _avisos_do_paquete_xlsx(ruta, libro, avisos)
    visibilidade = VisibilidadeXlsx(libro)
    plan = {}  # (folla, fila, columna) -> ("formula"|"valor", valor) para as celas sen peza
    for n_folla, (folla, folla_valores) in enumerate(zip(libro.worksheets, valores.worksheets)):
        construtor.liña([(_sen_retornos(folla.title), "titulo", n_folla, 0, 0, folla.title)])
        _avisos_da_folla_xlsx(folla, folla_valores, visibilidade, avisos)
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
            # openpyxl non escribe un ancho 0 (a columna volvería verse): queda agochada.
            nova.hidden = dimension.hidden or dimension.width == 0
            nova.min, nova.max = dimension.min, dimension.max
        for numero, dimension in folla.row_dimensions.items():
            nova = destino.row_dimensions[numero]
            nova.height = dimension.height
            nova.hidden = dimension.hidden or dimension.height == 0  # idem co alto 0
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


# -- .ods ----------------------------------------------------------------------
#
# Coma o .xlsx: o documento de saída CONSTRÚESE DE NOVO con odfpy e só leva o
# que se copia aquí (lista branca). Copia: as follas (tamén as agochadas, co
# seu estado) co nome anonimizado; os valores (texto e números anonimizados;
# datas, horas e booleanos tal cal); filas e columnas agochadas, anchos e
# altos; celas combinadas (e o texto das cubertas, anonimizado); as
# anotacións (texto anonimizado, SEN `dc:creator` nin `dc:date`); un estilo
# de cela reducido a letra, cor, fondo, bordos e aliñación (só atributos
# coñecidos, nunca texto); as fórmulas sen texto literal nin referencias a
# outras follas, libros ou nomes. Non copia: `meta.xml` (queda só o xerador),
# `settings.xml`, `Thumbnails/`, imaxes, gráficos e obxectos (`Object N/`),
# formas e caixas de texto, ligazóns (`text:a`: queda o texto), rexistro de
# cambios, nomes definidos, validacións, filtros, formato condicional,
# cabeceiras e pés, estilos con nome, formatos de número, macros.

_MAX_REPETICIONS_ODS = 10000  # filas ou celas con contido repetidas que se expanden; máis, erro (non se perde nada calado)
_MAX_COLUMNAS_ODS = 16384
_REFERENCIA_ODS = re.compile(
    r"\[\.\$?[A-Z]{1,3}(?:\$?\d+)?(?::\.\$?[A-Z]{1,3}(?:\$?\d+)?)?\]")
_NUMERO_ODS = re.compile(r"-?\d+(?:\.\d+)?(?:[Ee][-+]?\d+)?")
_DATA_ODS = re.compile(r"-?\d{4,}-\d\d-\d\d(?:T\d\d:\d\d:\d\d(?:\.\d+)?)?")
_HORA_ODS = re.compile(r"-?P(?:\d+D)?T?(?:\d+H)?(?:\d+M)?(?:\d+(?:\.\d+)?S)?")
_MOEDA_ODS = re.compile(r"[A-Z]{3}")
_VALOR_ESTILO_SEGURO = re.compile(r"[\w#.%(), +-]{1,64}")
_FORMAS_ODS = ("custom-shape", "rect", "ellipse", "line", "polyline", "polygon", "path", "connector", "caption",
               "measure", "circle", "regular-polygon", "control")
_CAMPOS_ODS = ("sheet-name", "page-number", "page-count", "date", "time", "file-name", "title", "chapter")


def _ns_ods():
    from odf import namespaces

    return namespaces


def _atributos_estilo_ods() -> dict:
    ns = _ns_ods()
    bordos = [(ns.FONS, f"border{lado}") for lado in ("", "-top", "-bottom", "-left", "-right")]
    return {
        "table-cell-properties": {(ns.FONS, "background-color"), (ns.FONS, "wrap-option"),
                                  (ns.STYLENS, "vertical-align"), (ns.FONS, "padding"), *bordos},
        "text-properties": {(ns.FONS, "font-weight"), (ns.FONS, "font-style"), (ns.FONS, "color"),
                            (ns.FONS, "font-size"), (ns.STYLENS, "text-underline-style"),
                            (ns.STYLENS, "text-underline-width"), (ns.STYLENS, "text-underline-color")},
        "paragraph-properties": {(ns.FONS, "text-align")},
    }


def _formula_ods_segura(formula) -> bool:
    """Coma `_formula_segura` para a sintaxe OpenFormula (`of:=SUM([.A1:.A3])`):
    só funcións, operadores, números e referencias DA MESMA FOLLA (`[.A1]`).
    Texto literal, outra folla (`[$Folla2.A1]`), outro libro, nomes
    definidos ou funcións do equipo (CELL, INFO) fan que non o sexa."""
    if not isinstance(formula, str):
        return False
    corpo = re.sub(r"^(?:of|oooc|msoxl):", "", formula)
    if not corpo.startswith("=") or _FUNCIONS_DO_EQUIPO.search(corpo):
        return False
    corpo = corpo[1:]
    if any(c in corpo for c in "\"'#{}"):
        return False
    resto = _REFERENCIA_ODS.sub(" 0 ", corpo)
    if "[" in resto or "]" in resto or "$" in resto:
        return False
    for nome in re.finditer(r"[A-Za-z_][\w.]*", resto):
        if not resto[nome.end():].lstrip().startswith("("):
            return False  # un nome que non é unha función: nome definido
    return True


@dataclass
class _CelaOds:
    """O que se escribe dunha cela do .ods (ademais do seu texto, que vai a unha peza)."""
    tipo: str = "string"  # office:value-type de saída: string, float, percentage, currency, date, time, boolean
    valor: str | None = None  # office:value / date-value / time-value / boolean-value (xa validado)
    moeda: str | None = None
    formula: str | None = None  # só se é segura
    cuberta: bool = False
    columnas: int = 1  # number-columns-spanned
    filas: int = 1  # number-rows-spanned
    estilo: str | None = None  # clave de `contexto["estilos"]`
    texto: str | None = None  # texto orixinal (o que vai ao NER), se ten
    comentario: bool = False


def _paragrafos_cela_ods(cela) -> list:
    from .lectura import _texto_paragrafo_odt

    ns = _ns_ods()
    return [_texto_paragrafo_odt(f) for f in cela.childNodes
            if getattr(f, "qname", None) in ((ns.TEXTNS, "p"), (ns.TEXTNS, "h"))]


def _anotacion_ods(cela):
    ns = _ns_ods()
    for fillo in cela.childNodes:
        if getattr(fillo, "qname", None) == (ns.OFFICENS, "annotation"):
            return fillo
    return None


# Formatos de número do .ods (`number:*-style`): cópiase cada elemento e
# atributo coñecido (nunca o nome orixinal do estilo) se o texto literal do
# formato (`number:text`, o símbolo da moeda) non ten máis de tres letras
# (coma `_formato_numerico_seguro` no .xlsx: "€", "%", "kg", "EUR" quedan;
# `0" Ana Pena"` non). Un formato que non o cumpre non se copia: a cela
# queda co formato xeral (cun aviso).
_ESTILOS_NUMERO_ODS = ("number-style", "currency-style", "percentage-style", "date-style", "time-style",
                       "boolean-style", "text-style")
_ATRIBUTOS_NUMERO_ODS = {
    "number": ("decimal-places", "min-decimal-places", "min-integer-digits", "grouping", "decimal-replacement",
               "display-factor"),
    "scientific-number": ("decimal-places", "min-integer-digits", "min-exponent-digits", "grouping"),
    "fraction": ("min-integer-digits", "min-numerator-digits", "min-denominator-digits", "denominator-value",
                 "grouping"),
    "currency-symbol": ("language", "country"),
    "text": (), "text-content": (), "boolean": (),
    **{parte: ("style", "textual", "possessive-form", "decimal-places", "calendar")
       for parte in ("day", "month", "year", "era", "day-of-week", "week-of-year", "quarter", "hours", "minutes",
                     "seconds", "am-pm")},
}
_ATRIBUTOS_ESTILO_NUMERO_ODS = ("automatic-order", "format-source", "truncate-on-overflow", "language", "country")
_CONDICION_MAPA_ODS = re.compile(r"value\(\)\s*(?:<=|>=|!=|<|>|=)\s*-?\d+(?:\.\d+)?")
_MAX_LETRAS_FORMATO = 3
_ESCAPE_NOME_ODS = re.compile(r"_([0-9A-Fa-f]{2,4})_")


def _nome_estilo_ods(nome):
    """Nome dun estilo sen os escapes de ODF ("Heading_20_1" -> "Heading 1"): un
    `parent-style-name` pode vir escapado ou non."""
    return _ESCAPE_NOME_ODS.sub(lambda m: chr(int(m.group(1), 16)), nome) if nome else nome


def _formato_numero_ods(estilo) -> "tuple | None":
    """(elemento, atributos, fillos, mapas) dun estilo de número, só co
    permitido; None se o seu texto literal leva máis de tres letras."""
    from odf.element import Element

    ns = _ns_ods()
    atributos = [(ns.NUMBERNS, a, v) for a in _ATRIBUTOS_ESTILO_NUMERO_ODS
                 if (v := estilo.getAttrNS(ns.NUMBERNS, a)) and _VALOR_ESTILO_SEGURO.fullmatch(v)]
    fillos, mapas, literal = [], [], ""
    for fillo in estilo.childNodes:
        if not isinstance(fillo, Element):
            continue
        espazo, local = fillo.qname
        if espazo == ns.NUMBERNS and local in _ATRIBUTOS_NUMERO_ODS:
            atributos_fillo = [(ns.NUMBERNS, a, v) for a in _ATRIBUTOS_NUMERO_ODS[local]
                               if (v := fillo.getAttrNS(ns.NUMBERNS, a)) and _VALOR_ESTILO_SEGURO.fullmatch(v)]
            texto = str(fillo) if local in ("text", "currency-symbol") else None
            literal += (texto or "") + (fillo.getAttrNS(ns.NUMBERNS, "decimal-replacement") or "")
            if texto is not None and len(texto) > 20:
                return None
            fillos.append((ns.NUMBERNS, local, atributos_fillo, texto))
        elif (espazo, local) == (ns.STYLENS, "text-properties"):
            cor = fillo.getAttrNS(ns.FONS, "color")
            if cor and _VALOR_ESTILO_SEGURO.fullmatch(cor):
                fillos.append((ns.STYLENS, local, [(ns.FONS, "color", cor)], None))
        elif (espazo, local) == (ns.STYLENS, "map"):
            condicion = fillo.getAttrNS(ns.STYLENS, "condition") or ""
            destino = fillo.getAttrNS(ns.STYLENS, "apply-style-name")
            if _CONDICION_MAPA_ODS.fullmatch(condicion) and destino:
                mapas.append((condicion, _nome_estilo_ods(destino)))
    if sum(c.isalpha() for c in literal) > _MAX_LETRAS_FORMATO:
        return None
    return estilo.qname[1], atributos, fillos, mapas


def _propiedades_cela_ods(estilo, permitidos: dict) -> dict:
    """{elemento: {(ns, atributo): valor}} dun estilo de cela, só co permitido."""
    from odf.element import Element

    propiedades = {}
    for fillo in estilo.childNodes:
        if isinstance(fillo, Element) and fillo.qname[1] in permitidos:
            valores = {clave: valor for clave in permitidos[fillo.qname[1]]
                       if (valor := fillo.getAttrNS(*clave)) and _VALOR_ESTILO_SEGURO.fullmatch(valor)}
            if valores:
                propiedades.setdefault(fillo.qname[1], {}).update(valores)
    return propiedades


def _estilos_ods(documento) -> tuple:
    """(estilos de cela: nome -> {"props": {elemento: {(ns, atributo): valor}},
    "numero": nome do formato de número}, formatos de número: nome ->
    `_formato_numero_ods` ou None, anchos de columna: nome -> ancho, altos de
    fila: nome -> alto, estilos de folla agochada).

    Os estilos con nome (`styles.xml`) apláñanse no estilo de cada cela: as
    súas propiedades permitidas e o seu formato de número, sen o nome (pode
    ser calquera texto)."""
    from odf.element import Element

    ns = _ns_ods()
    permitidos = _atributos_estilo_ods()
    contedores = [c for c in (documento.automaticstyles, documento.styles) if c is not None]
    todos = [e for c in contedores for e in c.childNodes if isinstance(e, Element)]
    numeros = {_nome_estilo_ods(e.getAttrNS(ns.STYLENS, "name")): e for e in todos
               if e.qname[0] == ns.NUMBERNS and e.qname[1] in _ESTILOS_NUMERO_ODS}
    con_nome = {_nome_estilo_ods(e.getAttrNS(ns.STYLENS, "name")): e for e in documento.styles.childNodes
                if isinstance(e, Element) and e.qname == (ns.STYLENS, "style")
                and e.getAttrNS(ns.STYLENS, "family") == "table-cell"}
    automaticos = {_nome_estilo_ods(e.getAttrNS(ns.STYLENS, "name")): e for e in documento.automaticstyles.childNodes
                   if isinstance(e, Element) and e.qname == (ns.STYLENS, "style")}

    def cela(nome, vistos=()):
        nome = _nome_estilo_ods(nome)
        estilo = automaticos.get(nome) if nome in automaticos else con_nome.get(nome)
        if estilo is None or estilo.getAttrNS(ns.STYLENS, "family") != "table-cell" or nome in vistos:
            return {"props": {}, "numero": None}
        pai = cela(estilo.getAttrNS(ns.STYLENS, "parent-style-name"), (*vistos, nome))
        props = {local: dict(valores) for local, valores in pai["props"].items()}
        for local, valores in _propiedades_cela_ods(estilo, permitidos).items():
            props.setdefault(local, {}).update(valores)
        numero = _nome_estilo_ods(estilo.getAttrNS(ns.STYLENS, "data-style-name")) or pai["numero"]
        return {"props": props, "numero": numero if numero in numeros else None}

    celas = {nome: cela(nome) for nome in (*automaticos, *con_nome)
             if (automaticos.get(nome) if nome in automaticos else con_nome[nome]).getAttrNS(
                 ns.STYLENS, "family") == "table-cell"}
    anchos, altos, agochadas = {}, {}, set()
    for nome, estilo in automaticos.items():
        familia = estilo.getAttrNS(ns.STYLENS, "family")
        for propiedades in estilo.childNodes:
            if not isinstance(propiedades, Element):
                continue
            local = propiedades.qname[1]
            if familia == "table" and local == "table-properties":
                if propiedades.getAttrNS(ns.TABLENS, "display") == "false":
                    agochadas.add(nome)
            elif familia == "table-column" and local == "table-column-properties":
                ancho = propiedades.getAttrNS(ns.STYLENS, "column-width")
                if ancho and _VALOR_ESTILO_SEGURO.fullmatch(ancho):
                    anchos[nome] = ancho
            elif familia == "table-row" and local == "table-row-properties":
                alto = propiedades.getAttrNS(ns.STYLENS, "row-height")
                if alto and _VALOR_ESTILO_SEGURO.fullmatch(alto):
                    altos[nome] = alto
    formatos = {nome: _formato_numero_ods(estilo) for nome, estilo in numeros.items()}
    return celas, formatos, anchos, altos, agochadas


def _texto_sen_campos_ods(no) -> str:
    """Texto dunha cabeceira ou pé sen os campos (nome da folla, páxina...)."""
    from odf.element import Element, Text

    if isinstance(no, Text):
        return no.data
    if isinstance(no, Element) and no.qname[1] in _CAMPOS_ODS:
        return ""
    return "".join(_texto_sen_campos_ods(f) for f in getattr(no, "childNodes", []))


def _avisos_do_documento_ods(ruta: str, documento, avisos: _Avisos) -> None:
    import zipfile

    from odf.element import Element

    ns = _ns_ods()
    with zipfile.ZipFile(ruta) as zf:
        nomes = zf.namelist()
        graficos = obxectos = 0
        for cartafol in sorted({n.split("/", 1)[0] for n in nomes if n.startswith("Object ") and "/" in n}):
            contido = f"{cartafol}/content.xml"
            if contido in nomes and b"<office:chart" in zf.read(contido):
                graficos += 1
            else:
                obxectos += 1
    avisos.contar("graficos", graficos)
    avisos.contar("obxectos", obxectos)
    avisos.contar("imaxes", sum(1 for n in nomes if n.startswith("Pictures/") and not n.endswith("/")))
    avisos.contar("miniatura", int(any(n.startswith("Thumbnails/") for n in nomes)))
    avisos.contar("configuracion", int("settings.xml" in nomes))
    avisos.contar("macros", int(any(n.startswith(("Basic/", "Scripts/")) for n in nomes)))

    meta = [f for f in documento.meta.childNodes if isinstance(f, Element)
            and f.qname[1] in ("initial-creator", "creator", "title", "subject", "keyword", "description",
                               "user-defined", "printed-by") and str(f).strip()]
    avisos.contar("metadatos", int(bool(meta)))

    corpo = documento.spreadsheet
    contas: dict = {}

    def percorrer(no):
        for fillo in no.childNodes:
            if not isinstance(fillo, Element):
                continue
            espazo, local = fillo.qname
            if espazo == ns.DRAWNS:
                if local == "frame":
                    if not any(isinstance(n, Element) and n.qname[1] in ("image", "object", "object-ole")
                               for n in fillo.childNodes):
                        contas["formas"] = contas.get("formas", 0) + 1
                    continue
                if local in _FORMAS_ODS:
                    contas["formas"] = contas.get("formas", 0) + 1
                    continue
            elif espazo == ns.TEXTNS and local == "a":
                contas["ligazons"] = contas.get("ligazons", 0) + 1
            elif espazo == ns.OFFICENS and local == "annotation":
                if any(isinstance(n, Element) and n.qname[0] == ns.DCNS for n in fillo.childNodes):
                    contas["anotacions_autor"] = contas.get("anotacions_autor", 0) + 1
            elif espazo == ns.TABLENS and local in ("named-range", "named-expression"):
                contas["nomes_definidos"] = contas.get("nomes_definidos", 0) + 1
            elif espazo == ns.TABLENS and local == "content-validation":
                contas["validacions"] = contas.get("validacions", 0) + 1
            elif espazo == ns.TABLENS and local == "tracked-changes" and fillo.childNodes:
                contas["cambios"] = 1
            elif espazo == ns.TABLENS and local == "filter":
                contas["filtros"] = 1
            elif local == "conditional-format":
                contas["formato_condicional"] = contas.get("formato_condicional", 0) + 1
            elif espazo == ns.TABLENS and local == "table" and fillo.getAttrNS(ns.TABLENS, "protected") == "true":
                contas["proteccion"] = 1
            percorrer(fillo)

    percorrer(corpo)
    if corpo.getAttrNS(ns.TABLENS, "structure-protected") == "true":
        contas["proteccion"] = 1
    for codigo, n in contas.items():
        avisos.contar(codigo, n)
    cabeceiras = any(
        _texto_sen_campos_ods(rexion).strip()
        for paxina in documento.masterstyles.childNodes if isinstance(paxina, Element)
        for rexion in paxina.childNodes
        if isinstance(rexion, Element) and rexion.qname[0] == ns.STYLENS
        and rexion.qname[1].startswith(("header", "footer")))
    avisos.contar("cabeceiras_pes", int(cabeceiras))


def _plan_da_cela_ods(cela, avisos: _Avisos) -> "_CelaOds | None":
    """O que se escribe da cela (sen estilo, cuberta nin expansión) ou None
    se queda baleira. O texto que ve o NER vai en `.texto`."""
    ns = _ns_ods()
    formula = cela.getAttrNS(ns.TABLENS, "formula") or None
    tipo = cela.getAttrNS(ns.OFFICENS, "value-type") or None
    texto = "\n".join(_paragrafos_cela_ods(cela))
    plan = _CelaOds()
    if not texto and tipo == "string":  # un formato que non amosa nada deixa o parágrafo baleiro
        texto = cela.getAttrNS(ns.OFFICENS, "string-value") or ""
    if formula:
        if _FUNCIONS_DO_EQUIPO.search(formula):
            avisos.contar("formulas_baleiras")
            return None  # CELL("filename"), INFO("directory"): rutas co usuario do equipo
        if _formula_ods_segura(formula):
            plan.formula = formula
        else:
            avisos.contar("formulas_valor" if texto or cela.getAttrNS(ns.OFFICENS, "value") else "formulas_baleiras")
    if tipo in ("float", "percentage", "currency"):
        valor = cela.getAttrNS(ns.OFFICENS, "value") or ""
        if _NUMERO_ODS.fullmatch(valor):
            plan.tipo, plan.valor = tipo, valor
            moeda = cela.getAttrNS(ns.OFFICENS, "currency") or ""
            plan.moeda = moeda if tipo == "currency" and _MOEDA_ODS.fullmatch(moeda) else None
            plan.texto = _texto_numero(float(valor))  # o número (un teléfono, un DNI sen letra) pasa polo NER
            return plan
    elif tipo == "date":
        valor = cela.getAttrNS(ns.OFFICENS, "date-value") or ""
        if _DATA_ODS.fullmatch(valor):
            plan.tipo, plan.valor = "date", valor
            return plan
    elif tipo == "time":
        valor = cela.getAttrNS(ns.OFFICENS, "time-value") or ""
        if _HORA_ODS.fullmatch(valor) and valor != "P":
            plan.tipo, plan.valor = "time", valor
            return plan
    elif tipo == "boolean":
        valor = cela.getAttrNS(ns.OFFICENS, "boolean-value") or ""
        if valor in ("true", "false"):
            plan.tipo, plan.valor = "boolean", valor
            return plan
    # Texto (tamén un número ou unha data sen valor válido: o que se ve, coma texto).
    if not texto and not plan.formula:
        return None
    plan.texto = _sen_retornos(texto) if texto else None
    return plan


def _cargar_ods(ruta: str) -> tuple:
    from odf.opendocument import load

    from .formatos._odf import _elementos, _repeticions
    from .formatos.visibilidade import VisibilidadeOds, estilo_da_columna, estilos_por_columna

    ns = _ns_ods()
    documento = load(ruta)
    avisos = _Avisos()
    _avisos_do_documento_ods(ruta, documento, avisos)
    estilos, formatos, anchos, altos, estilos_agochados = _estilos_ods(documento)
    visibilidade = VisibilidadeOds(documento)
    construtor = _Texto()
    follas = []  # por folla: {"agochada", "columnas": [(n, ancho, oculta)], "filas": {fila: (alto, oculta)}, "celas": {(fila, col): _CelaOds}}
    usados_estilos: set = set()
    formatos_perdidos = 0
    taboas = [t for t in documento.spreadsheet.childNodes if getattr(t, "qname", None) == (ns.TABLENS, "table")]
    for n_folla, taboa in enumerate(taboas):
        nome = taboa.getAttrNS(ns.TABLENS, "name") or ""
        construtor.liña([(_sen_retornos(nome), "titulo", n_folla, 0, 0, nome)])
        folla = {"agochada": _nome_estilo_ods(taboa.getAttrNS(ns.TABLENS, "style-name")) in estilos_agochados,
                 "columnas": [], "filas": {}, "celas": {}}
        follas.append(folla)
        agochado = folla["agochada"]
        posicion = 0
        estilos_columnas, sen_ancho = [], set()
        for columna in _elementos(taboa, "table-column"):
            veces = min(_repeticions(columna, "number-columns-repeated"), _MAX_COLUMNAS_ODS - posicion)
            if veces <= 0:
                break
            oculta = columna.getAttrNS(ns.TABLENS, "visibility") in ("collapse", "filter")
            folla["columnas"].append((veces, anchos.get(_nome_estilo_ods(columna.getAttrNS(ns.TABLENS, "style-name"))), oculta))
            estilos_columnas.append((veces, columna.getAttrNS(ns.TABLENS, "default-cell-style-name")))
            if visibilidade.columna_sen_ancho(columna.getAttrNS(ns.TABLENS, "style-name")):
                sen_ancho.update(range(posicion, posicion + veces))
            posicion += veces
        estilos_columnas = estilos_por_columna(estilos_columnas)
        comentarios, filas_pezas = [], {}
        numero_fila = 0
        for fila in _elementos(taboa, "table-row"):
            repeticions = _repeticions(fila, "number-rows-repeated")
            oculta = fila.getAttrNS(ns.TABLENS, "visibility") in ("collapse", "filter")
            alto = altos.get(_nome_estilo_ods(fila.getAttrNS(ns.TABLENS, "style-name")))
            sen_alto = visibilidade.fila_sen_alto(fila.getAttrNS(ns.TABLENS, "style-name"))
            estilo_fila = fila.getAttrNS(ns.TABLENS, "default-cell-style-name")
            celas_fila, columna, invisible = [], 0, False
            for cela in fila.childNodes:
                if getattr(cela, "qname", None) not in ((ns.TABLENS, "table-cell"), (ns.TABLENS, "covered-table-cell")):
                    continue
                veces = _repeticions(cela, "number-columns-repeated")
                plan = _plan_da_cela_ods(cela, avisos)
                anotacion = _anotacion_ods(cela)
                texto_comentario = "\n".join(_paragrafos_cela_ods(anotacion)) if anotacion is not None else ""
                # Sen estilo propio, a cela leva o da fila ou o da columna.
                propio = cela.getAttrNS(ns.TABLENS, "style-name") or estilo_fila
                expansion_columnas = _repeticions(cela, "number-columns-spanned")
                expansion_filas = _repeticions(cela, "number-rows-spanned")
                expandida = expansion_columnas > 1 or expansion_filas > 1
                if plan is None and (texto_comentario or expandida):
                    plan = _CelaOds()
                if plan is not None:
                    if veces > _MAX_REPETICIONS_ODS or columna + veces > _MAX_COLUMNAS_ODS:
                        raise ValueError("folla .ods con demasiadas celas repetidas")
                    plan.cuberta = cela.qname[1] == "covered-table-cell"
                    plan.columnas = min(expansion_columnas, 1024)
                    plan.filas = min(expansion_filas, 65536)
                    plan.comentario = bool(texto_comentario)
                    con_contido = plan.texto or plan.valor
                    # Texto ou comentario tapado por unha combinación de celas: non se ve.
                    invisible = invisible or bool(plan.cuberta and (con_contido or texto_comentario))
                    for k in range(veces):
                        efectivo = propio or estilo_da_columna(estilos_columnas, columna + k)
                        estilo = _nome_estilo_ods(efectivo)
                        numero = estilos.get(estilo, {}).get("numero")
                        if numero and formatos.get(numero) is None and plan.tipo != "string":
                            formatos_perdidos += 1  # formato con texto literal: pasa a xeral
                        if con_contido and not invisible:
                            invisible = columna + k in sen_ancho or visibilidade.cela_invisible(cela, efectivo)
                        celas_fila.append((columna + k, replace(plan, estilo=estilo if estilo in estilos else None),
                                           texto_comentario))
                columna += veces
            if not celas_fila:
                if oculta or alto:
                    for k in range(min(repeticions, _MAX_REPETICIONS_ODS)):
                        folla["filas"][numero_fila + k] = (alto, oculta)
                numero_fila += repeticions
                continue
            if repeticions > _MAX_REPETICIONS_ODS:
                raise ValueError("folla .ods con demasiadas filas repetidas")
            agochado = agochado or oculta or invisible or (
                sen_alto and any(plan.texto or plan.valor for _, plan, _ in celas_fila))
            for k in range(repeticions):
                fila_actual = numero_fila + k
                folla["filas"][fila_actual] = (alto, oculta)
                for columna_cela, plan, texto_comentario in celas_fila:
                    folla["celas"][(fila_actual, columna_cela)] = plan
                    if plan.estilo:
                        usados_estilos.add(plan.estilo)
                    if plan.texto:
                        filas_pezas.setdefault(fila_actual, []).append(
                            (plan.texto, "cela", n_folla, fila_actual, columna_cela, plan.texto))
                    if texto_comentario:
                        comentarios.append((_sen_retornos(texto_comentario), "comentario", n_folla, fila_actual,
                                            columna_cela, None))
            numero_fila += repeticions
        columnas_con_celas = {c for (_, c) in folla["celas"]}
        if any(i in columnas_con_celas for i, _ in _columnas_ocultas(folla)):
            agochado = True
        avisos.contar("agochado", int(agochado and bool(folla["celas"])))
        for fila in sorted(filas_pezas):
            construtor.liña(filas_pezas[fila])
        for comentario in comentarios:
            construtor.liña([comentario])
    avisos.contar("formato_numerico", formatos_perdidos)
    usados_formatos: set = set()
    pendentes = [estilos[n]["numero"] for n in usados_estilos if estilos[n]["numero"]]
    while pendentes:  # tamén os formatos aos que levan os mapas (negativos en vermello...)
        nome = pendentes.pop()
        if nome in usados_formatos or formatos.get(nome) is None:
            continue
        usados_formatos.add(nome)
        pendentes.extend(destino for _, destino in formatos[nome][3])
    return _contexto("ods", construtor, follas=follas, avisos=avisos.lista(),
                     estilos={n: e for n, e in estilos.items() if n in usados_estilos},
                     formatos={n: formatos[n] for n in usados_formatos})


def _columnas_ocultas(folla: dict):
    """(índice, agochada) das columnas declaradas."""
    posicion = 0
    for veces, _, oculta in folla["columnas"]:
        if oculta:
            for i in range(posicion, min(posicion + veces, posicion + 1024)):
                yield i, True
        posicion += veces


def _engadir_texto_ods(elemento, texto: str) -> None:
    """Un `text:p` por liña (os espazos e tabuladores, coma `text:s`/`text:tab`)."""
    from odf import teletype
    from odf.text import P

    for liña in texto.split("\n"):
        parrafo = P()
        teletype.addTextToElement(parrafo, liña)
        elemento.addElement(parrafo)


def _gardar_ods(contexto: dict, textos: list, ruta_saida: str) -> None:
    from odf.element import Element
    from odf.number import DateStyle, Day, Month, Text as TextoNumero, Year
    from odf.office import Annotation
    from odf.opendocument import OpenDocumentSpreadsheet
    from odf.style import Style, TableColumnProperties, TableProperties, TableRowProperties
    from odf.table import CoveredTableCell, Table, TableCell, TableColumn, TableRow

    titulos, celas_texto, comentarios = {}, {}, {}
    for peza, texto in zip(contexto["pezas"], textos):
        if peza.clase == "titulo":
            titulos[peza.folla] = texto
        elif peza.clase == "comentario":
            comentarios[(peza.folla, peza.fila, peza.columna)] = texto
        else:
            celas_texto[(peza.folla, peza.fila, peza.columna)] = texto

    documento = OpenDocumentSpreadsheet()
    estilos_auto = documento.automaticstyles
    estilos_folla = {}
    for agochada in (False, True):
        estilo = Style(name="ta" + ("2" if agochada else "1"), family="table")
        estilo.addElement(TableProperties(display="false" if agochada else "true"))
        estilos_auto.addElement(estilo)
        estilos_folla[agochada] = estilo
    estilo_data = DateStyle(name="N_data")
    for parte in (Year(style="long"), TextoNumero(text="-"), Month(style="long"), TextoNumero(text="-"),
                  Day(style="long")):
        estilo_data.addElement(parte)
    estilos_auto.addElement(estilo_data)
    cache: dict = {}

    def estilo_xerado(clave, crear):
        if clave not in cache:
            estilo = crear(f"x{len(cache) + 1}")
            estilos_auto.addElement(estilo)
            cache[clave] = estilo
        return cache[clave]

    def estilo_columna(ancho):
        def crear(nome):
            estilo = Style(name=nome, family="table-column")
            estilo.addElement(TableColumnProperties(columnwidth=ancho))
            return estilo
        return estilo_xerado(("co", ancho), crear)

    def estilo_fila(alto):
        def crear(nome):
            estilo = Style(name=nome, family="table-row")
            estilo.addElement(TableRowProperties(rowheight=alto, useoptimalrowheight="false"))
            return estilo
        return estilo_xerado(("ro", alto), crear)

    formatos_xerados: dict = {}

    def formato_xerado(nome_orixinal):
        """Nome (xerado: N1, N2...) do formato de número copiado, ou None."""
        if nome_orixinal in formatos_xerados:
            return formatos_xerados[nome_orixinal]
        especificacion = contexto.get("formatos", {}).get(nome_orixinal)
        if especificacion is None:
            return None
        nome = f"N{len(formatos_xerados) + 1}"
        formatos_xerados[nome_orixinal] = nome  # antes dos mapas: un mapa circular non volve aquí
        local, atributos, fillos, mapas = especificacion
        ns = _ns_ods()
        elemento = Element(qname=(ns.NUMBERNS, local), check_grammar=False,
                           qattributes={(ns.STYLENS, "name"): nome, **{(e, a): v for e, a, v in atributos}})
        for espazo, local_fillo, atributos_fillo, texto in fillos:
            elemento.addElement(Element(qname=(espazo, local_fillo), check_grammar=False, text=texto or None,
                                        qattributes={(e, a): v for e, a, v in atributos_fillo}))
        for condicion, destino in mapas:
            nome_destino = formato_xerado(destino)
            if nome_destino:
                elemento.addElement(Element(qname=(ns.STYLENS, "map"), check_grammar=False, qattributes={
                    (ns.STYLENS, "condition"): condicion, (ns.STYLENS, "apply-style-name"): nome_destino}))
        # En office:styles: odfpy non garda un estilo automático que só se usa
        # desde un mapa (o dos negativos), e quedaría o mapa sen destino.
        documento.styles.addElement(elemento)
        return nome

    def estilo_cela(nome_orixinal, data: bool):
        orixinal = contexto["estilos"].get(nome_orixinal) or {"props": {}, "numero": None}
        numero = formato_xerado(orixinal["numero"]) if orixinal["numero"] else None
        if numero is None and data:
            numero = "N_data"  # unha data sempre coma data
        if not orixinal["props"] and numero is None:
            return None

        def crear(nome):
            estilo = Style(name=nome, family="table-cell")
            if numero:
                estilo.setAttrNS(_ns_ods().STYLENS, "data-style-name", numero)
            for local, valores in orixinal["props"].items():
                propiedades = _elemento_propiedades_ods(local)
                for (espazo, atributo), valor in valores.items():
                    propiedades.setAttrNS(espazo, atributo, valor)
                estilo.addElement(propiedades)
            return estilo
        return estilo_xerado(("ce", nome_orixinal, numero), crear)

    usados: set = set()
    for n_folla, folla in enumerate(contexto["follas"]):
        taboa = Table(name=_nome_folla(titulos.get(n_folla, ""), usados, n_folla),
                      stylename=estilos_folla[folla["agochada"]])
        max_columna = max((c + plan.columnas for (_, c), plan in folla["celas"].items()), default=1)
        posicion = 0
        for veces, ancho, oculta in folla["columnas"]:
            if posicion >= max_columna:
                break
            veces = min(veces, max_columna - posicion)
            atributos = {"numbercolumnsrepeated": veces} if veces > 1 else {}
            if ancho:
                atributos["stylename"] = estilo_columna(ancho)
            if oculta:
                atributos["visibility"] = "collapse"
            taboa.addElement(TableColumn(**atributos))
            posicion += veces
        if posicion < max_columna:
            taboa.addElement(TableColumn(**({"numbercolumnsrepeated": max_columna - posicion}
                                            if max_columna - posicion > 1 else {})))
        por_fila: dict = {}
        for (fila, columna), plan in folla["celas"].items():
            por_fila.setdefault(fila, {})[columna] = plan
        ultima = max([*por_fila, *[f for f, (_, oculta) in folla["filas"].items() if oculta]], default=-1)
        numero = 0
        while numero <= ultima:
            alto, oculta = folla["filas"].get(numero, (None, False))
            atributos = {}
            if alto:
                atributos["stylename"] = estilo_fila(alto)
            if oculta:
                atributos["visibility"] = "collapse"
            if numero not in por_fila:  # filas baleiras seguidas e iguais: unha soa repetida
                seguinte = numero + 1
                while seguinte <= ultima and seguinte not in por_fila and \
                        folla["filas"].get(seguinte, (None, False)) == (alto, oculta):
                    seguinte += 1
                if seguinte - numero > 1:
                    atributos["numberrowsrepeated"] = seguinte - numero
                taboa.addElement(TableRow(**atributos))
                numero = seguinte
                continue
            fila_odf = TableRow(**atributos)
            celas = por_fila[numero]
            columna = 0
            for columna_cela in sorted(celas):
                if columna_cela > columna:
                    baleiras = columna_cela - columna
                    fila_odf.addElement(TableCell(**({"numbercolumnsrepeated": baleiras} if baleiras > 1 else {})))
                plan = celas[columna_cela]
                clave = (n_folla, numero, columna_cela)
                fila_odf.addElement(_cela_ods(plan, celas_texto.get(clave), comentarios.get(clave),
                                              estilo_cela(plan.estilo, plan.tipo == "date" and clave not in celas_texto),
                                              TableCell, CoveredTableCell, Annotation))
                columna = columna_cela + 1
            taboa.addElement(fila_odf)
            numero += 1
        if not por_fila:
            taboa.addElement(TableRow())  # unha táboa sen filas non é válida
        documento.spreadsheet.addElement(taboa)

    if not contexto["follas"]:
        taboa = Table(name="Folla1", stylename=estilos_folla[False])
        taboa.addElement(TableColumn())
        taboa.addElement(TableRow())
        documento.spreadsheet.addElement(taboa)
    taboas = documento.spreadsheet.getElementsByType(Table)
    if all(t.getAttribute("stylename") == "ta2" for t in taboas):
        taboas[0].setAttribute("stylename", estilos_folla[False])  # polo menos unha folla visible
    documento.save(str(ruta_saida))


def _elemento_propiedades_ods(local: str):
    from odf.style import ParagraphProperties, TableCellProperties, TextProperties

    return {"table-cell-properties": TableCellProperties, "text-properties": TextProperties,
            "paragraph-properties": ParagraphProperties}[local]()


def _cela_ods(plan: _CelaOds, texto, comentario, estilo, TableCell, CoveredTableCell, Annotation):
    """A cela de saída. Un texto que cambiou (anonimizado) vai sempre coma
    texto; un número sen cambios segue sendo número."""
    atributos = {}
    if estilo is not None:
        atributos["stylename"] = estilo
    if not plan.cuberta and plan.columnas > 1:
        atributos["numbercolumnsspanned"] = plan.columnas
    if not plan.cuberta and plan.filas > 1:
        atributos["numberrowsspanned"] = plan.filas
    if plan.formula:
        atributos["formula"] = plan.formula
    visible = None
    if texto is not None and (plan.tipo == "string" or texto != plan.texto):
        atributos["valuetype"] = "string"
        visible = texto
    elif plan.tipo in ("float", "percentage", "currency"):
        atributos.update(valuetype=plan.tipo, value=plan.valor)
        if plan.moeda:
            atributos["currency"] = plan.moeda
        visible = plan.texto
    elif plan.tipo == "date":
        atributos.update(valuetype="date", datevalue=plan.valor)
        visible = plan.valor.split("T")[0]
    elif plan.tipo == "time":
        atributos.update(valuetype="time", timevalue=plan.valor)
    elif plan.tipo == "boolean":
        atributos.update(valuetype="boolean", booleanvalue=plan.valor)
        visible = "TRUE" if plan.valor == "true" else "FALSE"
    cela = (CoveredTableCell if plan.cuberta else TableCell)(**atributos)
    if comentario:
        anotacion = Annotation()
        _engadir_texto_ods(anotacion, comentario)
        cela.addElement(anotacion)
    if visible:
        _engadir_texto_ods(cela, visible)
    return cela
