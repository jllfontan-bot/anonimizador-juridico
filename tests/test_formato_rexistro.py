"""Número de formato do rexistro cifrado (contrato do rexistro, D6 e D7).

O Anonimizador e o Reductor de tokens comparten o rexistro e a Store
actualiza cada un pola súa conta. Un programa non abre un rexistro cun
formato máis novo ca o seu: nin le nin escribe, e o ficheiro queda intacto.
Un rexistro sen o campo (anterior ao 29/11/2026) é do formato 1.

Este ficheiro é IGUAL nos dous repos. Datos inventados; ningunha proba toca o
chaveiro do sistema nin `Documentos`."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import json
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.fernet import Fernet

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from anonimizador import idioma
from anonimizador.registry import FORMATO_REXISTRO, RexistroCorrespondencias
from anonimizador.resolution import Grupo

_NOME = "Xoán Inventado Pereira"  # persoa inventada
_DNI = "00000001R"
_CONTRASINAL = "contrasinal-de-proba-1234"


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name) / "datos_rexistro"

    def _fernet(self):
        return Fernet((self.dir / "clave.key").read_bytes().strip())

    def ler_estado(self):
        return json.loads(self._fernet().decrypt((self.dir / "rexistro.enc").read_bytes()))

    def escribir_estado(self, estado):
        (self.dir / "rexistro.enc").write_bytes(self._fernet().encrypt(json.dumps(estado).encode("utf-8")))

    def rexistro_con_persoa(self):
        rexistro = RexistroCorrespondencias(self.dir)
        rexistro.resolver_ou_crear(Grupo(representante=_NOME, dni=_DNI))
        rexistro.definir_contrasinal_reversion(_CONTRASINAL)
        return rexistro


class TestFormatoActual(_Base):
    def test_o_formato_deste_programa_e_1(self):
        # Subilo é un cambio do contrato: nos dous repos o mesmo día.
        self.assertEqual(FORMATO_REXISTRO, 1)

    def test_un_rexistro_novo_garda_o_formato(self):
        self.rexistro_con_persoa()
        self.assertEqual(self.ler_estado()["formato"], FORMATO_REXISTRO)

    def test_un_rexistro_anterior_sen_formato_abre_e_pasa_ao_1(self):
        self.rexistro_con_persoa()
        estado = self.ler_estado()
        del estado["formato"]
        estado["campo_dunha_version_nova"] = {"valor": 7}
        self.escribir_estado(estado)
        rexistro = RexistroCorrespondencias(self.dir)
        datos = rexistro.reverter("PERSOA_000001", "proba", _CONTRASINAL)
        self.assertEqual(datos["nomes"], [_NOME])
        codigo, *_ = rexistro.resolver_ou_crear(Grupo(representante="Uxía Ficticia Souto", dni="00000002W"))
        self.assertEqual(codigo, "PERSOA_000002")
        gardado = self.ler_estado()
        self.assertEqual(gardado["formato"], 1)
        self.assertEqual(gardado["campo_dunha_version_nova"], {"valor": 7})


class TestFormatoMaisNovo(_Base):
    def _poñer_formato(self, formato):
        estado = self.ler_estado()
        estado["formato"] = formato
        self.escribir_estado(estado)
        return (self.dir / "rexistro.enc").read_bytes()

    def test_non_abre_un_formato_mais_novo_e_non_o_toca(self):
        self.rexistro_con_persoa()
        antes = self._poñer_formato(FORMATO_REXISTRO + 1)
        with self.assertRaisesRegex(RuntimeError, r"versión máis nova do programa \(formato 2\)"):
            RexistroCorrespondencias(self.dir)
        self.assertEqual((self.dir / "rexistro.enc").read_bytes(), antes)

    def test_un_formato_que_non_e_un_numero_tampouco_se_abre(self):
        self.rexistro_con_persoa()
        for formato in ("2", None, True, 1.5):
            with self.subTest(formato=formato):
                antes = self._poñer_formato(formato)
                with self.assertRaises(RuntimeError):
                    RexistroCorrespondencias(self.dir)
                self.assertEqual((self.dir / "rexistro.enc").read_bytes(), antes)

    def test_se_outro_programa_o_sobe_mentres_esta_aberto_para_sen_gardar(self):
        rexistro = self.rexistro_con_persoa()
        antes = self._poñer_formato(FORMATO_REXISTRO + 1)
        operacions = (
            lambda: rexistro.resolver_ou_crear(Grupo(representante="Uxía Ficticia Souto", dni="00000002W")),
            lambda: rexistro.reverter("PERSOA_000001", "proba", _CONTRASINAL),
            lambda: rexistro.gardar_sesion("sesion-proba", {"x": 1}),
        )
        for numero, operacion in enumerate(operacions):
            with self.subTest(operacion=numero):
                with self.assertRaisesRegex(RuntimeError, "versión máis nova"):
                    operacion()
        self.assertEqual((self.dir / "rexistro.enc").read_bytes(), antes)
        self.assertFalse((self.dir / "sesions.enc").exists())

    def test_o_aviso_sae_en_castelan(self):
        mensaxe = ("este rexistro gardouno unha versión máis nova do programa (formato 2); para non estragalo, "
                   "esta versión non o abre: actualiza o programa")
        self.assertEqual(
            idioma.traducir_mensaxe(mensaxe, "es"),
            "este registro lo guardó una versión más nueva del programa (formato 2); para no estropearlo, "
            "esta versión no lo abre: actualiza el programa",
        )


if __name__ == "__main__":
    unittest.main()
