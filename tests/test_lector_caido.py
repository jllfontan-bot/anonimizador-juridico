"""Que pasa cando o lector de imaxes (Tesseract) cae.

Úsase un `tesseract` falso, posto diante no PATH, que morre (cun sinal; en
Windows, co código dunha caída real) as veces que se lle pide e, despois,
chama ao de verdade. O importante: un
ficheiro cunha imaxe sen ler NUNCA sae coma se estivese ben."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import docx
import pytesseract
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import diagnostico, lector_imaxes, pdf, pipeline, web
from anonimizador.lector_imaxes import OcrFallido, Vixia
from anonimizador.registry import RexistroCorrespondencias

_TESSERACT = shutil.which("tesseract")
_NOME = "Manuel Ferrándiz Salcedo"
_SEMPRE = 10_000

# Cae mentres `quedan` sexa maior ca 0; `caer_en` limita as chamadas que caen.
_FALSO = """#!/bin/sh
case "$*" in
  *--version*) exec "{real}" "$@" ;;
  *--list-langs*) [ -e "{dir}/caer_en_idiomas" ] || exec "{real}" "$@" ;;
esac
n=$(cat "{dir}/quedan")
if [ "$n" -gt 0 ]; then
  echo $((n - 1)) > "{dir}/quedan"
  echo x >> "{dir}/caidas"
  kill -SEGV $$
fi
exec "{real}" "$@"
"""

# O mesmo para Windows, onde non hai `sh` nin sinais: sae con 0xC00000FD, unha das caídas vistas alí.
_FALSO_WINDOWS = """@echo off
if "%~1"=="--version" goto real
if "%~1"=="--list-langs" if not exist "%~dp0caer_en_idiomas" goto real
set /p n=<"%~dp0quedan"
if %n% GTR 0 goto caer
:real
"{real}" %*
exit %errorlevel%
:caer
set /a n-=1
>"%~dp0quedan" echo %n%
>>"%~dp0caidas" echo x
exit -1073741571
"""
_WINDOWS = os.name == "nt"
_CAIDA = "OCR-C00000FD" if _WINDOWS else "OCR-SIG11"


def _imaxe(texto: str = f"Comparece {_NOME}, con DNI 30014811-Z") -> bytes:
    imaxe = Image.new("RGB", (1500, 220), "white")
    letra = ImageFont.load_default(size=44)
    ImageDraw.Draw(imaxe).text((40, 80), texto, fill="black", font=letra)
    datos = io.BytesIO()
    imaxe.save(datos, "PNG")
    return datos.getvalue()


@unittest.skipIf(_TESSERACT is None, "precisa Tesseract")
class _ConLectorFalso(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.falso = self.dir / "falso"
        self.falso.mkdir()
        guion = self.falso / ("tesseract.cmd" if _WINDOWS else "tesseract")
        if _WINDOWS:
            guion.write_text(_FALSO_WINDOWS.format(real=_TESSERACT), encoding="oem")
        else:
            guion.write_text(_FALSO.format(real=_TESSERACT, dir=self.falso))
            guion.chmod(0o755)
        self.caer(0)
        self.entrada = self.dir / "entrada"
        self.entrada.mkdir()
        self.saida = self.dir / "saida"
        self.rexistro_dir = str(self.dir / "rexistro")
        for parche in (
            mock.patch.dict(os.environ, {"PATH": f"{self.falso}{os.pathsep}{os.environ['PATH']}"}),
            # Windows só busca .exe no PATH: ao .cmd hai que chamalo pola súa ruta.
            mock.patch.object(pytesseract.pytesseract, "tesseract_cmd", str(guion) if _WINDOWS else "tesseract"),
            mock.patch.object(lector_imaxes, "_PAUSA", 0),
        ):
            parche.start()
            self.addCleanup(parche.stop)
        pdf._idiomas_instalados.cache_clear()
        self.addCleanup(pdf._idiomas_instalados.cache_clear)
        self.log = io.StringIO()
        redirixido = contextlib.redirect_stderr(self.log)
        redirixido.__enter__()
        self.addCleanup(redirixido.__exit__, None, None, None)

    def caer(self, veces: int) -> None:
        (self.falso / "quedan").write_text(str(veces))
        (self.falso / "caidas").write_text("")

    def caidas(self) -> int:
        return len((self.falso / "caidas").read_text().split())

    def rexistro(self):
        return RexistroCorrespondencias(self.rexistro_dir)

    def docx_con_imaxe(self, nome: str = "escrito.docx") -> Path:
        documento = docx.Document()
        documento.add_paragraph("Achégase a captura.")
        documento.add_picture(io.BytesIO(_imaxe()))
        ruta = self.entrada / nome
        documento.save(ruta)
        return ruta

    def lote(self, modo: str = "automatico") -> dict:
        traballo, erro = web._preparar_traballo(
            str(self.entrada), self.rexistro_dir, str(self.saida), modo)
        self.assertIsNone(erro)
        web._executar_traballo(traballo)
        web.TRABALLOS[traballo["id"]] = traballo
        self.addCleanup(web.TRABALLOS.pop, traballo["id"], None)
        return traballo

    def paxina(self, traballo: dict) -> str:
        return web.app.test_client().get(f"/traballo/{traballo['id']}/resultado").get_data(as_text=True)

    def saidas(self) -> list:
        return sorted(p.name for p in self.saida.rglob("*") if p.is_file()) if self.saida.exists() else []


class TestReintento(_ConLectorFalso):
    def test_unha_caida_solta_non_se_nota(self):
        (self.entrada / "a.png").write_bytes(_imaxe())
        texto_ben, _ = pipeline.cargar_documento_estruturado(str(self.entrada / "a.png"))
        self.assertIn("Salcedo", texto_ben)
        self.caer(1)
        texto, _ = pipeline.cargar_documento_estruturado(str(self.entrada / "a.png"))
        self.assertEqual(self.caidas(), 1)
        self.assertEqual(texto, texto_ben)

    def test_duas_caidas_rexeitan_o_ficheiro(self):
        (self.entrada / "a.png").write_bytes(_imaxe())
        self.caer(_SEMPRE)
        with self.assertRaises(OcrFallido) as contexto:
            pipeline.cargar_documento_estruturado(str(self.entrada / "a.png"))
        self.assertEqual(self.caidas(), 2)
        self.assertEqual(contexto.exception.codigo, _CAIDA)
        self.assertIn(_CAIDA, str(contexto.exception))

    def test_se_cae_ao_pedir_os_idiomas_non_segue_en_ingles(self):
        (self.entrada / "a.png").write_bytes(_imaxe())
        (self.falso / "caer_en_idiomas").write_text("")
        self.caer(2)  # só caen a lista de idiomas e o seu reintento
        with self.assertRaises(OcrFallido):
            pipeline.cargar_documento_estruturado(str(self.entrada / "a.png"))

    def test_o_log_leva_codigo_tamano_e_modo_pero_non_rutas(self):
        (self.entrada / "Manuel Ferrandiz.png").write_bytes(_imaxe())
        self.caer(_SEMPRE)
        self.lote()
        self.assertRegex(self.log.getvalue(), _CAIDA + r", intento 2 de 2: \d+x\d+; --oem 1 --psm \d+; ")
        self.assertNotIn("Ferrandiz", self.log.getvalue())
        self.assertNotIn(tempfile.gettempdir(), self.log.getvalue().replace(str(self.dir), ""))


class TestSenSaidaAMedias(_ConLectorFalso):
    def test_un_word_cunha_imaxe_sen_ler_non_se_garda(self):
        self.docx_con_imaxe()
        self.caer(_SEMPRE)
        traballo = self.lote()
        self.assertEqual(self.saidas(), [])
        self.assertEqual(len(traballo["erros"]), 1)
        self.assertEqual(traballo["estado"], "rematado")

    def test_confirmar_unha_revision_co_lector_caido(self):
        self.docx_con_imaxe()
        traballo = self.lote("revisar")
        sid = traballo["sids"][0]
        cliente = web.app.test_client()
        datos = {"rexistro_dir": self.rexistro_dir}
        self.caer(_SEMPRE)
        paxina = cliente.post(f"/revisar/{sid}/confirmar", data=datos).get_data(as_text=True)
        self.assertIn(_CAIDA, paxina)
        self.assertIn("segue pendente", paxina)
        self.assertIn(sid, paxina)  # na lista de pendentes
        self.assertEqual(self.saidas(), [])
        # Cando o lector volve funcionar, confírmase sen perder nada.
        self.caer(0)
        cliente.post(f"/revisar/{sid}/confirmar", data=datos)
        [saida] = [p for p in self.saida.rglob("*.docx")]
        [imaxe] = [p.blob for p in docx.Document(str(saida)).part.package.iter_parts()
                   if p.content_type.startswith("image/")]
        (self.dir / "lida.png").write_bytes(imaxe)
        texto, _ = pipeline.cargar_documento_estruturado(str(self.dir / "lida.png"))
        self.assertIn("Comparece", texto)
        self.assertNotIn("Salcedo", texto)
        self.assertNotIn("30014811", texto)


    def test_se_cae_despois_de_gardar_a_saida_vale(self):
        (self.entrada / "a.txt").write_text("Comparece.", encoding="utf-8")
        informe = {"persoas": [], "riscos_mosaico": [], "risco_residual": [{"confianza": "alta"}]}
        with mock.patch.object(web, "anonimizar_e_gardar_detallado", return_value=("x", informe, [])), \
             mock.patch.object(web, "_recargar_contexto", side_effect=OcrFallido("OCR-1")):
            resultado = web._procesar_automatico(str(self.entrada / "a.txt"), str(self.saida), self.rexistro())
        sid = resultado["sid_revision"]
        self.assertNotIn(sid, web.SESIONS)
        self.assertIsNotNone(web._obter_sesion(sid, self.rexistro_dir))
        web.SESIONS.pop(sid)


class TestParadaDoLote(_ConLectorFalso):
    def test_para_tras_tres_ficheiros_seguidos(self):
        for i in range(6):
            (self.entrada / f"{i} Ferrandiz.png").write_bytes(_imaxe())
        self.caer(_SEMPRE)
        for modo in ("automatico", "revisar"):
            with self.subTest(modo=modo):
                self.caer(_SEMPRE)
                traballo = self.lote(modo)
                self.assertEqual((traballo["estado"], traballo["feitos"]), ("parado", 3))
                self.assertEqual(self.caidas(), 6)
                paxina = self.paxina(traballo)
                self.assertIn("en 3 documentos seguidos", paxina)
                self.assertIn("Copiar informe", paxina)
                informe = web._informe_erro(traballo["fallos"])
                self.assertIn(informe.splitlines()[-1].split(" [")[0], paxina)
                self.assertNotIn("Ferrandiz", informe)
                self.assertNotIn(str(self.dir), informe)
                self.assertEqual(self.saidas(), [])

    def test_o_que_xa_estaba_feito_queda(self):
        (self.entrada / "0.txt").write_text(f"Comparece {_NOME}.", encoding="utf-8")
        for i in range(1, 6):
            (self.entrada / f"{i}.png").write_bytes(_imaxe())
        self.caer(_SEMPRE)
        traballo = self.lote()
        self.assertEqual((traballo["estado"], traballo["feitos"]), ("parado", 4))
        self.assertEqual(len(self.saidas()), 1)

    def test_nun_zip_o_que_non_se_le_queda_fora(self):
        with zipfile.ZipFile(self.entrada / "a.zip", "w") as z:
            z.writestr("a.png", _imaxe())
            z.writestr("b.png", _imaxe())
        self.caer(2)  # só cae na primeira imaxe
        preparado = pipeline.preparar_zip(str(self.entrada / "a.zip"), self.rexistro())
        self.addCleanup(preparado.limpar)
        self.assertEqual(preparado.omisions, [("a.png", "ocr_fallou")])
        self.assertEqual([n for n, *_ in preparado.entradas], ["b.png"])

    def test_un_zip_enteiro_co_lector_caido_non_se_crea(self):
        with zipfile.ZipFile(self.entrada / "a.zip", "w") as z:
            for i in range(5):
                z.writestr(f"{i}.png", _imaxe())
        (self.entrada / "b.png").write_bytes(_imaxe())
        self.caer(_SEMPRE)
        traballo = self.lote()
        self.assertEqual((traballo["estado"], traballo["feitos"]), ("parado", 1))
        self.assertEqual(self.caidas(), 6)
        self.assertEqual(self.saidas(), [])
        self.assertIn("non se creou o .zip", self.paxina(traballo))


class TestVixia(unittest.TestCase):
    def _ficheiro(self, vixia, erro=None, lecturas=0):
        with contextlib.suppress(OcrFallido, ValueError), vixia.ficheiro():
            for _ in range(lecturas):
                lector_imaxes._ler(lambda: "", "")
            if erro is not None:
                raise erro

    def test_so_volve_a_cero_se_o_lector_leu(self):
        vixia = Vixia()
        self._ficheiro(vixia, OcrFallido("OCR-1"))
        self._ficheiro(vixia, OcrFallido("OCR-1"), lecturas=2)
        self._ficheiro(vixia)  # un .txt: non di nada do lector
        self._ficheiro(vixia, ValueError())
        self.assertEqual(vixia.seguidas, 2)
        self._ficheiro(vixia, lecturas=1)
        self.assertEqual(vixia.seguidas, 0)

    def test_tardar_de_mais_non_se_repite_nin_conta_coma_caida(self):
        chamadas = []

        def lento():
            chamadas.append(1)
            raise RuntimeError("Tesseract process timeout")

        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(OcrFallido) as contexto:
            lector_imaxes._ler(lento, "10x10")
        self.assertEqual(len(chamadas), 1)
        vixia = Vixia()
        self._ficheiro(vixia, contexto.exception)
        self.assertEqual(vixia.seguidas, 0)


class TestInforme(unittest.TestCase):
    def test_codigos_de_windows(self):
        with mock.patch.object(lector_imaxes.sys, "platform", "win32"):
            self.assertEqual(lector_imaxes._codigo_de_saida(0xC00000FD), "OCR-C00000FD")
            self.assertEqual(lector_imaxes._codigo_de_saida(-1073740791), "OCR-C0000409")
            self.assertEqual(lector_imaxes._codigo_de_saida(1), "OCR-1")

    def test_non_leva_a_mensaxe_nin_a_ruta(self):
        try:
            open(f"/non/existe/{_NOME}.pdf")
        except OSError as e:
            texto = web._informe_erro([diagnostico.fallo(e)] * 2)
        self.assertIn("2 x FileNotFoundError [test_lector_caido.py:", texto)
        self.assertNotIn("Salcedo", texto)
        self.assertNotIn("/", texto.splitlines()[-1])

    def test_sen_fallos_non_hai_informe(self):
        self.assertIsNone(web._informe_erro([]))


class TestRexistroDePeches(unittest.TestCase):
    def test_un_fallo_de_segmento_deixa_rastro(self):
        with tempfile.TemporaryDirectory() as d:
            codigo = ("import sys, faulthandler; from pathlib import Path; from anonimizador import desktop; "
                      "f = desktop._rexistrar_peches(Path(sys.argv[1]) / 'anonimizador.log'); faulthandler._sigsegv()")
            entorno = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
            resultado = subprocess.run([sys.executable, "-c", codigo, d], env=entorno, capture_output=True)
            self.assertNotEqual(resultado.returncode, 0)
            texto = (Path(d) / "anonimizador-peches.log").read_text(encoding="utf-8")
        self.assertIn("--- arranque", texto)
        self.assertIn("most recent call first", texto)


if __name__ == "__main__":
    unittest.main()
