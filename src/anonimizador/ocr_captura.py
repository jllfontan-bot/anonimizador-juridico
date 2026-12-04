"""OCR de capturas de pantalla e outras imaxes dixitais.

Unha soa pasada de Tesseract le mal unha captura dunha aplicación (letra
pequena, texto branco sobre azul, reixas): no caso real que motivou isto
(dec. 2026) quedaban nomes á vista. Ademais xuntaba nunha liña a columna
lateral co formulario do lado, e ao tapar o nome borraba tamén o rótulo.

Aquí fanse varias pasadas (a imaxe tal cal e ampliada, sen liñas), quédase
a lectura máis fiable de cada palabra e pártese a liña onde hai un oco
grande, para que cada columna sexa un anaco de texto propio.

Vale para calquera formato e tamén para as imaxes pegadas dentro dun PDF
ou Word: decídese polos píxeles (`ler`), non pola extensión. Os escaneos e
as fotos (con gran) seguen pola lectura de sempre.
"""

from __future__ import annotations

import re
import shutil

import cv2
import fitz  # PyMuPDF
import numpy as np
import pytesseract
from PIL import Image
from pytesseract import Output

from . import nomes_ine, taboas_pdf
from .pdf import _DPI_OCR, TesseractNonInstalado, _idioma_dispoñible

_TIMEOUT = 120  # segundos por pasada
_CONFIANZA_MINIMA = 40
_ALTURA_PALABRA = (4, 60)  # píxeles (xa normalizados); fóra disto é un debuxo
_OCO_DE_COLUMNA = 1.2  # veces a altura da liña
# Unha imaxe dixital ten a maioría dos píxeles veciños idénticos (medido:
# captura 0,89; a mesma en JPEG 0,66; escaneo con gran 0,07).
_VECIÑOS_IGUAIS_MINIMO = 0.5
_COR_MINIMA = 0.005  # fracción de píxeles con cor: unha aplicación
_LETRA_PEQUENA = 16  # altura mediana de palabra, en píxeles
# Con letra máis alta redúcese antes de ler: sen isto perdíanse datos en
# texto corrido (21 de 25 a 200 ppp; 25 de 25 normalizado).
_LETRA_NORMALIZADA = 14
_GROSOR_DE_TRAZO = 5  # píxeles, coa letra xa normalizada
_LADO_DE_LETRA = 15
_FONDO_ESCURO_MINIMO = 0.01  # fracción da imaxe


def _sen_liñas(imaxe, k: int):
    """Quita as liñas longas (bordos de táboas e caixas) dunha imaxe en
    branco e negro."""
    inversa = 255 - imaxe
    horizontais, verticais = (
        cv2.morphologyEx(inversa, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, forma))
        for forma in ((30 * k, 1), (1, 20 * k))
    )
    return 255 - cv2.subtract(inversa, cv2.max(horizontais, verticais))


def _fondos_en_claro(gris):
    """`gris` coas zonas de fondo escuro invertidas (letra branca sobre a
    barra de cor dunha táboa ou dunha aplicación), ou None se case non as
    hai. Son as manchas macizas: os trazos das letras e as liñas finas
    desaparecen na apertura, e o peche recheo despois as letras brancas."""
    escuro = (gris < 150).astype(np.uint8)
    for operacion, lado in ((cv2.MORPH_OPEN, _GROSOR_DE_TRAZO), (cv2.MORPH_CLOSE, _LADO_DE_LETRA)):
        escuro = cv2.morphologyEx(escuro, operacion, cv2.getStructuringElement(cv2.MORPH_RECT, (lado, lado)))
    if escuro.mean() < _FONDO_ESCURO_MINIMO:
        return None
    return np.where(escuro > 0, 255 - gris, gris)


def _pasadas(gris):
    """(imaxe, escala, modo de segmentación de Tesseract)."""
    dobre = cv2.resize(gris, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    fixo = cv2.threshold(dobre, 185, 255, cv2.THRESH_BINARY)[1]
    adaptativo = cv2.adaptiveThreshold(
        dobre, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 12)
    pasadas = [(gris, 1, 3), (gris, 1, 11), (_sen_liñas(fixo, 2), 2, 6), (_sen_liñas(adaptativo, 2), 2, 11)]
    claro = _fondos_en_claro(gris)
    if claro is not None:
        claro = cv2.resize(claro, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        # En branco e negro: en gris, Tesseract non atopaba o texto da barra.
        pasadas.append((_sen_liñas(cv2.threshold(claro, 130, 255, cv2.THRESH_BINARY)[1], 2), 2, 6))
    return pasadas


def _tesseract(imaxe, modo: int) -> dict:
    return pytesseract.image_to_data(
        Image.fromarray(imaxe), lang=_idioma_dispoñible(), config=f"--oem 1 --psm {modo}",
        output_type=Output.DICT, timeout=_TIMEOUT,
    )


def _altura_da_letra(gris) -> float | None:
    datos = _tesseract(gris, 11)
    alturas = [datos["height"][i] for i, t in enumerate(datos["text"])
               if len(t.strip()) > 2 and float(datos["conf"][i]) >= 60]
    return float(np.median(alturas)) if len(alturas) >= 3 else None


def _ler_palabras(gris) -> list:
    """(confianza, x0, y0, x1, y1, texto) en píxeles de `gris`."""
    palabras = []
    for imaxe, k, modo in _pasadas(gris):
        datos = _tesseract(imaxe, modo)
        for i, texto in enumerate(datos["text"]):
            confianza = float(datos["conf"][i])
            if not texto.strip(" |") or confianza < _CONFIANZA_MINIMA:  # "|": bordo dunha reixa
                continue
            x, y, ancho, alto = (datos[c][i] / k for c in ("left", "top", "width", "height"))
            if _ALTURA_PALABRA[0] <= alto <= _ALTURA_PALABRA[1]:
                palabras.append((confianza, x, y, x + ancho, y + alto, texto.strip()))
    return palabras


def _e_dixital(rgb) -> bool:
    gris = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    return float((gris[:, 1:] == gris[:, :-1]).mean()) >= _VECIÑOS_IGUAIS_MINIMO


def _ten_cor(rgb) -> bool:
    amplitude = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2)
    return float((amplitude > 40).mean()) >= _COR_MINIMA


def _coma_lida_coma_punto(anaco: list) -> list:
    """"Pereiro Souto. Brais" -> "Pereiro Souto, Brais": se non, a mesma
    persoa recibía dous códigos. E "Vidal, lago" -> "Vidal, Iago": a "I"
    maiúscula lida coma "l" deixaba o nome sen recoñecer e á vista."""
    apelidos, nomes = nomes_ine.apelidos(), nomes_ine.nomes()
    saida = list(anaco)
    for i, (p, seguinte) in enumerate(zip(anaco, anaco[1:])):
        palabra = p[5].lstrip("[|(")
        if (len(palabra) > 3 and palabra.endswith(".")
                and nomes_ine.normalizar(palabra[:-1]) in apelidos
                and nomes_ine.normalizar(seguinte[5].rstrip(",.]|")) in nomes):
            saida[i] = p[:5] + (p[5][:-1] + ",",)
    for i in range(1, len(saida)):
        palabra = saida[i][5]
        if (saida[i - 1][5].endswith(",") and palabra.startswith("l")
                and nomes_ine.normalizar("I" + palabra[1:].rstrip(",.]|")) in nomes):
            saida[i] = saida[i][:5] + ("I" + palabra[1:],)
    return saida


def ler(rgb, altura_previa: float | None = None) -> list | None:
    """Anacos de palabras (confianza, x0, y0, x1, y1, texto), en píxeles de
    `rgb`, ou None se a imaxe non é das que precisan esta lectura (escaneo,
    foto, letra grande sen cor, case sen texto). `altura_previa`: altura
    mediana de palabra dunha lectura xa feita, para non medila dúas veces
    nunha páxina en branco e negro de letra claramente grande."""
    if shutil.which("tesseract") is None:
        raise TesseractNonInstalado()
    if min(rgb.shape[:2]) < 32 or not _e_dixital(rgb):
        return None
    cor = _ten_cor(rgb)
    if not cor and altura_previa and altura_previa > 1.5 * _LETRA_PEQUENA:
        return None
    gris = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    altura = _altura_da_letra(gris)
    if altura is None or (altura > _LETRA_PEQUENA and not cor):
        return None
    factor = min(1.0, _LETRA_NORMALIZADA / altura)
    if factor < 1:
        gris = cv2.resize(gris, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    return [
        _coma_lida_coma_punto([(p[0], *(c / factor for c in p[1:5]), p[5]) for p in anaco])
        for anaco in _anacos(_ler_palabras(gris))
    ]


def _solapan(a: tuple, b: tuple) -> bool:
    ancho = min(a[3], b[3]) - max(a[1], b[1])
    alto = min(a[4], b[4]) - max(a[2], b[2])
    if ancho <= 0 or alto <= 0:
        return False
    menor = min((a[3] - a[1]) * (a[4] - a[2]), (b[3] - b[1]) * (b[4] - b[2]))
    return ancho * alto >= 0.3 * menor


def _anacos(palabras: list) -> list:
    """Quédase unha lectura por sitio e agrupa en liñas partidas nos ocos."""
    escollidas = []
    for palabra in sorted(palabras, key=lambda p: (-(p[0] // 5), -len(p[5]))):
        if not any(_solapan(palabra, outra) for outra in escollidas):
            escollidas.append(palabra)
    # De esquerda a dereita, cada palabra únese ao anaco que remata máis
    # preto á súa altura. Non se agrupa antes por filas: as filas de dúas
    # columnas veciñas non coinciden e entrelazadas partían os nomes.
    anacos = []
    for palabra in sorted(escollidas, key=lambda p: p[1]):
        mellor = None
        for anaco in anacos:
            anterior = anaco[-1]
            alturas = palabra[4] - palabra[2], anterior[4] - anterior[2]
            comun = min(palabra[4], anterior[4]) - max(palabra[2], anterior[2])
            # Tras a coma de "Apelidos, Nome" tolérase un oco maior.
            oco = _OCO_DE_COLUMNA * max(alturas) * (2 if anterior[5].endswith(",") else 1)
            distancia = palabra[1] - anterior[3]
            if (comun >= 0.5 * min(alturas) and -min(alturas) <= distancia <= oco
                    and (mellor is None or distancia < mellor[0])):
                mellor = distancia, anaco
        if mellor:
            mellor[1].append(palabra)
        else:
            anacos.append([palabra])
    return _en_orde_de_lectura(anacos)


def _en_orde_de_lectura(anacos: list) -> list:
    """Fila a fila e, dentro de cada fila, de esquerda a dereita. As celas
    dunha fila non rematan á mesma altura exacta (acentos, letras con rabo):
    ordenando só pola altura saían trocadas."""
    def centro(anaco):
        return float(np.median([(p[2] + p[4]) / 2 for p in anaco]))

    filas = []  # (centro da primeira, anacos)
    for anaco in sorted(anacos, key=centro):
        altura = float(np.median([p[4] - p[2] for p in anaco]))
        if filas and centro(anaco) - filas[-1][0] <= 0.5 * altura:
            filas[-1][1].append(anaco)
        else:
            filas.append((centro(anaco), [anaco]))
    return [a for _, fila in filas for a in sorted(fila, key=lambda a: a[0][1])]


# -- nomes e documentos pola forma do anaco ----------------------------------

_BORDOS = " \t[]|(){}'\".:;-_"
_PAL = r"[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'’-]+"
_APELIDOS_NOME = re.compile(
    r"(?:^|(?<=Alumno/a ))[\[\]|'(]*[ \t]*"
    r"(?P<nome>(?P<apelidos>" + _PAL + r"(?:[ \t]+(?:(?:de|da|do|del|la)[ \t]+)?" + _PAL + r"){0,3})"
    r"[,.][ \t]*(?P<pia>" + _PAL + r"(?:[ \t]+" + _PAL + r"){0,2}))[ \t\]|)]*$",
    re.MULTILINE,
)
_DOCUMENTO = re.compile(
    r"\b(?:DNI|NIF|NIE)(?:[ \t]*/[ \t]*(?:Pas|NIE|NIF)\b)?\.?[\s:\[\]|]{0,6}(?P<numero>[A-Z0-9]{7,12})\b")


def celas(texto: str, caixas: list | None = None) -> list:
    """Nomes e documentos dunha captura que se recoñecen sen contexto de
    frase:
      - "Apelidos, Nome" nun anaco propio (listaxes das aplicacións), aínda
        que o OCR confunda algunha letra ("Aleiandro"): abonda con que unha
        palabra sexa nome ou apelido do INE;
      - un anaco enteiro feito de nome de pía e apelidos, sen coma;
      - o número que segue a un rótulo "DNI";
      - con `caixas` ((inicio, fin, rect) de cada palabra), o que queda
        debaixo dun título de columna de persoa ou documento."""
    nomes, apelidos = nomes_ine.nomes(), nomes_ine.apelidos()
    atopadas = []

    def engadir(papel, intervalo):
        if not any(a < intervalo[1] and b > intervalo[0] for c in atopadas for a, b in c.pezas):
            atopadas.append(taboas_pdf.CelaDatoPersoal(papel, [intervalo], len(atopadas)))

    for m in _APELIDOS_NOME.finditer(texto):
        if (any(nomes_ine.normalizar(p) in apelidos for p in m["apelidos"].split())
                or any(nomes_ine.normalizar(p) in nomes for p in m["pia"].split())):
            engadir(taboas_pdf.PERSOA, m.span("nome"))
    for liña in re.finditer(r"[^\n]+", texto):
        valor = liña.group().strip(_BORDOS)
        if len(valor.split()) >= 2 and taboas_pdf.forma_de_nome(valor) == (True, True):
            inicio = liña.start() + liña.group().index(valor)
            engadir(taboas_pdf.PERSOA, (inicio, inicio + len(valor)))
    for m in _DOCUMENTO.finditer(texto):
        if sum(c.isdigit() for c in m["numero"]) >= 6:
            engadir(taboas_pdf.DOCUMENTO, m.span("numero"))
    for papel, intervalo in _baixo_un_titulo(texto, caixas or []):
        engadir(papel, intervalo)
    return atopadas


def _baixo_un_titulo(texto: str, caixas: list) -> list:
    """(papel, intervalo) dos anacos que van debaixo dun título de columna,
    mentres non haxa un salto vertical grande."""
    anacos = []  # (inicio, fin, x0, y0, x1, y1)
    for liña in re.finditer(r"[^\n]+", texto):
        rects = [r for a, b, r in caixas if a >= liña.start() and b <= liña.end()]
        if rects:
            anacos.append((liña.start(), liña.end(), min(r[0] for r in rects), min(r[1] for r in rects),
                           max(r[2] for r in rects), max(r[3] for r in rects)))
    atopados = []
    for titulo in anacos:
        papel = taboas_pdf.papel_do_titulo(texto[titulo[0]:titulo[1]].strip(_BORDOS))
        if not papel:
            continue
        _, _, x0, y0, x1, y1 = titulo
        altura = max(y1 - y0, 0.1)
        abaixo = y1
        for a, b, cx0, cy0, cx1, cy1 in sorted(anacos, key=lambda c: c[3]):
            if cy0 < y1 - altura / 2 or min(x1, cx1) - max(x0, cx0) <= 0:
                continue
            if cy0 - abaixo > 3 * altura:
                break
            abaixo = cy1
            valor = texto[a:b].strip(_BORDOS)
            if not valor:
                continue
            inicio = a + texto[a:b].index(valor)
            if papel == taboas_pdf.DOCUMENTO:
                if sum(c.isdigit() for c in valor) >= 6 and len(valor.split()) == 1:
                    atopados.append((papel, (inicio, inicio + len(valor))))
            elif taboas_pdf.forma_de_nome(valor):
                atopados.append((papel, (inicio, inicio + len(valor))))
    return atopados
