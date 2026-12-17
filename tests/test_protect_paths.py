"""Tests del hook .claude/hooks/protect_paths.py.

El hook se ejecuta como lo hace Claude Code: un proceso nuevo, JSON por stdin,
CLAUDE_PROJECT_DIR en el entorno y las rutas protegidas como argumentos.
No toca el proyecto real: la raíz es un directorio temporal.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Se calcula desde la ubicación de este archivo, no desde el directorio actual,
# para que los tests funcionen lanzados desde cualquier carpeta.
HOOK = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "protect_paths.py"

PROTECTED_SPEC = "docs/spec.md"
BLOCKED_MESSAGE = "Bloqueado"
TIMEOUT_SECONDS = 10


def payload(file_path):
    """Construye el JSON que Claude Code manda en PreToolUse para Edit|Write."""
    return json.dumps({"tool_input": {"file_path": file_path}}).encode("utf-8")


class ProtectPathsHookTest(unittest.TestCase):

    def setUp(self):
        # Directorio temporal que hace de raíz del proyecto. Se borra en tearDown.
        self._project_dir = tempfile.TemporaryDirectory()
        self.project_dir = self._project_dir.name
        # Un segundo directorio, fuera del proyecto, para el caso "ruta fuera".
        self._outside_dir = tempfile.TemporaryDirectory()
        self.outside_dir = self._outside_dir.name

    def tearDown(self):
        self._project_dir.cleanup()
        self._outside_dir.cleanup()

    def run_hook(self, stdin_bytes, *protected_args):
        """Lanza el hook como Claude Code y devuelve (código de salida, stderr)."""
        env = os.environ.copy()
        env["CLAUDE_PROJECT_DIR"] = self.project_dir
        result = subprocess.run(
            [sys.executable, str(HOOK), *protected_args],
            input=stdin_bytes,
            capture_output=True,
            env=env,
            timeout=TIMEOUT_SECONDS,
        )
        return result.returncode, result.stderr.decode("utf-8")

    # --- docs/spec.md protegido: rutas que deben bloquearse -------------------

    def test_blocks_protected_spec_in_every_spelling(self):
        # Todas las formas de escribir docs/spec.md en Windows deben bloquear.
        absolute = os.path.join(self.project_dir, "docs", "spec.md")
        cases = [
            "docs/spec.md",            # caso normal
            "docs\\spec.md",           # barras invertidas
            "DOCS/Spec.md",            # mayúsculas: Windows no distingue
            absolute,                  # ruta absoluta dentro del proyecto
            "todo/../docs/spec.md",    # ".." que vuelve a docs/
            "docs/spec.md.",           # punto final: Windows lo quita al abrir
            "docs/spec.md::$DATA",     # flujo de datos principal de NTFS
        ]
        for file_path in cases:
            with self.subTest(file_path=file_path):
                code, stderr = self.run_hook(payload(file_path), PROTECTED_SPEC)
                self.assertEqual(code, 2)
                self.assertIn(BLOCKED_MESSAGE, stderr)

    # --- docs/spec.md protegido: rutas que deben permitirse -------------------

    def test_allows_paths_that_are_not_the_protected_spec(self):
        # Otros archivos, incluido spec.md.bak (un archivo no protege a otro
        # que empiece igual), y una ruta fuera del proyecto.
        outside = os.path.join(self.outside_dir, "docs", "spec.md")
        cases = [
            payload("README.md"),
            payload("docs/otro.md"),
            payload("docs/spec.md.bak"),
            payload("todo/cli.py"),
            payload(outside),
        ]
        for stdin_bytes in cases:
            with self.subTest(stdin=stdin_bytes):
                code, stderr = self.run_hook(stdin_bytes, PROTECTED_SPEC)
                self.assertEqual(code, 0)
                self.assertNotIn(BLOCKED_MESSAGE, stderr)

    def test_allows_malformed_or_incomplete_stdin(self):
        # Si Claude Code manda algo que no es el JSON esperado, el hook deja
        # pasar: bloquear aquí impediría escribir cualquier archivo.
        cases = [
            b"{no es json",
            b'{"tool_input": {}}',
        ]
        for stdin_bytes in cases:
            with self.subTest(stdin=stdin_bytes):
                code, stderr = self.run_hook(stdin_bytes, PROTECTED_SPEC)
                self.assertEqual(code, 0)
                self.assertNotIn(BLOCKED_MESSAGE, stderr)

    # --- carpeta protegida (argumento que acaba en "/") -----------------------

    def test_folder_argument_blocks_files_inside_and_not_similar_prefixes(self):
        cases = [
            ("tests/x.py", 2),   # dentro de la carpeta: bloqueado
            ("testsx/a.py", 0),  # empieza por "tests" pero no es "tests/"
        ]
        for file_path, expected_code in cases:
            with self.subTest(file_path=file_path):
                code, stderr = self.run_hook(payload(file_path), "tests/")
                self.assertEqual(code, expected_code)
                if expected_code == 2:
                    self.assertIn(BLOCKED_MESSAGE, stderr)
                else:
                    self.assertNotIn(BLOCKED_MESSAGE, stderr)


if __name__ == "__main__":
    unittest.main()
