"""Contrato do rexistro compartido co Reductor de tokens (D6 e D7).

Os dous programas escriben no MESMO rexistro cifrado e a Store actualiza cada
un pola súa conta, así que `registry.py` ten que ser idéntico nos dous repos.
O hash de abaixo é o mesmo que anota o `MOTOR.md` do repo do Reductor
(«Contrato do rexistro»): se cambia `registry.py`, cámbiase igual nos dous
repos no mesmo día e anótase o hash novo nos dous sitios. O número de formato
próbase en `test_formato_rexistro.py`."""
import hashlib
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

HASH_REGISTRY = "7819cf9de93478780d1a2d46b0e2bbbb06d2aabaea21652a1d56cb0dd154c5bb"


class TestRegistryIdenticoNosDousRepos(unittest.TestCase):
    def test_o_hash_e_o_do_contrato(self):
        actual = hashlib.sha256((RAIZ / "src/anonimizador/registry.py").read_bytes()).hexdigest()
        self.assertEqual(
            actual, HASH_REGISTRY,
            "registry.py cambiou: é un contrato co Reductor de tokens (D6). Cámbiao igual nos dous repos e anota "
            "o hash novo aquí e no MOTOR.md do Reductor.",
        )


if __name__ == "__main__":
    unittest.main()
