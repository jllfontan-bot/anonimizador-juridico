"""Servizo do chaveiro no marcador `clave.chaveiro` (decisión D3, 28/11/2026).

O Reductor de tokens 1.4.0 ten o seu rexistro propio, coa clave no servizo
`reductor-de-tokens` do chaveiro e as persoas novas numeradas desde 500001. Os
seus códigos teñen que seguir podéndose reverter aquí: o Anonimizador le a
liña `Servizo:` do marcador e acepta só os nomes da lista pechada
`registry.SERVIZOS_CHAVEIRO`; un marcador que nomee outro servizo rexéitase
sen consultar o chaveiro.

Datos inventados e chaveiro FALSO en memoria: ningunha proba toca o chaveiro
do sistema."""
import os

os.environ.setdefault("ANONIMIZADOR_IDIOMA", "gl")

import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from anonimizador import cli, idioma
from anonimizador import registry as registry_mod
from anonimizador.registry import RexistroCorrespondencias
from anonimizador.resolution import Grupo

_CONTRASINAL = "contrasinal-de-proba-1234"
_NOME = "Xoán Inventado Pereira"  # persoa inventada
_DNI = "00000001R"


class _ChaveiroFalso:
    def __init__(self):
        self.almacen = {}
        self.chamadas = []

    def get_password(self, servizo, id_):
        self.chamadas.append(("get", servizo, id_))
        return self.almacen.get((servizo, id_))

    def set_password(self, servizo, id_, valor):
        self.chamadas.append(("set", servizo, id_))
        self.almacen[(servizo, id_)] = valor


class _Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name) / "Reductor de tokens" / "datos_rexistro"
        self.chaveiro = _ChaveiroFalso()
        for parche in (mock.patch.object(registry_mod, "keyring", self.chaveiro),
                       mock.patch.object(registry_mod, "_KEYRING_DISPONIBLE", True)):
            parche.start()
            self.addCleanup(parche.stop)

    def _rexistro_do_reductor(self) -> str:
        """Coma o crea o Reductor 1.4.0 (`rexistro_reductor.abrir`)."""
        reductor = RexistroCorrespondencias(self.dir, usar_chaveiro=True, servizo_chaveiro="reductor-de-tokens",
                                            numero_minimo=500001)
        codigo, *_ = reductor.resolver_ou_crear(Grupo(representante=_NOME, dni=_DNI))
        reductor.definir_contrasinal_reversion(_CONTRASINAL)
        return codigo


class TestReverterUnCodigoDoReductor(_Base):
    def test_o_marcador_declara_o_servizo_do_reductor(self):
        self.assertEqual(self._rexistro_do_reductor(), "PERSOA_500001")
        marcador = (self.dir / "clave.chaveiro").read_text(encoding="utf-8")
        self.assertIn("Servizo: reductor-de-tokens\n", marcador)
        self.assertEqual(list(self.chaveiro.almacen), [("reductor-de-tokens", str(self.dir.resolve()))])

    def test_o_anonimizador_abre_e_reverte(self):
        codigo = self._rexistro_do_reductor()
        anonimizador = RexistroCorrespondencias(self.dir)  # coma o abre o Anonimizador, sen dicir servizo
        self.assertEqual(anonimizador.orixe_clave, "chaveiro_sistema")
        datos = anonimizador.reverter(codigo, "proba", _CONTRASINAL)
        self.assertEqual(datos["nomes"], [_NOME])
        self.assertEqual(datos["dni"], _DNI)
        # Tamén o código en castelán.
        self.assertEqual(anonimizador.reverter("PERSONA_500001", "proba", _CONTRASINAL)["nomes"], [_NOME])
        self.assertIn(("get", "reductor-de-tokens", str(self.dir.resolve())), self.chaveiro.chamadas)
        self.assertFalse([c for c in self.chaveiro.chamadas if c[1] == "anonimizador-xuridico"])

    def test_desde_a_liña_de_ordes(self):
        self._rexistro_do_reductor()
        saida = io.StringIO()
        argv = ["anonimizador", "reverter", "PERSOA_500001", "--motivo", "proba", "--rexistro", str(self.dir)]
        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(cli.getpass, "getpass", return_value=_CONTRASINAL), \
                mock.patch.object(cli.getpass, "getuser", return_value="proba"), \
                redirect_stdout(saida):
            cli.main()
        self.assertIn(_NOME, saida.getvalue())
        self.assertIn("chaveiro do sistema operativo", saida.getvalue())


class TestServizoFóraDaLista(_Base):
    def _marcador_con(self, servizo: str) -> None:
        marcador = self.dir / "clave.chaveiro"
        if not marcador.exists():
            self._rexistro_do_reductor()
        marcador.write_text(re.sub(r"(?m)^Servizo: .*$", f"Servizo: {servizo}",
                                   marcador.read_text(encoding="utf-8")), encoding="utf-8")
        self.chaveiro.chamadas.clear()

    def test_rexeita_sen_consultar_o_chaveiro(self):
        self._marcador_con("outro-programa")
        with self.assertRaises(RuntimeError) as erro:
            RexistroCorrespondencias(self.dir)
        self.assertIn("non recoñece (outro-programa)", str(erro.exception))
        self.assertEqual(self.chaveiro.chamadas, [])

    def test_lista_pechada(self):
        self.assertEqual(registry_mod.SERVIZOS_CHAVEIRO, ("anonimizador-xuridico", "reductor-de-tokens"))
        for servizo in ("Reductor-de-tokens", "reductor-de-tokens-2", "", "anonimizador"):
            with self.subTest(servizo=servizo):
                self._marcador_con(servizo or " ")
                with self.assertRaises(RuntimeError):
                    RexistroCorrespondencias(self.dir)
                self.assertEqual(self.chaveiro.chamadas, [])

    def test_non_se_crea_un_rexistro_cun_servizo_fóra_da_lista(self):
        with self.assertRaises(ValueError):
            RexistroCorrespondencias(self.dir, usar_chaveiro=True, servizo_chaveiro="outro-programa")
        self.assertEqual(self.chaveiro.almacen, {})

    def test_mensaxe_en_castelán(self):
        self._marcador_con("outro-programa")
        with self.assertRaises(RuntimeError) as erro:
            RexistroCorrespondencias(self.dir)
        self.assertEqual(idioma.traducir_mensaxe(str(erro.exception), "es"),
                         "este registro guarda su clave en un servicio del llavero que este programa no reconoce "
                         "(outro-programa); por seguridad no se abre")


class TestRexistrosDoAnonimizador(_Base):
    def test_un_rexistro_novo_declara_o_seu_servizo_e_numera_desde_1(self):
        rexistro = RexistroCorrespondencias(self.dir, usar_chaveiro=True)
        self.assertIn("Servizo: anonimizador-xuridico\n", (self.dir / "clave.chaveiro").read_text(encoding="utf-8"))
        codigo, *_ = rexistro.resolver_ou_crear(Grupo(representante=_NOME))
        self.assertEqual(codigo, "PERSOA_000001")

    def test_marcador_antigo_sen_liña_servizo(self):
        """Os marcadores anteriores ao 28/11/2026 só levan o identificador."""
        rexistro = RexistroCorrespondencias(self.dir, usar_chaveiro=True)
        rexistro.resolver_ou_crear(Grupo(representante=_NOME, dni=_DNI))
        rexistro.definir_contrasinal_reversion(_CONTRASINAL)
        (self.dir / "clave.chaveiro").write_text(
            "A clave de cifrado deste rexistro gárdase no chaveiro do sistema operativo (macOS Keychain / "
            f"Windows Credential Manager), NON neste cartafol.\nIdentificador: {self.dir.resolve()}\n",
            encoding="utf-8")
        self.chaveiro.chamadas.clear()
        datos = RexistroCorrespondencias(self.dir).reverter("PERSOA_000001", "proba", _CONTRASINAL)
        self.assertEqual(datos["nomes"], [_NOME])
        self.assertEqual(self.chaveiro.chamadas, [("get", "anonimizador-xuridico", str(self.dir.resolve()))])

    def test_ler_clave_existente_non_crea_nada(self):
        baleiro = Path(self._tmp.name) / "sen_rexistro"
        baleiro.mkdir()
        with self.assertRaises(RuntimeError):
            registry_mod.ler_clave_existente(baleiro)
        self.assertEqual(list(baleiro.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
