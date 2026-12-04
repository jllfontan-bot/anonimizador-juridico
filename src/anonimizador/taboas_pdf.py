"""Detección POR COLUMNA nas táboas dos PDF con texto nativo.

Fugas reais do corpus web (BOE + DOG, 28/09/2026): nas listaxes oficiais
en táboa, a cela "APELIDOS, NOME." pártese en varias liñas ("VARELA\\nDOVAL,
\\nANTÍA.", "SALCEDO ROEL, BRAIS\\nMANUEL") e os patróns de texto só collían
parte do nome; e baixo a columna "DNI/NIE/PAS" hai pasaportes e documentos
estranxeiros sen forma recoñecible. Os patróns de texto (`ner.py`,
`recognizers.py`) seguen aí, pero NON abondan: cada forma nova de partir a
cela era unha fuga nova.

Aquí o que manda é a CABECEIRA da columna: se unha táboa ten unha columna
"Apellidos y nombre", "Nome e apelidos", "DNI/NIE/PAS", "NRP"..., cada cela
desa columna é o nome ou o documento dunha persoa, teña a forma que teña.
`page.find_tables()` (PyMuPDF) reconstrúe a táboa a partir das liñas
vectoriais e dá a caixa de cada cela; as palabras xa extraídas
(`pdf_estrutura`) cuxo centro cae nesa caixa son o contido da cela, e as
súas posicións no texto da páxina son o que despois se redacta.

Límites (medidos e sabidos, non esquecidos):
  - Só táboas CON LIÑAS (bordos vectoriais): `find_tables` coa estratexia
    por defecto non ve as táboas sen bordos (columnas aliñadas só con
    espazos). A estratexia "text" si as ve, pero atopa "táboas" en
    calquera texto a dúas columnas -- demasiado ruído para decidir por
    ela que algo é un nome. Esas táboas seguen dependendo dos patróns.
  - Nada en páxinas escaneadas (OCR): non hai liñas vectoriais nin texto
    nativo; a táboa é píxeles.
  - Páxinas xiradas (/Rotate distinto de 0): sáltanse (coordenadas de
    `find_tables` sen comprobar alí).
  - Táboa que continúa noutra páxina SEN repetir a cabeceira: hérdanse os
    papeis das columnas da última táboa con cabeceira da páxina anterior
    só se é a primeira táboa da páxina e ten o MESMO número de columnas
    nas MESMAS posicións (tolerancia `_TOLERANCIA_COLUMNA`). Se a
    maquetación cambia entre páxinas, non se herda nada.
  - Columnas mixtas ("Titular", "Nome/Razón social", "DNI/Razón
    social/Nombre") NON se forzan: poden ser empresas, e taparlas sería
    sobre-anonimizar. Quedan para os patróns e o NER.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

import fitz  # PyMuPDF

from . import nomes_ine

PERSOA = "PERSOA"
DOCUMENTO = "DOCUMENTO"
# Columna mixta ("Propietario", "Titular"): pode ser unha persoa, unha empresa
# ou un organismo. Non se forza: cada anaco da cela (separados por ";") só se
# toma por persoa se ten forma de nome do INE (ver `ner._entidades_de_celas`).
# BOE-B-2025-27849 (lote 4, FUGA): os titulares partidos en liñas quedaban á vista.
MIXTA = "MIXTA"
# A propia cela de cabeceira dunha desas columnas: é un rótulo coñecido, e
# o NER tomaba "Persoa" de "Persoa interesada/DNI" por un nome.
CABECEIRA = "CABECEIRA"


@dataclass
class CelaDatoPersoal:
    """Cela dunha columna de dato persoal. `pezas` son intervalos
    [inicio, fin) no texto da páxina (locais en `pdf_estrutura._PaxinaPdf`,
    globais en `contexto["celas_datos_persoais"]`): normalmente un só, pero
    se a orde de lectura mestura a cela con outra columna, un por cada
    tramo seguido de palabras. `fila` identifica a fila no documento
    (para unir "1º apelido | 2º apelido | Nome" da mesma persoa)."""
    tipo: str
    pezas: list = field(default_factory=list)
    fila: int = 0


def _normalizar_cabeceira(texto: str) -> str:
    sen_acentos = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = sen_acentos.lower().replace("(*)", "").replace("*", "")
    texto = re.sub(r"\s+", " ", texto).strip(" :.")
    return re.sub(r"(?<=[a-z])\d$", "", texto)  # chamada de nota ao pé ("NOME/RAZÓN SOCIAL5")


# Cabeceiras EXACTAS (tras normalizar): unha cabeceira que só CONTÉN a
# palabra ("Nome da parcela", "DNI/NIE da persoa representante" -- un
# formulario baleiro) non vale.
_CABECEIRAS_PERSOA = frozenset("""
apellidos y nombre|apellidos y nombres|apellidos, nombre|apellidos nombre|nombre y apellidos|nombre completo
apelidos e nome|apelidos, nome|nome e apelidos|nome completo
nombre|nome|apellidos|apelidos|apellido|apelido
primer apellido|segundo apellido|1er apellido|1o apellido|2o apellido|1 apellido|2 apellido
primeiro apelido|segundo apelido|1o apelido|2o apelido|1 apelido|2 apelido
persoa interesada|persona interesada|persoa interesada/dni|persona interesada/dni
""".replace("\n", "|").strip("|").split("|"))

_CABECEIRAS_DOCUMENTO = frozenset("""
dni|nie|nif|nrp|pasaporte
dni/nie|dni/nif|nif/nie|dni/nie/pas|dni/nie/pasaporte|dni/nif/nie|nie/pasaporte|dni/pasaporte|dni/nif/cif
documento de identidad|documento de identidade|documento identidad|documento identidade
numeroidentificador|numero identificador|numero de identificacion|numero_identificador
""".replace("\n", "|").strip("|").split("|"))


def _clave_documento(normalizada: str) -> str:
    return re.sub(r"[.\s]", "", normalizada)  # "D.N.I." / "DNI / NIE" -> "dni", "dni/nie"


_CABECEIRAS_MIXTAS = frozenset("""
propietario|propietarios|propietario/a|propietaria|propietarios/as|titular|titulares|titular catastral
proprietario|proprietarios|titular/es|titulares catastrales|propietario/titular|interesado|interesados
""".replace("\n", "|").strip("|").split("|"))


def papel_da_cabeceira(texto: str | None, mixtas: bool = False) -> str | None:
    if not texto:
        return None
    normalizada = _normalizar_cabeceira(texto)
    if mixtas and normalizada in _CABECEIRAS_MIXTAS:
        return MIXTA
    if normalizada in _CABECEIRAS_PERSOA:
        return PERSOA
    if _clave_documento(normalizada) in {_clave_documento(c) for c in _CABECEIRAS_DOCUMENTO}:
        return DOCUMENTO
    return None


# Chamada barata antes de `find_tables` (medio segundo por documento de
# media no corpus): sen ningunha destas palabras na páxina non pode haber
# unha cabeceira das de arriba.
_PISTA_CABECEIRA = re.compile(
    r"\b(?:d\.?n\.?i|n\.?i\.?e|n\.?i\.?f|n\.?r\.?p|pasaporte|apell?idos?|apelidos?|nombre|nome|interesad[ao]"
    r"|documento|propietari[oa]s?|titular(?:es)?)\b",
    re.IGNORECASE,
)

_FILAS_CABECEIRA_MAXIMAS = 3  # cabeceira de grupo ("Datos personales") + a real
_TOLERANCIA_COLUMNA = 3.0  # puntos PDF


@dataclass
class _Papeis:
    """Papeis das columnas dunha táboa con cabeceira, para herdalos se a
    táboa continúa na páxina seguinte sen repetila."""
    por_columna: dict  # índice de columna -> PERSOA/DOCUMENTO
    bordos: list  # x0 de cada columna


def _bordos_columnas(taboa) -> list:
    """x0 de cada columna, da primeira fila que teña tódalas celas."""
    for fila in taboa.rows:
        if all(cela is not None for cela in fila.cells):
            return [cela[0] for cela in fila.cells]
    return []


def _mesmas_columnas(a: list, b: list) -> bool:
    return len(a) == len(b) and bool(a) and all(abs(x - y) <= _TOLERANCIA_COLUMNA for x, y in zip(a, b))


def _papeis_da_taboa(taboa, textos: list) -> tuple:
    """(papeis por columna, primeira fila de datos, fila da cabeceira ou
    None se non está dentro da táboa). Busca a cabeceira nas
    primeiras filas; se a táboa trae a cabeceira fóra (`header.external`,
    texto enriba da táboa), tamén a mira alí."""
    for i, fila in enumerate(textos[:_FILAS_CABECEIRA_MAXIMAS]):
        papeis = {c: p for c, p in ((c, papel_da_cabeceira(t, mixtas=True)) for c, t in enumerate(fila)) if p}
        if papeis:
            return papeis, i + 1, i
    if taboa.header.external:
        papeis = {c: p for c, p in ((c, papel_da_cabeceira(t, mixtas=True)) for c, t in enumerate(taboa.header.names)) if p}
        if papeis:
            return papeis, 0, None
    return {}, 0, None


def _centro_dentro(rect: tuple, caixa: "fitz.Rect") -> bool:
    x = (rect[0] + rect[2]) / 2
    y = (rect[1] + rect[3]) / 2
    return caixa.x0 <= x <= caixa.x1 and caixa.y0 <= y <= caixa.y1


def _pezas_da_cela(palabras: list, caixa: "fitz.Rect") -> list:
    """Intervalos do texto da páxina que ocupan as palabras da cela: un por
    cada tramo de palabras SEGUIDAS na orde de lectura."""
    indices = [i for i, p in enumerate(palabras) if _centro_dentro(p.rect, caixa)]
    pezas = []
    for i in indices:
        if pezas and pezas[-1][2] == i - 1:
            pezas[-1] = (pezas[-1][0], palabras[i].fin, i)
        else:
            pezas.append((palabras[i].inicio, palabras[i].fin, i))
    return [(inicio, fin) for inicio, fin, _ in pezas]


def celas_da_paxina(pagina: "fitz.Page", texto: str, palabras: list, herdados: _Papeis | None,
                    primeira_fila: int) -> tuple:
    """Devolve (celas, papeis_para_a_seguinte_paxina, filas_usadas).
    `palabras` son as `_PalabraPaxina` da páxina (offsets locais)."""
    if pagina.rotation or (herdados is None and not _PISTA_CABECEIRA.search(texto)):
        return [], None, 0
    try:
        taboas = pagina.find_tables().tables
    except Exception:  # noqa: BLE001 -- unha táboa rara nunca pode tumbar a carga do PDF
        return [], None, 0
    taboas = sorted(taboas, key=lambda t: (t.bbox[1], t.bbox[0]))

    celas = []
    ultimos_papeis = None
    fila_id = primeira_fila
    for n, taboa in enumerate(taboas):
        textos = taboa.extract()
        papeis, primeira_de_datos, fila_cabeceira = _papeis_da_taboa(taboa, textos)
        bordos = _bordos_columnas(taboa)
        if not papeis and n == 0 and herdados is not None and _mesmas_columnas(bordos, herdados.bordos):
            papeis, primeira_de_datos = herdados.por_columna, 0
        if not papeis:
            ultimos_papeis = None  # a táboa que pode continuar na seguinte páxina é a ÚLTIMA
            continue
        ultimos_papeis = _Papeis(papeis, bordos)
        if fila_cabeceira is not None:
            cabeceira = taboa.rows[fila_cabeceira]
            for columna in papeis:
                if columna < len(cabeceira.cells) and cabeceira.cells[columna] is not None:
                    pezas = _pezas_da_cela(palabras, fitz.Rect(cabeceira.cells[columna]))
                    if pezas:
                        celas.append(CelaDatoPersoal(CABECEIRA, pezas, 0))
        for fila in taboa.rows[primeira_de_datos:]:
            fila_id += 1
            for columna, papel in papeis.items():
                if columna >= len(fila.cells) or fila.cells[columna] is None:
                    continue
                pezas = _pezas_da_cela(palabras, fitz.Rect(fila.cells[columna]))
                if pezas:
                    celas.append(CelaDatoPersoal(papel, pezas, fila_id))
    return celas, ultimos_papeis, fila_id - primeira_fila


# -- táboas en texto plano: .csv/.tsv e táboas Markdown -----------------------
#
# Fuga real (dec. 2026): un .csv con columnas APELIDO1, APELIDO2, NOME e
# NUMEROIDENTIFICADOR saía cos apelidos e os identificadores á vista, porque
# entraba coma prosa. As cabeceiras non van ser sempre esas (nin sempre as
# hai), así que decide a cabeceira OU, se non di nada, o contido da columna.

_NOME_SOLTO = frozenset(("nome", "nombre"))
_TITULO_PERSOA = re.compile(
    r"apell?ido|apelido|surname"
    r"|(?:nome|nombre).*(?:alumn|estud|persoa|persona|interesad|solicitante|titor|tutor|profesor|docente"
    r"|traballador|trabajador|completo)"
    r"|^(?:alumn[oa](?:/a)?|estudante|estudiante|interesad[oa]|solicitante|profesor(?:/a)?|docente"
    r"|traballador|trabajador|titor|tutor)$"
)
_TITULO_DOCUMENTO = re.compile(
    r"(?<![a-z])(?:dni|nif|nie|pasaporte)(?![a-z])|numero_?identificador|numero identificador|documento (?:de )?identi")
# Columnas que levan nomes propios que NON son de persoas.
_TITULO_ALLEO = re.compile(
    r"centro|colexio|colegio|concello|localidad|municipio|provincia|rua|calle|enderezo|direccion|curso"
    r"|ciclo|modulo|materia|asignatura|estado|pais|lugar|cidade|ciudad|empresa|entidade|entidad|cargo"
    r"|categoria|familia|grupo|observ")
_DOCUMENTO_PLANO = re.compile(r"[XYZ]\d{5,8}[A-Z]?|\d{7,8}[- ]?[A-Z]|[A-Z]{2,3}\d{6}")
_NON_PERSOA = frozenset("cifp ceip cpi cpr ies eoi cee san santa santo sl sa".split())
_PARTICULAS = frozenset("de da do das dos del la las los y e i".split())
_PROPORCION_COLUMNA = 0.6


def papel_do_titulo(texto: str) -> str | None:
    """Coma `papel_da_cabeceira`, admitindo outras formas de dicir o mesmo
    ("Apelidos do alumno", "DNI do solicitante", "Alumno/a")."""
    papel = papel_da_cabeceira(texto)
    if papel:
        return papel
    titulo = _normalizar_cabeceira(texto).replace("_", " ").strip()
    if not titulo or len(titulo) > 60:
        return None
    if _TITULO_DOCUMENTO.search(titulo):
        return DOCUMENTO
    if _TITULO_PERSOA.search(titulo):
        return PERSOA
    return None


def forma_de_nome(valor: str) -> tuple | None:
    """(ten nome de pía, ten apelido) se `valor` está feito só de nomes e
    apelidos do INE; None se non."""
    palabras = [p for p in re.split(r"[\s,\-]+", valor.strip(" .")) if p and p.lower() not in _PARTICULAS]
    if not 1 <= len(palabras) <= 5 or valor.count(",") > 1:
        return None
    nomes, apelidos = nomes_ine.nomes(), nomes_ine.apelidos()
    pia = apelido = False
    for palabra in palabras:
        if not palabra[0].isupper() or palabra.lower() in _NON_PERSOA:
            return None
        chave = nomes_ine.normalizar(palabra)
        if chave not in nomes and chave not in apelidos:
            return None
        pia |= chave in nomes
        apelido |= chave in apelidos
    return pia, apelido


def _papeis_polo_contido(filas: list) -> list:
    """Papel de cada columna segundo os valores de `filas` (listas de str)."""
    ancho = max((len(f) for f in filas), default=0)
    papeis, so_apelidos = [None] * ancho, []
    for i in range(ancho):
        valores = [f[i].strip() for f in filas if i < len(f) and f[i].strip()]
        if not valores:
            continue
        if sum(bool(_DOCUMENTO_PLANO.fullmatch(v)) for v in valores) >= _PROPORCION_COLUMNA * len(valores):
            papeis[i] = DOCUMENTO
            continue
        formas = [forma for forma in map(forma_de_nome, valores) if forma]
        if len(formas) < _PROPORCION_COLUMNA * len(valores):
            continue
        # Nomes de pía na columna: abonda. Só apelidos (que tamén poden ser
        # topónimos): precisa unha columna de nomes ou de documentos ao lado.
        if sum(pia for pia, _ in formas) >= _PROPORCION_COLUMNA * len(formas):
            papeis[i] = PERSOA
        else:
            so_apelidos.append(i)
    if any(papeis):
        for i in so_apelidos:
            papeis[i] = PERSOA
    return papeis


def papeis_da_taboa(valores: list) -> tuple:
    """(papel de cada columna, índice da primeira fila de datos) dunha táboa
    (lista de filas de str). A primeira fila é a cabeceira salvo que teña a
    mesma forma cós datos."""
    titulos = [t.strip().strip('"').strip() for t in valores[0]]
    papeis = [papel_do_titulo(t) for t in titulos]
    if {_normalizar_cabeceira(t) for t, p in zip(titulos, papeis) if p} <= _NOME_SOLTO:
        papeis = [None] * len(titulos)
    # Polo contido: primeiro sen a primeira fila; se esta ten a mesma forma
    # có resto nesas columnas, é que non hai cabeceira.
    polo_contido = _papeis_polo_contido(valores[1:])
    sen_cabeceira = not any(papeis) and any(
        papel and titulo and (_DOCUMENTO_PLANO.fullmatch(titulo) if papel == DOCUMENTO else forma_de_nome(titulo))
        for titulo, papel in zip(titulos, polo_contido))
    for i, papel in enumerate(polo_contido[:len(papeis)]):
        alleo = not sen_cabeceira and _TITULO_ALLEO.search(_normalizar_cabeceira(titulos[i]))
        if papel and not papeis[i] and not alleo:
            papeis[i] = papel
    return papeis, 0 if sen_cabeceira else 1


def _campos_con_posicion(texto: str, inicio: int, delimitador: str):
    """Xera as filas dende `inicio`; cada fila é unha lista de (inicio, fin)
    do contido de cada campo (sen as comiñas)."""
    n, i, fila = len(texto), inicio, []
    while i <= n:
        if i < n and texto[i] == '"':
            a = i + 1
            j = a
            while j < n and not (texto[j] == '"' and texto[j + 1:j + 2] != '"'):
                j += 2 if texto[j] == '"' else 1
            fila.append((a, j))
            i = min(j + 1, n)
            while i < n and texto[i] not in (delimitador, "\n"):
                i += 1
        else:
            a = i
            while i < n and texto[i] not in (delimitador, "\n"):
                i += 1
            fila.append((a, i))
        if i >= n or texto[i] == "\n":
            yield fila
            fila = []
            if i >= n - 1:
                return
        i += 1


def _delimitador_de(texto: str, comezo: int) -> str | None:
    """O separador co que case todas as primeiras liñas teñen o mesmo número
    de campos (polo menos 2 liñas; coa coma, 3 campos)."""
    mellor, puntuacion = None, (0.0, 0)
    for delimitador in (";", "\t", "|", ","):
        anchos = []
        for fila in _campos_con_posicion(texto[comezo:comezo + 20000], 0, delimitador):
            anchos.append(len(fila))
            if len(anchos) == 30:
                break
        if len(anchos) < 2:
            continue
        ancho = max(set(anchos), key=anchos.count)
        if ancho < (3 if delimitador in ",|" else 2):
            continue
        actual = (anchos.count(ancho) / len(anchos), ancho)
        if actual[0] >= 0.8 and actual > puntuacion:
            mellor, puntuacion = delimitador, actual
    return mellor


def celas_de_texto_delimitado(texto: str) -> list:
    """Celas de dato persoal dun texto que é unha táboa (con ou sen
    cabeceira). Unha columna "Nome" soa non abonda pola cabeceira: pode ser o
    nome de calquera cousa (decide o contido). Devolve [] se non é unha
    táboa."""
    comezo = re.match(r"[﻿\s]*", texto).end()
    delimitador = _delimitador_de(texto, comezo)
    if delimitador is None:
        return []
    markdown = delimitador == "|" and texto[comezo:comezo + 1] == "|"
    filas, valores = [], []
    for campos in _campos_con_posicion(texto, comezo, delimitador):
        if markdown and len(campos) < 3:
            break  # rematou a táboa Markdown
        limpos = []
        for a, b in campos:
            while a < b and texto[a] in " \r":
                a += 1
            while b > a and texto[b - 1] in " \r":
                b -= 1
            limpos.append((a, b))
        fila = [texto[a:b] for a, b in limpos]
        if markdown and all(set(v) <= set("-: ") for v in fila):
            continue
        filas.append(limpos)
        valores.append(fila)
    if len(filas) < 2:
        return []

    papeis, primeira = papeis_da_taboa(valores)
    return [
        CelaDatoPersoal(papel, [(a, b)], fila_id)
        for fila_id, campos in enumerate(filas) if fila_id >= primeira
        for papel, (a, b) in zip(papeis, campos) if papel and a < b
    ]
