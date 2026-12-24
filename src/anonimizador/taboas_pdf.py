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
    nome_completo: str | None = None  # só en `celas_xiradas`: ver `recognizers.Entidade`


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
        xiradas, _ = celas_xiradas([(i, dict(enumerate(fila))) for i, fila in enumerate(textos)])
        if xiradas:
            ultimos_papeis = None
            for x in xiradas:
                caixa = taboa.rows[x.fila].cells[x.columna] if x.columna < len(taboa.rows[x.fila].cells) else None
                pezas = _pezas_da_cela(palabras, fitz.Rect(caixa)) if caixa is not None else []
                if pezas:
                    celas.append(CelaDatoPersoal(x.tipo, pezas, fila_id + 1 + x.persoa, x.nome_completo))
            fila_id += 1 + max(x.persoa for x in xiradas)
            continue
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
    r"|categoria|familia|grupo|observ|orixe|origen|procedencia|destino|activ|prazas|plazas")
_DOCUMENTO_PLANO = re.compile(r"[XYZ]\d{5,8}[A-Z]?|\d{7,8}[- ]?[A-Z]|[A-Z]{2,3}\d{6}")
_NON_PERSOA = frozenset("cifp ceip cpi cpr ies eoi cee san santa santo sl sa si sí no non un una unha río rio".split())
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


# -- táboas xiradas: os rótulos na primeira columna e unha persoa por columna ----
#
#   Nombre    | Manuel            | Lucía
#   Apellidos | Ferrándiz Salcedo | Otero Baamonde
#   DNI       | 30014811Z         | 30015928T
#
# Fuga (24/12/2026): "Nombre" tomábase pola cabeceira da SÚA columna, así que os
# nomes, que van á dereita, quedaban en mans do NER: uns saían á vista e outros
# levaban o código doutra persoa. Vale tamén para as fichas de dúas columnas
# ("Nombre | Manuel"), unha ou varias seguidas.

_NOME_DE_PIA_ROTULO = frozenset(("nombres", "nomes", "nombre(s)", "nome(s)"))
# Chamada barata: sen isto a cela non pode ser un rótulo (follas de miles de filas).
_PISTA_ROTULO = re.compile(
    r"apell?id|surname|nom(?:e|bre)|d\W?\s?n\W?\s?i|n\W?\s?i\W?\s?[ef]|nrp|pasaporte|document|identific|propi?r?ietari"
    r"|titular|interesad|perso[an]|alumn|estud|solicitante|profesor|docente|traba[lj]|t[iu]tor", re.IGNORECASE)


@dataclass
class CelaXirada:
    fila: int
    columna: int
    tipo: str  # PERSOA, DOCUMENTO, MIXTA ou CABECEIRA
    persoa: int = 0  # número da persoa na táboa
    nome_completo: str | None = None
    liña: int | None = None  # a liña da cela, se nela hai varias persoas (`celas_por_filas`)


def _rotulo(valor: str | None) -> tuple | None:
    """(papel, clase) dun rótulo; clase: "nome", "apelido1", "apelido2",
    "enteiro" ou, nos documentos, o propio rótulo. None se non o é."""
    if not valor or len(valor) > 60 or not _PISTA_ROTULO.search(valor):
        return None
    titulo = _normalizar_cabeceira(valor).replace("_", " ")
    papel = papel_da_cabeceira(valor, mixtas=True) or papel_do_titulo(valor)
    if papel is None:
        return (PERSOA, "nome") if titulo in _NOME_DE_PIA_ROTULO else None
    if papel == DOCUMENTO:
        return papel, titulo
    apelido, nome = re.search(r"apell?ido|surname", titulo), re.search(r"\bnom(?:e|bre)\b", titulo)
    if apelido and not nome:
        return papel, "apelido2" if re.search(r"segundo|2", valor, re.IGNORECASE) else "apelido1"
    return papel, "nome" if nome and not apelido and "complet" not in titulo else "enteiro"


def _parece_dato(valor: str) -> bool:
    """Nome ou documento (non "texto", "obrigatorio"... dun dicionario de datos)."""
    palabras = valor.split()
    return bool(forma_de_nome(valor) or _DOCUMENTO_PLANO.fullmatch(valor.replace(".", "").upper())
                or (len(palabras) >= 2 and all(p[0].isupper() and p.strip(".,").isalpha() for p in palabras)))


def _e_columna_de_rotulos(rotulos: list, columna: int, filas: list) -> bool:
    """`rotulos`: [(fila, papel, clase, valores á dereita)] dunha columna."""
    papeis = {papel for _, papel, _, _ in rotulos}
    clases = {clase for _, _, clase, _ in rotulos}
    de_nome = clases & {"nome", "apelido1", "apelido2"} or any(
        papel == PERSOA and clase == "enteiro" for _, papel, clase, _ in rotulos)
    if not papeis & {PERSOA, MIXTA}:
        return False  # "Tipo de documento": DNI, NIE, Pasaporte... é unha columna normal
    if len(clases) >= 2 and (clases & {"nome", "apelido1", "apelido2"} or DOCUMENTO in papeis):
        return any(_parece_dato(v) for _, _, _, valores in rotulos for v in valores.values())
    # Un só rótulo coñecido ("Nombre y apellidos", e debaixo "Domicilio", "Teléfono"):
    # só se á dereita hai nomes enteiros e debaixo non.
    if not de_nome:
        return False
    ultima = rotulos[-1][0]
    dereita = [v for _, _, _, valores in rotulos for v in valores.values()]
    debaixo = [v for fila, celas in filas if fila > ultima and (v := (celas.get(columna) or "").strip())]
    enteiros = sum(forma_de_nome(v) == (True, True) and len(v.split()) >= 2 for v in dereita)
    return (enteiros >= _PROPORCION_COLUMNA * len(dereita)
            and sum(bool(forma_de_nome(v)) for v in debaixo) < _PROPORCION_COLUMNA * max(len(debaixo), 1))


_PARTES_DO_NOME = ("nome", "apelido1", "apelido2", "enteiro")


def _e_outra_persoa(clases: set, clase: str) -> bool:
    """O rótulo `clase` xa non é da persoa que ten os rótulos `clases`."""
    return (clase in clases or (clase == "enteiro" and bool(clases & set(_PARTES_DO_NOME)))
            or (clase in _PARTES_DO_NOME and "enteiro" in clases))


def _nome_das_partes(partes: dict) -> str | None:
    """"Manuel Ferrándiz Salcedo" de {"nome": ..., "apelido1": ...}; "Ferrándiz
    Salcedo, Manuel" nunha soa cela ponse na orde natural, coma no resto do documento."""
    nome = " ".join(" ".join(partes[k].split()) for k in _PARTES_DO_NOME if k in partes)
    apelidos, coma, pia = nome.partition(",")
    if coma and "," not in pia and apelidos.strip() and pia.strip():
        nome = f"{pia.strip()} {apelidos.strip()}"
    return nome or None


def _fichas(rotulos: list, con_texto: set) -> list:
    """Parte os rótulos dunha columna en fichas: unha persoa nova (por columna
    de valores) cando se repite un rótulo ou tras un oco maior ca o normal."""
    saltos = [b[0] - a[0] for a, b in zip(rotulos, rotulos[1:])]
    normal = min(saltos, default=1)
    fichas, clases, anterior = [], set(), None
    for rotulo in rotulos:
        fila, _, clase, _ = rotulo
        repetido = _e_outra_persoa(clases, clase)
        oco = anterior is not None and fila - anterior > normal and any(
            f not in con_texto for f in range(anterior + 1, fila))
        if not fichas or repetido or oco:
            fichas.append([])
            clases = set()
        fichas[-1].append(rotulo)
        clases.add(clase)
        anterior = fila
    return fichas


def celas_xiradas(filas: list) -> tuple:
    """([`CelaXirada`], filas que ocupan) dunha táboa cos rótulos en columna.
    `filas`: [(número de fila, {columna: texto})], en orde. ([], set()) se non
    a hai: a táboa trátase coma sempre."""
    por_columna: dict = {}
    for fila, celas in filas:
        rotulos = {c: r for c, v in celas.items() if (r := _rotulo(v))}
        if not rotulos:
            continue
        columnas = sorted(c for c, v in celas.items() if v and v.strip())
        for c, (papel, clase) in rotulos.items():
            valores = {}
            for d in columnas:
                if d > c:
                    if d in rotulos:
                        break
                    if not celas[d].strip().endswith(":"):  # outro rótulo: formulario en branco
                        valores[d] = celas[d].strip()
            if valores:
                por_columna.setdefault(c, []).append((fila, papel, clase, valores))
    saida, ocupadas, persoa = [], set(), 0
    con_texto = {fila for fila, celas in filas if any(v and v.strip() for v in celas.values())}
    for columna, rotulos in sorted(por_columna.items()):
        if not _e_columna_de_rotulos(rotulos, columna, filas):
            continue
        for ficha in _fichas(rotulos, con_texto):
            ocupadas.update(range(ficha[0][0], ficha[-1][0] + 1))
            numeros: dict = {}
            partes: dict = {}
            for _, papel, clase, valores in ficha:
                for d, valor in valores.items():
                    if d not in numeros:
                        numeros[d] = persoa
                        persoa += 1
                    if papel != DOCUMENTO:
                        partes.setdefault(d, {})[clase] = valor
            for fila, papel, clase, valores in ficha:
                saida.append(CelaXirada(fila, columna, CABECEIRA))
                for d in valores:
                    saida.append(CelaXirada(fila, d, papel, numeros[d], _nome_das_partes(partes.get(d, {}))))
    return saida, ocupadas


# -- táboas normais de Word e ODT -------------------------------------------------
#
# Fuga (24/12/2026): as táboas dos .docx/.odt ían ao NER coma prosa, unha cela
# por liña, e en "Nombre | Apellidos | DNI" algún nome quedaba á vista. O papel
# de cada columna decídeo `papeis_da_taboa` (coa mesma prudencia ca no .csv:
# "Nombre" só non abonda) e aquí xúntanse as columnas de cada persoa.

def _clase_polo_contido(valores: list) -> str:
    formas = [forma for v in valores if (forma := forma_de_nome(v))]
    enteiros = sum(forma == (True, True) and len(v.split()) >= 2 for v in valores if (forma := forma_de_nome(v)))
    if not formas or enteiros * 2 >= len(formas):
        return "enteiro"
    return "nome" if sum(pia for pia, _ in formas) * 2 >= len(formas) else "apelido1"


def _persoas_por_columnas(columnas: list) -> list:
    """Parte [(columna, papel, clase)] nas columnas de cada persoa. Se hai menos
    documentos ca persoas ("Interesado | Representante | DNI") non se sabe de
    quen son: van á parte."""
    persoas, clases = [], set()
    for columna in columnas:
        if not persoas or _e_outra_persoa(clases, columna[2]):
            persoas.append([])
            clases = set()
        persoas[-1].append(columna)
        clases.add(columna[2])
    con_nome = [p for p in persoas if any(papel != DOCUMENTO for _, papel, _ in p)]
    con_documento = [p for p in persoas if any(papel == DOCUMENTO for _, papel, _ in p)]
    if len(con_nome) > 1 and len(con_documento) < len(con_nome):
        soltos = [[c] for p in persoas for c in p if c[1] == DOCUMENTO]
        persoas = [resto for p in persoas if (resto := [c for c in p if c[1] != DOCUMENTO])] + soltos
    return persoas


def _liñas_con_persoas(valor: str) -> list:
    """As liñas dunha cela se cada unha é unha persoa distinta; se non, []."""
    liñas = [l for l in valor.split("\n") if l.strip()]
    if len(liñas) > 1 and all(len(l.split()) >= 2 and forma_de_nome(l) == (True, True) for l in liñas):
        return liñas
    return []


def celas_por_filas(filas: list) -> list:
    """[`CelaXirada`] dunha táboa normal (unha persoa por fila), sen texto
    delimitado nin liñas de PDF: a dun .docx/.odt. `filas`: coma en
    `celas_xiradas`; nunha cela, as liñas sepáranse con "\n"."""
    filas = [(n, {c: v.strip() for c, v in celas.items() if v and v.strip()}) for n, celas in filas]
    filas = [(n, celas) for n, celas in filas if celas]
    # A cabeceira pode ir debaixo dun título ("Intervenientes") combinado.
    comezo = next((i for i, (_, celas) in enumerate(filas[:_FILAS_CABECEIRA_MAXIMAS])
                   if any(_rotulo(v) for v in celas.values())), 0)
    filas = filas[comezo:]
    if len(filas) < 2:
        return []
    ancho = 1 + max(c for _, celas in filas for c in celas)
    papeis, primeira = papeis_da_taboa([[celas.get(c, "") for c in range(ancho)] for _, celas in filas])
    cabeceira = filas[0][1] if primeira else {}
    columnas = []
    for c, papel in enumerate(papeis):
        rotulo = _rotulo(cabeceira.get(c))
        if papel is None and rotulo and rotulo[0] == MIXTA:
            papel = MIXTA
        if papel is None:
            continue
        clase = rotulo[1] if rotulo else "documento" if papel == DOCUMENTO else _clase_polo_contido(
            [celas[c] for _, celas in filas[primeira:] if c in celas])
        columnas.append((c, papel, clase))
    persoas = _persoas_por_columnas(columnas)
    saida, numero = [], 0
    for n, celas in filas:
        # A cabeceira, tamén repetida máis abaixo.
        if cabeceira and all(cabeceira.get(c) == v for c, v in celas.items()):
            saida += [CelaXirada(n, c, CABECEIRA) for c, _, _ in columnas if c in celas]
            continue
        # Un subtítulo dentro da táboa ("ADMITIDOS"), non unha persoa.
        if len(celas) == 1 and ancho > 1 and not any(map(_parece_dato, celas.values())):
            continue
        for persoa in persoas:
            presentes = [(c, papel, clase) for c, papel, clase in persoa
                         if c in celas and not celas[c].endswith(":")]  # ":": un rótulo de formulario
            nomes = [(c, clase) for c, papel, clase in presentes if papel != DOCUMENTO]
            liñas = _liñas_con_persoas(celas[nomes[0][0]]) if len(nomes) == 1 else []
            if liñas:  # varias persoas na mesma cela, unha por liña, cos seus documentos se casan
                for c, papel, _ in presentes:
                    desta = [l for l in celas[c].split("\n") if l.strip()]
                    casan = len(desta) == len(liñas)
                    for i in range(len(desta)):
                        saida.append(CelaXirada(n, c, papel, numero + i if casan else numero + len(liñas),
                                                _nome_das_partes({"enteiro": liñas[i]}) if casan else None, i))
                numero += len(liñas) + 1
                continue
            nome = _nome_das_partes({clase: celas[c] for c, clase in nomes})
            saida += [CelaXirada(n, c, papel, numero, nome) for c, papel, _ in presentes]
            numero += 1
    return saida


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

    xiradas, ocupadas = celas_xiradas([(i, dict(enumerate(fila))) for i, fila in enumerate(valores)])
    celas = [CelaDatoPersoal(x.tipo, [filas[x.fila][x.columna]], len(filas) + x.persoa, x.nome_completo)
             for x in xiradas]
    for tramo in _tramos_seguidos([i for i in range(len(filas)) if i not in ocupadas]):
        if len(tramo) < 2:
            continue
        papeis, primeira = papeis_da_taboa([valores[i] for i in tramo])
        celas += [
            CelaDatoPersoal(papel, [(a, b)], fila_id)
            for fila_id in tramo[primeira:]
            for papel, (a, b) in zip(papeis, filas[fila_id]) if papel and a < b
        ]
    return celas


def _tramos_seguidos(numeros: list) -> list:
    tramos: list = []
    for n in numeros:
        if tramos and tramos[-1][-1] == n - 1:
            tramos[-1].append(n)
        else:
            tramos.append([n])
    return tramos
