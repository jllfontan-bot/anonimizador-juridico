"""Columnas de dato persoal en .csv e lectura de capturas de pantalla (datos
inventados)."""

import io
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pytesseract  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from anonimizador import copia_md, ner, ocr_captura, pipeline  # noqa: E402
from anonimizador.taboas_pdf import celas_de_texto_delimitado  # noqa: E402

CSV = (
    "COD,NUMEROIDENTIFICADOR,APELIDO1,APELIDO2,NOME,CENTRO,OBS\n"
    '1,X000111,Pereiro,Souto,Brais,CIFP de Proba,"OK, borrar notas"\n'
    "2,00000000T,Lamas,,Uxía,CIFP de Proba,\n"
)


def _valores(texto, celas):
    return [texto[a:b] for c in celas for a, b in c.pezas]


class TestCsv(unittest.TestCase):
    def test_columnas_de_persoa_e_documento(self):
        self.assertEqual(
            _valores(CSV, celas_de_texto_delimitado(CSV)),
            ["X000111", "Pereiro", "Souto", "Brais", "00000000T", "Lamas", "Uxía"],
        )

    def test_punto_e_coma_e_comiñas(self):
        texto = '"APELIDOS";"NOME";"NOTA"\r\n"Pereiro Souto";"Brais";"5"\r\n'
        self.assertEqual(_valores(texto, celas_de_texto_delimitado(texto)), ["Pereiro Souto", "Brais"])

    def test_sen_cabeceira_persoal_non_hai_celas(self):
        for texto in ("Nome,Prezo,Unidades\nParafuso,2,3\n",
                      "O demandante, veciño de Lugo, de profesión, comparece.\n"):
            self.assertEqual(celas_de_texto_delimitado(texto), [])

    def test_ningún_apelido_nin_identificador_á_vista(self):
        entidades, _ = ner.detectar(CSV)
        tapado = {i for e in entidades for i in range(e.inicio, e.fin)}
        for dato in ("X000111", "Pereiro", "Souto", "Brais", "Lamas", "Uxía"):
            inicio = CSV.index(dato)
            self.assertTrue(set(range(inicio, inicio + len(dato))) <= tapado, dato)


class TestCapturas(unittest.TestCase):
    def test_celas_pola_forma_do_anaco(self):
        texto = ("Pereiro Souto, Brais\nAlumno/a [Lamas Rey, Uxía\n| DNI/Pas. [000000000\n"
                 "CONSELLERÍA DE EDUCACIÓN,\nMódulos 2 ano - Módulos optativos")
        self.assertEqual(_valores(texto, ocr_captura.celas(texto)),
                         ["Pereiro Souto, Brais", "Lamas Rey, Uxía", "000000000"])

    def test_columnas_veciñas_non_se_xuntan_nin_se_entrelazan(self):
        def palabra(x, y, texto):
            return (90, x, y, x + 8 * len(texto), y + 10, texto)

        anacos = ocr_captura._anacos([
            palabra(5, 100, "Rey"), palabra(36, 100, "Lamas,"), palabra(95, 100, "Brais"),
            palabra(300, 106, "Itinerario"),
        ])
        self.assertEqual([" ".join(p[5] for p in a) for a in anacos],
                         ["Rey Lamas, Brais", "Itinerario"])

    def test_celas_dunha_fila_en_orde_aínda_que_non_midan_igual(self):
        def palabra(x, y0, y1, texto):
            return (90, x, y0, x + 8 * len(texto), y1, texto)

        anacos = ocr_captura._anacos([
            palabra(300, 99, 108, "Informática"), palabra(5, 101, 113, "Rey,"), palabra(150, 100, 110, "00000000T"),
            palabra(5, 130, 140, "Souto"), palabra(500, 100, 110, "|"),
        ])
        self.assertEqual([a[0][5] for a in anacos], ["Rey,", "00000000T", "Informática", "|", "Souto"])

    def test_no_md_cada_fila_da_captura_vai_nunha_liña(self):
        texto = "Pereiro Souto, Brais\n00000000T\nLamas Rey, Uxía"
        caixas = [((0, 0, 50, 10), 0, 20), ((80, 0, 120, 10), 21, 30), ((0, 20, 50, 30), 31, 46)]
        info = SimpleNamespace(texto=texto, palabras=[
            SimpleNamespace(inicio=a, fin=b, rect=r, captura=True) for r, a, b in caixas])
        self.assertEqual(copia_md._xuntar_filas_de_captura(info, texto, None),
                         "Pereiro Souto, Brais 00000000T\nLamas Rey, Uxía")
        locais = [(0, 20, "PERSOA_000001"), (21, 30, "[DNI_NIE]")]
        self.assertEqual(
            copia_md._xuntar_filas_de_captura(info, "PERSOA_000001\n[DNI_NIE]\nLamas Rey, Uxía", locais),
            "PERSOA_000001 [DNI_NIE]\nLamas Rey, Uxía")

    def test_so_as_imaxes_dixitais_van_pola_lectura_reforzada(self):
        ruido = np.random.default_rng(1).integers(200, 256, (300, 400, 3), np.uint8)
        self.assertFalse(ocr_captura._e_dixital(ruido))
        self.assertTrue(ocr_captura._e_dixital(np.full((300, 400, 3), 255, np.uint8)))

    def test_coma_lida_coma_punto(self):
        anaco = [(90, 0, 0, 1, 1, "Pereiro."), (90, 2, 0, 3, 1, "Brais")]
        self.assertEqual([p[5] for p in ocr_captura._coma_lida_coma_punto(anaco)], ["Pereiro,", "Brais"])

    def test_i_maiuscula_lida_coma_ele_tras_a_coma(self):
        anaco = [(90, 0, 0, 1, 1, "Vidal,"), (90, 2, 0, 3, 1, "lago")]
        self.assertEqual([p[5] for p in ocr_captura._coma_lida_coma_punto(anaco)], ["Vidal,", "Iago"])
        for outro in (["Vidal,", "luns"], ["O", "lago"]):
            anaco = [(90, n, 0, n + 1, 1, palabra) for n, palabra in enumerate(outro)]
            self.assertEqual([p[5] for p in ocr_captura._coma_lida_coma_punto(anaco)], outro)

    def test_nome_sen_coma_e_columna_baixo_titulo(self):
        texto = "Brais Pereiro Souto\nApelidos\nLamas\nIES San Clemente"
        caixas = []
        for y, liña in zip((0, 100, 112, 400), re.finditer(r"[^\n]+", texto)):
            caixas.append((liña.start(), liña.end(), (0, y, 80, y + 10)))
        self.assertEqual(_valores(texto, ocr_captura.celas(texto, caixas)), ["Brais Pereiro Souto", "Lamas"])


class TestCabeceiraSobreCor(unittest.TestCase):
    def test_a_cabeceira_en_branco_lese_e_non_se_tapa(self):
        fonte, negra = ImageFont.load_default(14), ImageFont.load_default(14)
        imaxe = Image.new("RGB", (760, 170), "white")
        d = ImageDraw.Draw(imaxe)
        d.rectangle((20, 20, 740, 52), fill=(30, 100, 60))
        filas = (("Apelidos, Nome", "DNI", "Ciclo"), ("Pereiro Souto, Brais", "00000000T", "Sanidade"),
                 ("Lamas Rey, Uxía", "00000001R", "Informática"))
        for i, fila in enumerate(filas):
            for x, valor in zip((30, 330, 500), fila):
                d.text((x, 28 + 36 * i), valor, font=negra if i else fonte, fill="black" if i else "white")
            d.line((20, 52 + 36 * i, 740, 52 + 36 * i), fill=(170, 170, 170))
        for x in (20, 320, 490, 740):
            d.line((x, 20, x, 124), fill=(170, 170, 170))
        anacos = ocr_captura.ler(np.array(imaxe))
        lido = [" ".join(p[5] for p in a) for a in anacos]
        self.assertEqual(lido[:3], ["Apelidos, Nome", "DNI", "Ciclo"])

    def test_fondos_en_claro_só_toca_as_manchas_escuras(self):
        gris = np.full((200, 400), 255, np.uint8)
        gris[100:102, 20:300] = 0  # unha liña fina: queda igual
        self.assertIsNone(ocr_captura._fondos_en_claro(gris))
        gris[20:60, 20:380] = 75
        gris[35:37, 100:130] = 255  # un trazo branco dentro da barra
        claro = ocr_captura._fondos_en_claro(gris)
        self.assertEqual((int(claro[30, 50]), int(claro[35, 110]), int(claro[100, 50]), int(claro[150, 50])),
                         (180, 0, 0, 255))


class TestImaxesIncrustadas(unittest.TestCase):
    def test_nome_nunha_imaxe_dun_docx(self):
        import docx

        imaxe = Image.new("RGB", (700, 120), "white")
        ImageDraw.Draw(imaxe).text(
            (20, 40), "DNI 00000000T de Brais Pereiro Souto", fill="black", font=ImageFont.load_default(26))
        datos = io.BytesIO()
        imaxe.save(datos, "PNG")
        documento = docx.Document()
        documento.add_picture(io.BytesIO(datos.getvalue()))
        pipeline._redactar_imaxes_docx(documento, {})
        novos = [p.blob for p in documento.part.package.iter_parts() if p.content_type == "image/png"]
        self.assertEqual(len(novos), 1)
        self.assertNotEqual(novos[0], datos.getvalue())
        with Image.open(io.BytesIO(novos[0])) as saida:
            self.assertEqual(saida.size, (700, 120))
            self.assertNotIn("00000000", pytesseract.image_to_string(saida))

    def test_o_mesmo_nome_en_calquera_orde(self):
        self.assertEqual(pipeline._clave_de_mencion("Pereiro Souto, Brais"),
                         pipeline._clave_de_mencion("Brais Pereiro Souto"))


class TestTablasSenCabeceirasCoñecidas(unittest.TestCase):
    def _celas(self, texto):
        return _valores(texto, celas_de_texto_delimitado(texto))

    def test_outros_titulos(self):
        texto = "Apelidos do alumno;DNI do alumno;Centro\nPereiro Souto;00000000T;CPR Santiago Apóstol\n"
        self.assertEqual(self._celas(texto), ["Pereiro Souto", "00000000T"])

    def test_titulos_que_non_din_nada(self):
        texto = "c1,c2,c3,c4\n1000,X000111,Pereiro,Brais\n1001,00000000T,Souto,Uxía\n"
        self.assertEqual(self._celas(texto), ["X000111", "Pereiro", "Brais", "00000000T", "Souto", "Uxía"])

    def test_sen_cabeceira(self):
        texto = "1000\tBrais Pereiro Souto\n1001\tUxía Lamas Rey\n"
        self.assertEqual(self._celas(texto), ["Brais Pereiro Souto", "Uxía Lamas Rey"])

    def test_concellos_non_son_persoas(self):
        self.assertEqual(self._celas("Concello,Habitantes,Superficie\nLugo,98000,300\nVigo,290000,109\n"), [])


if __name__ == "__main__":
    unittest.main()
