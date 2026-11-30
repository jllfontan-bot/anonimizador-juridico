"""O que está nunha folla de cálculo pero non se ve ao abrila, aínda sen estar
marcado coma agochado (achado N1, 29/11/2026): columnas de ancho case cero,
filas de alto case cero, formatos de número que non amosan nada (`;;;`) e
letra da cor do fondo (branca sobre branco); o texto tapado ao combinar celas
(N2) mírano os propios lectores. Úsano o lector sen anonimizar
(`follas`) e o anonimizador (`follas_anonimizadas`).

Casos límite (ver `ESCONDITES.md`):
  - Letra branca sobre un fondo doutra cor vese. Un fondo que non é liso
    (trama, degradado) cóntase coma visible.
  - Un cero que o formato agocha (`0;-0;;@`) non conta: é habitual en
    contabilidade e non leva datos.
  - O formato condicional non se avalía: míranse o estilo e o formato da cela.
  - Nas táboas con estilo de Excel, o fondo da cabeceira (e de toda a táboa
    nos estilos "Dark") ponno o estilo: alí a letra clara vese.
  - Non se detecta: parte do texto dunha cela con outra cor, letra diminuta,
    ancho ou alto 0 posto só coma valor por defecto da folla, texto tapado por
    imaxes ou formas.
"""

from __future__ import annotations

import colorsys
import datetime
import functools
import re

from .formato_numero import _separar_seccions

# Por debaixo disto non se le nin un carácter.
ANCHO_MINIMO_XLSX = 0.5  # caracteres
ALTO_MINIMO_PT = 2.0
ANCHO_MINIMO_PT = 3.0  # .ods (uns 0,1 cm)
# Diferenza máxima por canle (de 255) para dar dúas cores por iguais.
_MARXE_COR = 16

BRANCO = (255, 255, 255)
NEGRO = (0, 0, 0)


def _cores_iguais(a, b) -> bool:
    return a is not None and b is not None and all(abs(x - y) <= _MARXE_COR for x, y in zip(a, b))


def _rgb(texto) -> tuple | None:
    """"FF1F4E78" ou "#1f4e78" -> (31, 78, 120)."""
    if not isinstance(texto, str) or not re.fullmatch(r"#?(?:[0-9A-Fa-f]{2})?[0-9A-Fa-f]{6}", texto):
        return None
    return tuple(bytes.fromhex(texto[-6:]))


# -- .xlsx -------------------------------------------------------------------

# Nomes de cor dun formato de número -> índice da paleta ([Color2] é a 9).
_CORES_DE_FORMATO = {"black": 8, "white": 9, "red": 10, "green": 11, "blue": 12, "yellow": 13,
                     "magenta": 14, "cyan": 15}
# O tema de Office, na orde dos índices de Excel (lt1, dk1, lt2, dk2, accent1..6, ligazóns).
_TEMA_POR_DEFECTO = ("FFFFFF", "000000", "EEECE1", "1F497D", "4F81BD", "C0504D", "9BBB59", "8064A2",
                     "4BACC6", "F79646", "0000FF", "800080")
_ORDE_TEMA = ("lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
              "hlink", "folHlink")


@functools.lru_cache(maxsize=512)
def _analizar_formato(formato: str) -> tuple:
    """(seccións, hai condicións): de cada sección, (amosa algo, cor ou None)."""
    seccions, condicions = [], False
    for texto in _separar_seccions(formato)[:4]:
        visible, cor, i, n = False, None, 0, len(texto)
        while i < n:
            c = texto[i]
            if c == '"':
                fin = texto.find('"', i + 1)
                fin = n if fin < 0 else fin
                visible = visible or bool(texto[i + 1:fin].strip())
                i = fin + 1
            elif c == "[":
                fin = texto.find("]", i)
                fin = n if fin < 0 else fin
                dentro = texto[i + 1:fin].strip().lower()
                if dentro.startswith("$"):  # moeda: `[$€-40A]`; `[$-F800]` é só o idioma
                    visible = visible or bool(dentro[1:].split("-")[0].strip())
                elif dentro in _CORES_DE_FORMATO:
                    cor = _CORES_DE_FORMATO[dentro]
                elif numero := re.fullmatch(r"colou?r\s*(\d+)", dentro):
                    cor = int(numero.group(1)) + 7
                elif dentro[:1] in ("<", ">", "="):
                    condicions = True
                elif re.fullmatch(r"h+|m+|s+", dentro):  # tempo acumulado
                    visible = True
                i = fin + 1
            elif c == "\\":
                visible = visible or bool(texto[i + 1:i + 2].strip())
                i += 2
            elif c in "_*":  # oco e carácter de recheo: non amosan o valor
                i += 2
            else:
                visible = visible or not c.isspace()
                i += 1
        seccions.append((visible, cor))
    return tuple(seccions), condicions


def _formato_xlsx(formato: str | None, valor) -> tuple:
    """(non amosa nada, índice da cor que impón o formato ou None) para `valor`
    (None: non se sabe, unha fórmula sen valor gardado)."""
    if not formato or formato.lower() == "general" or isinstance(valor, bool):
        return False, None
    seccions, condicions = _analizar_formato(formato)
    if valor is None:
        return len(seccions) == 4 and not any(visible for visible, _ in seccions), None
    if isinstance(valor, str):
        if len(seccions) < 4:  # sen sección de texto, o texto sae tal cal
            return False, None
        visible, cor = seccions[3]
        return not visible, cor
    if isinstance(valor, (int, float)) and valor == 0:
        return False, None
    if condicions:  # non se sabe cal toca: só se ningunha das de número amosa nada
        return not any(visible for visible, _ in seccions[:3]), None
    negativo = isinstance(valor, (int, float, datetime.timedelta)) and (
        valor.total_seconds() < 0 if isinstance(valor, datetime.timedelta) else valor < 0)
    visible, cor = seccions[1 if negativo and len(seccions) > 1 else 0]
    return not visible, cor


class VisibilidadeXlsx:
    def __init__(self, libro):
        from openpyxl.styles.colors import COLOR_INDEX

        self._paleta = getattr(libro, "_colors", None) or COLOR_INDEX
        self._tema = list(_TEMA_POR_DEFECTO)
        xml = (getattr(libro, "loaded_theme", None) or b"").decode("utf-8", errors="ignore")
        for indice, nome in enumerate(_ORDE_TEMA):
            bloque = re.search(r"<(?:\w+:)?%s>(.*?)</(?:\w+:)?%s>" % (nome, nome), xml, re.S)
            cor = bloque and re.search(r'(?:srgbClr val|lastClr)="([0-9A-Fa-f]{6})"', bloque.group(1))
            if cor:
                self._tema[indice] = cor.group(1)

    def _da_paleta(self, indice) -> tuple | None:
        if indice == 64:  # cor do sistema para o texto
            return NEGRO
        if indice == 65:  # cor do sistema para o fondo
            return BRANCO
        return _rgb(self._paleta[indice]) if 0 <= indice < len(self._paleta) else None

    def _cor(self, cor) -> tuple | None:
        """RGB dunha cor de openpyxl; None se é automática ou non se sabe."""
        if cor is None:
            return None
        if cor.type == "rgb":
            base = _rgb(cor.rgb)
        elif cor.type == "indexed":
            base = self._da_paleta(cor.indexed)
        elif cor.type == "theme":
            base = _rgb(self._tema[cor.theme]) if 0 <= cor.theme < len(self._tema) else None
        else:
            return None
        if base is None or not cor.tint:
            return base
        ton, luz, saturacion = colorsys.rgb_to_hls(*(c / 255 for c in base))
        luz = luz * (1 + cor.tint) if cor.tint < 0 else luz * (1 - cor.tint) + cor.tint
        return tuple(round(c * 255) for c in colorsys.hls_to_rgb(ton, luz, saturacion))

    def _fondo(self, cela) -> tuple | None:
        """RGB do recheo liso da cela (branco se non ten); None se non é liso."""
        recheo = cela.fill
        if getattr(recheo, "tagname", None) != "patternFill":
            return None  # degradado
        if recheo.fill_type is None:
            return BRANCO
        return self._cor(recheo.fgColor) if recheo.fill_type == "solid" else None

    @staticmethod
    def _fondo_de_taboa(folla, cela) -> bool:
        """O estilo da táboa na que está a cela dálle un fondo de cor."""
        from openpyxl.worksheet.cell_range import CellRange

        for taboa in folla.tables.values():
            estilo = getattr(taboa.tableStyleInfo, "name", None)
            if not estilo:
                continue
            rango = CellRange(taboa.ref)
            if cela.coordinate not in rango:
                continue
            cabeceira = taboa.headerRowCount != 0 and cela.row == rango.min_row
            if cabeceira or estilo.startswith("TableStyleDark"):
                return True
        return False

    def cela_invisible(self, folla, cela, valor) -> bool:
        """A cela ten contido pero non se ve. `valor`: o que amosaría (o
        gardado, nunha fórmula; None se non o gardou)."""
        contido = cela.value if valor is None else valor
        if contido is None or not str(getattr(contido, "text", contido)).strip():
            return False
        if cela.data_type == "f" and valor is cela.value:
            valor = None
        baleiro, cor_do_formato = (False, None) if cela.data_type == "e" else \
            _formato_xlsx(cela.number_format, valor)
        if baleiro:
            return True
        if cor_do_formato is not None:
            letra = self._da_paleta(cor_do_formato)
        else:
            letra = self._cor(cela.font.color) or NEGRO
        if not _cores_iguais(letra, self._fondo(cela)):
            return False
        return not (cela.fill.fill_type is None and self._fondo_de_taboa(folla, cela))

    @staticmethod
    def columnas_sen_ancho(folla) -> set:
        """Números (desde 1) das columnas de ancho case cero."""
        columnas = set()
        for dimension in folla.column_dimensions.values():
            if dimension.min and dimension.width is not None and dimension.width < ANCHO_MINIMO_XLSX:
                columnas.update(range(dimension.min, (dimension.max or dimension.min) + 1))
        return columnas

    @staticmethod
    def fila_sen_alto(folla, numero: int) -> bool:
        dimension = folla.row_dimensions.get(numero)  # sen crear a entrada
        alto = None if dimension is None else dimension.height
        return alto is not None and alto < ALTO_MINIMO_PT

    def ten_contido_invisible(self, folla, folla_valores) -> bool:
        """Hai algunha cela con contido que non se ve (polo tamaño ou polo estilo)."""
        columnas = self.columnas_sen_ancho(folla)
        for (fila, columna), cela in list(folla._cells.items()):
            if cela.value is None or not str(getattr(cela.value, "text", cela.value)).strip():
                continue
            if columna in columnas or self.fila_sen_alto(folla, fila):
                return True
            valor = folla_valores.cell(fila, columna).value
            if self.cela_invisible(folla, cela, cela.value if valor is None else valor):
                return True
        return False


# -- .ods --------------------------------------------------------------------

_ESCAPE_NOME_ODS = re.compile(r"_([0-9A-Fa-f]{2,4})_")
_MEDIDA = re.compile(r"\s*(\d+(?:\.\d*)?|\.\d+)\s*(cm|mm|in|pt|pc|px)\s*")
_PUNTOS = {"cm": 72 / 2.54, "mm": 72 / 25.4, "in": 72.0, "pt": 1.0, "pc": 12.0, "px": 0.75}
_CONDICION = re.compile(r"value\(\)\s*(<=|>=|!=|<|>|=)\s*(-?\d+(?:\.\d+)?)")
_COMPARACIONS = {"<": float.__lt__, "<=": float.__le__, ">": float.__gt__, ">=": float.__ge__,
                 "=": float.__eq__, "!=": float.__ne__}
_PARTES_QUE_SE_VEN = {"number", "scientific-number", "fraction", "text-content", "boolean", "day", "month", "year",
                      "era", "day-of-week", "week-of-year", "quarter", "hours", "minutes", "seconds", "am-pm"}


def _nome(nome):
    """"Heading_20_1" -> "Heading 1": as referencias poden vir escapadas ou non."""
    return _ESCAPE_NOME_ODS.sub(lambda m: chr(int(m.group(1), 16)), nome) if nome else nome


def _puntos(medida) -> float | None:
    m = _MEDIDA.fullmatch(medida or "")
    return float(m.group(1)) * _PUNTOS[m.group(2)] if m else None


class VisibilidadeOds:
    def __init__(self, documento):
        from odf.element import Element
        from odf.namespaces import NUMBERNS, STYLENS

        self._estilos: dict = {}  # (familia, nome) -> estilo
        self._numeros: dict = {}  # nome -> number:*-style
        self._por_defecto = None  # style:default-style de table-cell
        # Os automáticos do documento mandan sobre os comúns do mesmo nome.
        for contedor in (documento.styles, documento.automaticstyles):
            for estilo in getattr(contedor, "childNodes", []):
                if not isinstance(estilo, Element):
                    continue
                espazo, local = estilo.qname
                nome = _nome(estilo.getAttrNS(STYLENS, "name"))
                if espazo == NUMBERNS:
                    self._numeros[nome] = estilo
                elif (espazo, local) == (STYLENS, "style"):
                    self._estilos[(estilo.getAttrNS(STYLENS, "family"), nome)] = estilo
                elif local == "default-style" and estilo.getAttrNS(STYLENS, "family") == "table-cell":
                    self._por_defecto = estilo
        self._cache: dict = {}

    def _propiedade(self, familia: str, nome, elemento: str, espazo: str, atributo: str):
        estilo = self._estilos.get((familia, _nome(nome)))
        if estilo is not None:
            for fillo in estilo.childNodes:
                if getattr(fillo, "qname", (None, None))[1] == elemento:
                    return fillo.getAttrNS(espazo, atributo)
        return None

    def columna_sen_ancho(self, estilo) -> bool:
        from odf.namespaces import STYLENS

        ancho = _puntos(self._propiedade("table-column", estilo, "table-column-properties", STYLENS,
                                         "column-width"))
        return ancho is not None and ancho < ANCHO_MINIMO_PT

    def fila_sen_alto(self, estilo) -> bool:
        from odf.namespaces import STYLENS

        alto = _puntos(self._propiedade("table-row", estilo, "table-row-properties", STYLENS, "row-height"))
        return alto is not None and alto < ALTO_MINIMO_PT

    def _estilo_cela(self, nome) -> tuple:
        """(cor da letra ou None se é automática, fondo, formato de número),
        herdados dos estilos pai e do estilo por defecto."""
        from odf.namespaces import FONS, STYLENS

        if nome in self._cache:
            return self._cache[nome]
        cadea, actual, vistos = [], _nome(nome), set()
        while actual and actual not in vistos:
            vistos.add(actual)
            estilo = self._estilos.get(("table-cell", actual))
            if estilo is None:
                break
            cadea.append(estilo)
            actual = _nome(estilo.getAttrNS(STYLENS, "parent-style-name"))
        if self._por_defecto is not None:
            cadea.append(self._por_defecto)
        letra = fondo = numero = None
        for estilo in cadea:
            numero = numero or _nome(estilo.getAttrNS(STYLENS, "data-style-name"))
            for propiedades in estilo.childNodes:
                local = getattr(propiedades, "qname", (None, None))[1]
                if local == "text-properties" and letra is None:
                    if propiedades.getAttrNS(STYLENS, "use-window-font-color") == "true":
                        letra = "auto"
                    else:
                        letra = propiedades.getAttrNS(FONS, "color")
                elif local == "table-cell-properties" and fondo is None:
                    fondo = propiedades.getAttrNS(FONS, "background-color")
        resultado = (_rgb(letra), BRANCO if fondo in (None, "transparent") else _rgb(fondo), numero)
        self._cache[nome] = resultado
        return resultado

    def _formato(self, nome, tipo, valor) -> tuple:
        """(non amosa nada, cor que impón ou None) do formato de número `nome`
        para unha cela de tipo `tipo`."""
        from odf.namespaces import FONS, NUMBERNS, STYLENS

        estilo = self._numeros.get(nome)
        if estilo is None or tipo == "boolean":
            return False, None
        if tipo in ("float", "percentage", "currency", "date", "time"):
            try:
                numero = float(valor) if tipo not in ("date", "time") else 1.0
            except (TypeError, ValueError):
                return False, None
            if numero == 0:
                return False, None
            for mapa in estilo.childNodes:
                if getattr(mapa, "qname", None) != (STYLENS, "map"):
                    continue
                condicion = _CONDICION.fullmatch(mapa.getAttrNS(STYLENS, "condition") or "")
                if condicion and _COMPARACIONS[condicion.group(1)](numero, float(condicion.group(2))):
                    destino = self._numeros.get(_nome(mapa.getAttrNS(STYLENS, "apply-style-name")))
                    estilo = estilo if destino is None else destino
                    break
        elif estilo.qname[1] != "text-style":  # un formato de número non cambia o texto
            return False, None
        visible, cor = False, None
        for parte in estilo.childNodes:
            espazo, local = getattr(parte, "qname", (None, None))
            if espazo == NUMBERNS:
                if local in _PARTES_QUE_SE_VEN or (local in ("text", "currency-symbol") and str(parte).strip()):
                    visible = True
            elif (espazo, local) == (STYLENS, "text-properties"):
                cor = _rgb(parte.getAttrNS(FONS, "color"))
        return not visible, cor

    def cela_invisible(self, cela, estilo) -> bool:
        """A cela (que ten contido) non se ve co estilo `estilo`."""
        from odf.namespaces import OFFICENS

        letra, fondo, numero = self._estilo_cela(estilo)
        baleiro, cor_do_formato = self._formato(numero, cela.getAttrNS(OFFICENS, "value-type"),
                                                cela.getAttrNS(OFFICENS, "value"))
        # Sen cor propia, a letra automática adáptase ao fondo: vese.
        return baleiro or _cores_iguais(cor_do_formato or letra, fondo)


def estilos_por_columna(columnas) -> list:
    """De `(repeticións, estilo de cela por defecto)` a [(fin, estilo)]."""
    tramos, posicion = [], 0
    for veces, estilo in columnas:
        posicion += veces
        tramos.append((posicion, estilo))
    return tramos


def estilo_da_columna(tramos: list, indice: int):
    return next((estilo for fin, estilo in tramos if indice < fin), None)
