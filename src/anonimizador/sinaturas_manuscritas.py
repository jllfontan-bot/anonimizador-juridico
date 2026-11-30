"""Sinaturas manuscritas nos PDF (e nas imaxes, que pasan por PDF).

Ata o 30/11/2026 só se tapaban os campos de sinatura dixital: unha firma de
bolígrafo -- pegada coma imaxe nun certificado, dentro dun escaneo ou
debuxada con trazos -- saía á vista, e moitas déixanse ler.

Recoñécense pola forma, sen modelo ningún: un compoñente de tinta grande,
de trazo moi fino para o seu tamaño, oco e revirado, que non é unha liña
recta nin letra impresa. Como un logotipo de liñas ou un gráfico poden
parecerse, fai falta ademais unha PISTA: tinta azul nunha imaxe ou nun
escaneo, ou cerca unha palabra de sinatura («Fdo.», «Asdo.», «Firmado»...)
ou un nome de persoa que se está a tapar.

LÍMITES: é unha heurística. Pódense escapar sinaturas moi pequenas, moi
grosas, en negro e sen pista cerca, ou pegadas a un texto que as faga
parecer outra cousa; e pode tapar de máis un debuxo que se lles pareza. O
resultado hai que revisalo. Só PDF e imaxes: as imaxes incrustadas nun
.docx ou .odt non se analizan.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import cv2
import fitz  # PyMuPDF
import numpy as np

ETIQUETA = "[SINATURA]"

_DPI = 150
_ESCALA = _DPI / 72  # píxeles por punto
# Tinta: algún canal escuro (colle o negro e o azul; deixa fóra os fondos e
# as marcas de auga en cor clara).
_CANAL_TINTA = 170
_RAIA_RECTA_MINIMA = 30  # puntos: unha liña recta deste longo é raia ou grella
# Tamaño dunha sinatura (puntos). Unha liña de letra impresa non chega aos 14
# de alto.
_LADO_LONGO_MINIMO = 30
_LADO_CURTO_MINIMO = 14
_ALTURA_MAXIMA = 180
_ANCHO_MAXIMO = 0.8  # da páxina (unha firma pegada pode encher a súa propia imaxe)
_RECHEO_MAXIMO = 0.22  # tinta / caixa: unha letra grosa ou un selo cheo pasan disto
_GROSO_MAXIMO = 3.5  # puntos
_TAMANO_ENTRE_GROSO_MINIMO = 18  # lado longo / groso do trazo
_REVIRADO_MINIMO = 2.6  # contorno / (ancho + alto): unha curva solta queda por baixo
_UNIR_A = 8  # puntos: anacos veciños da mesma sinatura
_AZUL_MINIMO = 0.5  # fracción da tinta
_CERCA_HORIZONTAL = 40  # puntos entre a sinatura e a súa pista
_CERCA_VERTICAL = 70
_IMAXE_PAXINA = 0.5  # unha imaxe que ocupa máis ca isto é un escaneo
_IMAXE_BRANCO_MINIMO = 0.6  # fondo claro dunha sinatura pegada coma imaxe
_IMAXE_TINTA_MAXIMA = 0.3
# Se menos tinta ca isto é da sinatura, a imaxe leva máis cousas (un anaco
# escaneado): bórrase só a zona da sinatura, non a imaxe enteira.
_IMAXE_TINTA_DA_SINATURA = 0.6
_PIXELES_MAXIMOS = 40_000_000
_MARXE_RECT = 4  # puntos
# `apply_redactions` só dá por cuberto un trazo cunha marxe folgada arredor
# (coas puntas dos ángulos, con 4 puntos non chegaba e a firma quedaba).
_MARXE_TRAZO = 12  # puntos

_PALABRA_DE_SINATURA_RE = re.compile(
    r"^\W*(fdo|fda|fdor|asdo|asda|firm|sinad|sinatur|asinad|asinatur|r[uú]bric|signed|signature)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Sinatura:
    rect: tuple  # coordenadas SEN rotar da páxina
    tipo: str  # "imaxe" (incrustada), "escaneo" (píxeles) ou "trazos" (vectorial)
    xref: int = 0


@dataclass(frozen=True)
class _Trazo:
    caixa: tuple  # píxeles
    azul: float


def _tinta(rgb: np.ndarray) -> np.ndarray:
    return (rgb.min(axis=2) < _CANAL_TINTA).astype(np.uint8)


def _sen_raias_rectas(tinta: np.ndarray) -> np.ndarray:
    longo = max(3, int(_RAIA_RECTA_MINIMA * _ESCALA))
    raias = np.zeros_like(tinta)
    for forma in ((longo, 1), (1, longo)):
        nucleo = cv2.getStructuringElement(cv2.MORPH_RECT, forma)
        raias |= cv2.morphologyEx(tinta, cv2.MORPH_OPEN, nucleo)
    return tinta & ~cv2.dilate(raias, np.ones((3, 3), np.uint8)) & 1


def _unir(trazos: list) -> list:
    """Funde os trazos cuxas caixas quedan a menos de `_UNIR_A`."""
    marxe = _UNIR_A * _ESCALA
    pendentes = list(trazos)
    unidos = []
    while pendentes:
        actual = pendentes.pop()
        mudou = True
        while mudou:
            mudou = False
            for outro in list(pendentes):
                a, b = actual.caixa, outro.caixa
                if a[0] - marxe <= b[2] and b[0] - marxe <= a[2] and a[1] - marxe <= b[3] and b[1] - marxe <= a[3]:
                    actual = _Trazo(
                        (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])),
                        max(actual.azul, outro.azul),
                    )
                    pendentes.remove(outro)
                    mudou = True
        unidos.append(actual)
    return unidos


def _trazos_manuscritos(rgb: np.ndarray, ancho_maximo: float) -> list:
    """Compoñentes con forma de sinatura nunha imaxe RGB a `_DPI`, de non
    máis de `ancho_maximo` píxeles de ancho."""
    tinta = _sen_raias_rectas(_tinta(rgb))
    n, etiquetas, datos, _centros = cv2.connectedComponentsWithStats(
        cv2.dilate(tinta, np.ones((3, 3), np.uint8)), connectivity=8,
    )
    trazos = []
    for i in range(1, n):
        x, y, w, h = (int(v) for v in datos[i][:4])
        longo, curto = max(w, h) / _ESCALA, min(w, h) / _ESCALA
        if longo < _LADO_LONGO_MINIMO or curto < _LADO_CURTO_MINIMO:
            continue
        if h / _ESCALA > _ALTURA_MAXIMA or w > ancho_maximo:
            continue
        propia = ((etiquetas[y:y + h, x:x + w] == i) & (tinta[y:y + h, x:x + w] > 0)).astype(np.uint8)
        area = int(propia.sum())
        if not area or area > _RECHEO_MAXIMO * w * h:
            continue
        contornos, _xerarquia = cv2.findContours(
            np.pad(propia, 1), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE,
        )
        contorno = sum(cv2.arcLength(c, True) for c in contornos)
        if not contorno:
            continue
        groso = 2 * area / contorno
        if (groso > _GROSO_MAXIMO * _ESCALA or max(w, h) < _TAMANO_ENTRE_GROSO_MINIMO * groso
                or contorno < _REVIRADO_MINIMO * (w + h)):
            continue
        cores = rgb[y:y + h, x:x + w][propia > 0].astype(int)
        azul = float(((cores[:, 2] - cores[:, 0] > 40) & (cores[:, 2] - cores[:, 1] > 15)).mean())
        trazos.append(_Trazo((x, y, x + w, y + h), azul))
    return _unir(trazos)


def _hai_pista(rect: "fitz.Rect", pistas: list) -> bool:
    arredor = rect + (-_CERCA_HORIZONTAL, -_CERCA_VERTICAL, _CERCA_HORIZONTAL, _CERCA_VERTICAL)
    return any(arredor.intersects(pista) for pista in pistas)


def e_palabra_de_sinatura(texto: str) -> bool:
    return bool(_PALABRA_DE_SINATURA_RE.match(texto))


def _rgb_de_pixmap(pix: "fitz.Pixmap") -> np.ndarray:
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]


def _imaxe_sobre_branco(documento: "fitz.Document", xref: int) -> np.ndarray | None:
    """A imaxe `xref` tal e como se ve sobre papel branco (coa súa
    transparencia aplicada), ou `None` se non se pode ler."""
    try:
        pix = fitz.Pixmap(documento, xref)
        if pix.width * pix.height > _PIXELES_MAXIMOS:
            return None
        if pix.colorspace is None:  # máscara: pinta onde hai tinta
            return None
        if pix.colorspace.n != 3 or pix.alpha:
            pix = fitz.Pixmap(fitz.csRGB, pix)
            if pix.alpha:
                pix = fitz.Pixmap(pix, 0)
        rgb = _rgb_de_pixmap(pix).copy()
        tipo, valor = documento.xref_get_key(xref, "SMask")
        if tipo == "xref":
            mascara = fitz.Pixmap(documento, int(valor.split()[0]))
            alfa = np.frombuffer(mascara.samples, dtype=np.uint8).reshape(mascara.height, mascara.width, mascara.n)
            alfa = cv2.resize(alfa[:, :, 0], (rgb.shape[1], rgb.shape[0])).astype(np.float32)[:, :, None] / 255
            rgb = (rgb * alfa + 255 * (1 - alfa)).astype(np.uint8)
        return rgb
    except Exception:  # noqa: BLE001 -- unha imaxe rota non debe parar o documento
        return None


def _fraccion_da_sinatura(rgb: np.ndarray, trazos: list) -> float:
    """Que parte da tinta da imaxe cae dentro das caixas das sinaturas."""
    tinta = _sen_raias_rectas(_tinta(rgb))
    dentro = np.zeros_like(tinta)
    for trazo in trazos:
        x0, y0, x1, y1 = trazo.caixa
        dentro[y0:y1, x0:x1] = 1
    return float((tinta & dentro).sum()) / max(1, int(tinta.sum()))


def _sinaturas_en_imaxes(pagina: "fitz.Page", imaxes: list, pistas: list) -> list:
    atopadas = []
    for info in imaxes:
        xref, rect = info["xref"], fitz.Rect(info["bbox"])
        # A matriz leva o cadrado unidade da imaxe á páxina (con xiros).
        matriz = fitz.Matrix(info["transform"])
        ancho = int((matriz.a ** 2 + matriz.b ** 2) ** 0.5 * _ESCALA)
        alto = int((matriz.c ** 2 + matriz.d ** 2) ** 0.5 * _ESCALA)
        if not xref or min(ancho, alto) < _LADO_CURTO_MINIMO * _ESCALA:
            continue
        rgb = _imaxe_sobre_branco(pagina.parent, xref)
        if rgb is None:
            continue
        rgb = cv2.resize(rgb, (ancho, alto), interpolation=cv2.INTER_AREA)  # á escala á que se ve
        claro = float((rgb.min(axis=2) > 200).mean())
        if claro < _IMAXE_BRANCO_MINIMO or float(_tinta(rgb).mean()) > _IMAXE_TINTA_MAXIMA:
            continue
        trazos = _trazos_manuscritos(rgb, _ANCHO_MAXIMO * pagina.rect.width * _ESCALA)
        if not trazos or not (any(t.azul >= _AZUL_MINIMO for t in trazos) or _hai_pista(rect, pistas)):
            continue
        if _fraccion_da_sinatura(rgb, trazos) >= _IMAXE_TINTA_DA_SINATURA:
            atopadas.append(Sinatura(tuple(rect), "imaxe", xref))
            continue
        for trazo in trazos:
            x0, y0, x1, y1 = trazo.caixa
            zona = fitz.Rect(x0 / ancho, y0 / alto, x1 / ancho, y1 / alto) * matriz
            zona = zona.normalize() + (-_MARXE_RECT, -_MARXE_RECT, _MARXE_RECT, _MARXE_RECT)
            atopadas.append(Sinatura(tuple(zona), "escaneo"))
    return atopadas


def detectar(pagina: "fitz.Page", pistas: list, texto_nativo: list) -> list:
    """As sinaturas manuscritas de `pagina`. `pistas` e `texto_nativo` son
    rectángulos en coordenadas SEN rotar: o primeiro, as palabras de sinatura
    e os nomes de persoa que se tapan; o segundo, as palabras de texto
    nativo (o que é texto de verdade non é unha sinatura)."""
    rotacion = pagina.rotation
    pagina.set_rotation(0)  # render nas mesmas coordenadas ca os rectángulos
    try:
        area = abs(pagina.rect.width * pagina.rect.height)
        imaxes = pagina.get_image_info(xrefs=True)
        escaneo = any(abs(fitz.Rect(i["bbox"]).get_area()) >= _IMAXE_PAXINA * area for i in imaxes)
        pequenas = [i for i in imaxes if abs(fitz.Rect(i["bbox"]).get_area()) < _IMAXE_PAXINA * area]
        atopadas = _sinaturas_en_imaxes(pagina, pequenas, pistas)

        # Sen escaneo nin debuxos non hai onde estar o resto.
        debuxos = [] if escaneo else [fitz.Rect(d["rect"]) for d in pagina.get_drawings()]
        if not escaneo and (not debuxos or not pistas):
            return atopadas
        pix = pagina.get_pixmap(dpi=_DPI, colorspace=fitz.csRGB, alpha=False)
        orixe = pagina.rect.tl
        for trazo in _trazos_manuscritos(_rgb_de_pixmap(pix), _ANCHO_MAXIMO * pix.width):
            rect = fitz.Rect(*(v / _ESCALA for v in trazo.caixa)) + (orixe.x, orixe.y, orixe.x, orixe.y)
            if any(rect.intersects(fitz.Rect(i["bbox"])) for i in pequenas):
                continue  # as imaxes pequenas xa se miraron
            if not ((escaneo and trazo.azul >= _AZUL_MINIMO) or _hai_pista(rect, pistas)):
                continue
            cuberto = sum(abs((rect & fitz.Rect(p)).get_area()) for p in texto_nativo if rect.intersects(p))
            if not escaneo and (cuberto > 0.4 * rect.get_area() or not any(rect.intersects(d) for d in debuxos)):
                continue
            rect = (rect + (-_MARXE_RECT, -_MARXE_RECT, _MARXE_RECT, _MARXE_RECT)) & pagina.rect
            atopadas.append(Sinatura(tuple(rect), "escaneo" if escaneo else "trazos"))
        return atopadas
    finally:
        pagina.set_rotation(rotacion)


def _baleirar_imaxe(pagina: "fitz.Page", xref: int) -> None:
    """Troca a imaxe enteira por unha baleira: o texto e os debuxos que lle
    pasen por riba consérvanse. Se era opaca, o oco queda BRANCO coma o seu
    fondo (unha transparente píntase en negro cando a páxina a mestura en
    modo «multiplicar», caso real dun selo de sinatura)."""
    documento = pagina.parent
    transparente = any(documento.xref_get_key(xref, chave)[0] != "null" for chave in ("SMask", "Mask"))
    if transparente:
        pagina.delete_image(xref)
        return
    branco = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 1, 1), False)
    branco.clear_with(255)
    pagina.replace_image(xref, pixmap=branco)


def retirar(pagina: "fitz.Page", sinaturas: list) -> None:
    """Quita do ficheiro o contido de cada sinatura (non o tapa só)."""
    for sinatura in sinaturas:
        if sinatura.tipo == "imaxe":
            _baleirar_imaxe(pagina, sinatura.xref)
    rects = [fitz.Rect(s.rect) for s in sinaturas if s.tipo == "escaneo"]
    for rect in rects:
        pagina.add_redact_annot(rect, fill=(1, 1, 1))
    if rects:
        pagina.apply_redactions(graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED)

    vectoriais = [fitz.Rect(s.rect) for s in sinaturas if s.tipo == "trazos"]
    if not vectoriais:
        return
    marxe = (-_MARXE_TRAZO, -_MARXE_TRAZO, _MARXE_TRAZO, _MARXE_TRAZO)
    debuxos = [fitz.Rect(d["rect"]) for d in pagina.get_drawings()]
    for rect in vectoriais:
        # Só os trazos que caben na sinatura: un fondo ou un marco que a
        # toque non se perde. O texto e as imaxes non se tocan.
        total = fitz.Rect(rect)
        for debuxo in debuxos:
            if rect.intersects(debuxo) and (rect + marxe).contains(debuxo):
                total |= debuxo
        pagina.add_redact_annot(total + marxe, fill=False)
    pagina.apply_redactions(
        graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
        images=fitz.PDF_REDACT_IMAGE_NONE, text=fitz.PDF_REDACT_TEXT_NONE,
    )
