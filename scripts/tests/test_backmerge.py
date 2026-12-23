import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "backmerge.py"
MK = "VERSION := {}\n\ntest:\n\techo test\n"
CAB = "# Changelog\n"


def cl(*versiones):
    return CAB + "".join(f"\n## [{v}]\n\n- Cambio {v}\n" for v in versiones)


class BackMerge(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *a):
        r = subprocess.run(["git", *a], cwd=self.dir.name, capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def commit(self, **ficheros):
        for n, t in ficheros.items():
            n = {"mk": "Makefile", "changelog": "CHANGELOG.md"}.get(n, n)
            Path(self.dir.name, n).write_text(t)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "c")

    def ramas(self, base, develop, main):
        self.commit(**base)
        self.git("switch", "-q", "-c", "develop")
        if develop:
            self.commit(**develop)
        self.git("switch", "-q", "main")
        if main:
            self.commit(**main)
        self.git("switch", "-q", "develop")

    def lanzar(self):
        antes = self.git("rev-parse", "HEAD")
        r = subprocess.run([sys.executable, str(SCRIPT), "main"], cwd=self.dir.name,
                           capture_output=True, text=True, env={**os.environ, "LC_ALL": "C.UTF-8"})
        self.assertEqual("", self.git("status", "--porcelain"), r.stdout + r.stderr)
        if r.returncode:
            self.assertEqual(antes, self.git("rev-parse", "HEAD"))
        return r

    def leer(self, n):
        return Path(self.dir.name, n).read_text()

    def test_nada_que_llevar(self):
        self.ramas({"mk": MK.format("1.0.0")}, {"mk": MK.format("2.0.0")}, None)
        self.assertEqual(3, self.lanzar().returncode)

    def test_release_desde_staging_solo_deja_el_commit_de_fusion(self):
        self.ramas({"mk": MK.format("1.0.0")}, {"mk": MK.format("2.0.0")}, None)
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "release", "develop")
        self.git("switch", "-q", "develop")
        self.assertEqual(3, self.lanzar().returncode)

    def test_conflictos_conocidos_changelog_ascendente(self):
        self.ramas({"mk": MK.format("1.0.0"), "changelog": cl("1.0.0"), "a": "1"},
                   {"mk": MK.format("2.0.0"), "changelog": cl("1.0.0", "2.0.0")},
                   {"mk": MK.format("1.0.1"), "changelog": cl("1.0.0", "1.0.1"), "a": "2"})
        r = self.lanzar()
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)
        self.assertEqual(MK.format("2.0.0"), self.leer("Makefile"))
        self.assertEqual(cl("1.0.0", "1.0.1", "2.0.0"), self.leer("CHANGELOG.md"))
        self.assertEqual("2", self.leer("a"))
        self.assertEqual(3, len(self.git("rev-list", "--parents", "-1", "HEAD").split()))

    def test_changelog_descendente_y_dos_versiones(self):
        self.ramas({"mk": MK.format("1.0.0"), "changelog": cl("1.0.0")},
                   {"mk": MK.format("2.0.0"), "changelog": cl("Sin publicar", "1.0.0")},
                   {"mk": MK.format("1.0.2"), "changelog": cl("1.0.2", "1.0.1", "1.0.0")})
        r = self.lanzar()
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)
        self.assertEqual(cl("Sin publicar", "1.0.2", "1.0.1", "1.0.0"), self.leer("CHANGELOG.md"))

    def test_changelog_creado_en_las_dos_ramas(self):
        self.ramas({"mk": MK.format("1.0.0")},
                   {"mk": MK.format("2.0.0"), "changelog": cl("2.0.0", "1.0.0")},
                   {"mk": MK.format("1.0.1"), "changelog": cl("1.0.1", "1.0.0")})
        r = self.lanzar()
        self.assertEqual(0, r.returncode, r.stdout + r.stderr)
        self.assertEqual(cl("2.0.0", "1.0.1", "1.0.0"), self.leer("CHANGELOG.md"))

    def test_changelog_misma_seccion_cambiada_en_las_dos(self):
        self.ramas({"mk": MK.format("1.0.0"), "changelog": cl("1.0.0")},
                   {"mk": MK.format("2.0.0"), "changelog": cl("1.0.0") + "- a\n"},
                   {"mk": MK.format("1.0.1"), "changelog": cl("1.0.0") + "- b\n"})
        r = self.lanzar()
        self.assertEqual(4, r.returncode)
        self.assertIn("1.0.0", r.stdout)

    def test_otro_conflicto_pide_ayuda_y_lo_nombra(self):
        self.ramas({"mk": MK.format("1.0.0"), "a": "1"},
                   {"mk": MK.format("2.0.0"), "a": "2"}, {"mk": MK.format("1.0.1"), "a": "3"})
        r = self.lanzar()
        self.assertEqual(4, r.returncode)
        self.assertIn("`a`", r.stdout)

    def test_makefile_con_mas_cambios_pide_ayuda(self):
        self.ramas({"mk": MK.format("1.0.0")},
                   {"mk": MK.format("2.0.0").replace("echo test", "echo a")},
                   {"mk": MK.format("1.0.1").replace("echo test", "echo b")})
        self.assertEqual(4, self.lanzar().returncode)

    def test_makefile_conserva_los_demas_cambios_de_produccion(self):
        self.ramas({"mk": MK.format("1.0.0")}, {"mk": MK.format("2.0.0")},
                   {"mk": MK.format("1.0.1").replace("echo test", "echo b")})
        self.assertEqual(0, self.lanzar().returncode)
        self.assertEqual(MK.format("2.0.0").replace("echo test", "echo b"), self.leer("Makefile"))

    def test_version_de_desarrollo_por_debajo(self):
        self.ramas({"mk": MK.format("1.0.0"), "a": "1"}, {"b": "1"}, {"mk": MK.format("1.0.1"), "a": "2"})
        r = self.lanzar()
        self.assertEqual(4, r.returncode)
        self.assertIn("1.0.1", r.stdout)


if __name__ == "__main__":
    unittest.main()
