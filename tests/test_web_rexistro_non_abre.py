"""Un rexistro que non se pode abrir (formato máis novo, clave que non está
no chaveiro, servizo descoñecido) amosa a súa mensaxe traducida en todas as
pantallas, nunca un erro 500, e os ficheiros do rexistro quedan intactos.

Datos inventados; ningunha proba toca o chaveiro do sistema nin `Documentos`."""
import html
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import registry, web
from anonimizador.registry import FORMATO_REXISTRO, RexistroCorrespondencias
from anonimizador.resolution import Grupo

_CONTRASINAL = "contrasinal-de-proba-1234"
_AVISOS = {
    "gl": (
        "este rexistro gardouno unha versión máis nova do programa (formato 2); para non estragalo, "
        "esta versión non o abre: actualiza o programa"
    ),
    "es": (
        "este registro lo guardó una versión más nueva del programa (formato 2); para no estropearlo, "
        "esta versión no lo abre: actualiza el programa"
    ),
}


class _Base(unittest.TestCase):
    def setUp(self):
        web.SESIONS.clear()
        self.addCleanup(web.SESIONS.clear)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.rexistro = self.dir / "rexistro"
        self.client = web.app.test_client()
        r = RexistroCorrespondencias(self.rexistro)
        r.resolver_ou_crear(Grupo(representante="Xoán Inventado Pereira", dni="00000001R"))
        r.definir_contrasinal_reversion(_CONTRASINAL)

    def foto(self) -> dict:
        return {f.name: f.read_bytes() for f in self.rexistro.iterdir() if f.suffix != ".lock"}

    def subir_formato(self):
        fernet = Fernet((self.rexistro / "clave.key").read_bytes().strip())
        ficheiro = self.rexistro / "rexistro.enc"
        estado = json.loads(fernet.decrypt(ficheiro.read_bytes()))
        estado["formato"] = FORMATO_REXISTRO + 1
        ficheiro.write_bytes(fernet.encrypt(json.dumps(estado).encode("utf-8")))

    def peticions(self) -> dict:
        """Unha petición por cada pantalla que abre o rexistro."""
        ruta = self.dir / "doc.txt"
        ruta.write_text("Uxía Ficticia Souto, con DNI 00000002W, compareceu.", encoding="utf-8")
        r = str(self.rexistro)
        acceso = {"rexistro": r, "motivo": "proba", "contrasinal": _CONTRASINAL}
        return {
            "reverter": lambda: self.client.post(
                "/reverter", data={**acceso, "codigo": "PERSOA_000001"}),
            "listar": lambda: self.client.post(
                "/listar-correspondencias", data={**acceso, "confirmo": "1"}),
            "listar_pdf": lambda: self.client.post(
                "/listar-correspondencias/pdf", data={**acceso, "confirmo": "1", "aviso_pdf": "1"}),
            "contrasinal_get": lambda: self.client.get("/definir-contrasinal", query_string={"rexistro": r}),
            "contrasinal_post": lambda: self.client.post(
                "/definir-contrasinal",
                data={"rexistro": r, "actual": _CONTRASINAL, "nova": "outra-de-proba-1234",
                      "confirmacion": "outra-de-proba-1234"}),
            "procesar": lambda: self.client.post("/procesar", data={"ruta": str(ruta), "rexistro": r}),
            "revisar": lambda: self.client.get("/revisar/sesion-proba", query_string={"rexistro": r}),
            "confirmar_sen_memoria": lambda: self.client.post(
                "/revisar/sesion-proba/confirmar", data={"rexistro_dir": r}),
        }

    def comprobar(self, mensaxe: str):
        antes = self.foto()
        for nome, peticion in self.peticions().items():
            with self.subTest(pantalla=nome):
                resposta = peticion()
                self.assertEqual(resposta.status_code, 200)
                paxina = html.unescape(resposta.get_data(as_text=True))
                self.assertIn(mensaxe, paxina)
                self.assertNotIn("RuntimeError", paxina)
                self.assertEqual(self.foto(), antes)


class TestFormatoMaisNovo(_Base):
    def test_todas_as_pantallas_en_galego_e_castelan(self):
        self.subir_formato()
        for lingua, aviso in _AVISOS.items():
            with self.subTest(lingua=lingua), mock.patch.dict(os.environ, {"ANONIMIZADOR_IDIOMA": lingua}):
                self.comprobar(aviso)

    def test_definir_contrasinal_non_ofrece_o_formulario(self):
        self.subir_formato()
        paxina = self.client.get(
            "/definir-contrasinal", query_string={"rexistro": str(self.rexistro)}).get_data(as_text=True)
        self.assertNotIn('name="nova"', paxina)

    def test_confirmar_unha_sesion_aberta_non_escribe_nada(self):
        ruta = self.dir / "aberta.txt"
        ruta.write_text("Brais Imaxinario Lago, con DNI 00000003A, declarou.", encoding="utf-8")
        resposta = self.client.post("/procesar", data={"ruta": str(ruta), "rexistro": str(self.rexistro)})
        sid = resposta.headers["Location"].split("?")[0].rsplit("/", 1)[-1]
        self.assertIn(sid, web.SESIONS)
        self.subir_formato()
        antes = self.foto()
        ficheiros = sorted(self.dir.iterdir())

        resposta = self.client.post(f"/revisar/{sid}/confirmar", data={"rexistro_dir": str(self.rexistro)})

        self.assertEqual(resposta.status_code, 200)
        self.assertIn(_AVISOS["gl"], resposta.get_data(as_text=True))
        self.assertEqual(self.foto(), antes)
        self.assertEqual(sorted(self.dir.iterdir()), ficheiros)
        self.assertFalse(web.SESIONS[sid]["confirmado"])


class TestAvisoDoLote(_Base):
    """O lote (`/traballo`) procésase noutro fío: o aviso sae na súa páxina de
    resultado, tamén sen o nome técnico."""

    def _traballo(self) -> str:
        ruta = self.dir / "lote.txt"
        ruta.write_text("Uxía Ficticia Souto, con DNI 00000002W, compareceu.", encoding="utf-8")
        traballo, erro = web._preparar_traballo(str(ruta), str(self.rexistro), None, "automatico")
        self.assertIsNone(erro)
        web.TRABALLOS[traballo["id"]] = traballo
        self.addCleanup(web.TRABALLOS.pop, traballo["id"], None)
        return traballo["id"]

    def _resultado(self, jid: str) -> str:
        with mock.patch.object(web.traceback, "print_exc"):
            web._executar_traballo(web.TRABALLOS[jid])
        return html.unescape(self.client.get(f"/traballo/{jid}/resultado").get_data(as_text=True))

    def test_rexistro_mais_novo_en_galego_e_castelan(self):
        self.subir_formato()
        antes = self.foto()
        comezos = {"gl": "O traballo non se puido completar: ", "es": "El trabajo no se pudo completar: "}
        for lingua, aviso in _AVISOS.items():
            with self.subTest(lingua=lingua), mock.patch.dict(os.environ, {"ANONIMIZADOR_IDIOMA": lingua}):
                paxina = self._resultado(self._traballo())
                self.assertIn(comezos[lingua] + aviso, paxina)
                self.assertNotIn("RuntimeError", paxina)
                self.assertEqual(self.foto(), antes)

    def test_se_o_formato_sobe_a_metade_do_lote(self):
        jid = self._traballo()
        orixinal = web._procesar_automatico

        def subir_e_procesar(*args):
            self.subir_formato()
            return orixinal(*args)

        with mock.patch.object(web, "_procesar_automatico", side_effect=subir_e_procesar):
            paxina = self._resultado(jid)
        self.assertIn(_AVISOS["gl"], paxina)
        self.assertNotIn("RuntimeError", paxina)

    def test_un_fallo_alleo_conserva_o_nome_tecnico(self):
        jid = self._traballo()
        with mock.patch.object(web, "_procesar_automatico", side_effect=RuntimeError("fallo alleo")):
            self.assertIn("RuntimeError: fallo alleo", self._resultado(jid))


class TestClaveQueNonSeAbre(_Base):
    def _marcador(self, servizo: str):
        (self.rexistro / "clave.key").unlink()
        (self.rexistro / "clave.chaveiro").write_text(
            registry.texto_marcador_chaveiro("rexistro-inventado", servizo), encoding="utf-8")

    def test_clave_que_non_esta_no_chaveiro(self):
        self._marcador(sorted(registry.SERVIZOS_CHAVEIRO)[0])
        chaveiro = mock.Mock()
        chaveiro.get_password.return_value = None
        with mock.patch.object(registry, "keyring", chaveiro, create=True), \
                mock.patch.object(registry, "_KEYRING_DISPONIBLE", True), \
                mock.patch.dict(os.environ, {"ANONIMIZADOR_IDIOMA": "es"}):
            self.comprobar(
                "no se ha encontrado la clave en el llavero del sistema operativo para este registro "
                "(rexistro-inventado)")

    def test_servizo_do_chaveiro_descoñecido(self):
        self._marcador("servizo-inventado")
        with mock.patch.dict(os.environ, {"ANONIMIZADOR_IDIOMA": "es"}):
            self.comprobar(
                "este registro guarda su clave en un servicio del llavero que este programa no reconoce "
                "(servizo-inventado)")


class TestOutrosRuntimeError(_Base):
    def test_un_fallo_que_non_e_do_rexistro_non_se_disfraza(self):
        # PyMuPDF e outras librarías tamén lanzan RuntimeError.
        ruta = self.dir / "doc.txt"
        ruta.write_text("Texto inventado.", encoding="utf-8")
        with mock.patch.object(web, "_procesar_sincrono", side_effect=RuntimeError("fallo alleo")), \
                mock.patch.dict(web.app.config, {"PROPAGATE_EXCEPTIONS": False}), \
                self.assertLogs(web.app.logger, "ERROR"):
            resposta = self.client.post("/procesar", data={"ruta": str(ruta), "rexistro": str(self.rexistro)})
        self.assertEqual(resposta.status_code, 500)


if __name__ == "__main__":
    unittest.main()
