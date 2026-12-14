"""Tests de todo.cli: código de salida y texto impreso, más pruebas de extremo a extremo.

Los tests "en proceso" llaman a cli.main() y capturan stdout y stderr: son rápidos
y dejan ver el texto exacto. Los tests con subprocess ejecutan `python -m todo`
como lo haría el usuario en su consola. Todos usan TODO_FILE con una carpeta
temporal (ver helpers.py), nunca el tasks.json real.
"""
import contextlib
import importlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from todo import cli, storage
from tests.helpers import TodoFileTestCase

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORRUPT_ERROR = "Error: tasks.json está dañado.\n"


def run_cli(*argv):
    """Llama a cli.main(argv) y devuelve (código, stdout, stderr).

    Se redirige stdout y stderr a memoria para leer lo que imprime cli.py
    sin lanzar un proceso aparte.
    """
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTestCase(TodoFileTestCase):
    def save_tasks(self, *tasks, next_id=None):
        # Prepara el archivo con storage.save. Por defecto next_id = nº de tareas + 1.
        data = {"next_id": next_id if next_id is not None else len(tasks) + 1,
                "tasks": list(tasks)}
        storage.save(data)


class AddCommandTests(CliTestCase):
    def test_add_prints_confirmation_and_returns_0(self):
        code, out, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: Comprar pan\n")
        self.assertEqual(err, "")

    def test_add_second_task_gets_next_consecutive_id(self):
        run_cli("add", "Comprar pan")
        code, out, _ = run_cli("add", "Llamar a Ana")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: Llamar a Ana\n")

    def test_add_creates_the_file_when_missing(self):
        self.assertFalse(os.path.exists(self.path))
        run_cli("add", "Comprar pan")
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual(storage.load()["tasks"][0]["text"], "Comprar pan")

    def test_add_strips_surrounding_spaces_from_text(self):
        code, out, _ = run_cli("add", "  pan  ")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: pan\n")
        self.assertEqual(storage.load()["tasks"][0]["text"], "pan")

    def test_add_keeps_accents_and_emojis_in_output_and_file(self):
        code, out, _ = run_cli("add", "Mañana café 🛒")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: Mañana café 🛒\n")
        self.assertEqual(storage.load()["tasks"][0]["text"], "Mañana café 🛒")

    def test_add_empty_text_prints_error_and_returns_1(self):
        code, out, err = run_cli("add", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")

    def test_add_spaces_only_text_prints_error_and_returns_1(self):
        code, out, err = run_cli("add", "   ")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")

    def test_add_without_text_argument_prints_empty_text_error_and_returns_1(self):
        # Lo que Windows PowerShell 5.1 envía para `todo add ""`: el argumento
        # vacío se pierde y cli.main recibe solo ["add"].
        code, out, err = run_cli("add")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")

    def test_add_empty_text_does_not_create_the_file(self):
        run_cli("add", "")
        run_cli("add", "   ")
        self.assertFalse(os.path.exists(self.path))

    def test_add_without_text_argument_does_not_create_the_file(self):
        self.assertFalse(os.path.exists(self.path))
        run_cli("add")
        self.assertFalse(os.path.exists(self.path))

    def test_add_without_text_argument_does_not_modify_existing_file(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        code, _, _ = run_cli("add")
        self.assertEqual(code, 1)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_empty_text_does_not_modify_existing_file(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        code, _, _ = run_cli("add", "   ")
        self.assertEqual(code, 1)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_corrupt_file_prints_error_and_returns_1(self):
        self.write_raw("{esto no es json")
        code, out, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)

    def test_add_with_corrupt_file_does_not_overwrite_it(self):
        original = b"{esto no es json"
        self.write_raw(original)
        run_cli("add", "Comprar pan")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_with_wrong_structure_does_not_overwrite_it(self):
        original = b"[]"
        self.write_raw(original)
        code, _, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 1)
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_ids_are_not_reused_after_next_id_jump(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False}, next_id=5)
        code, out, _ = run_cli("add", "leche")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 5 añadida: leche\n")

    def test_add_empty_text_with_corrupt_file_reports_empty_text_first(self):
        # El texto se valida antes de leer el archivo: el error de texto gana al de archivo dañado.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_empty_text_with_missing_folder_reports_empty_text_and_creates_nothing(self):
        # Mismo orden de validación: con carpeta inexistente sale el error de texto y no se toca el disco.
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("add", "")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")

    def test_add_valid_text_with_corrupt_file_reports_corrupt_error(self):
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_with_extremely_nested_json_prints_corrupt_error_and_keeps_file(self):
        original = ("[" * 100000).encode("utf-8")
        self.write_raw(original)
        code, out, err = run_cli("add", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_two_loose_words_prints_usage_error_and_creates_no_file(self):
        code, out, err = run_cli("add", "Comprar", "pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertTrue(err.endswith("Error: comando o argumentos no válidos.\n"), err)
        self.assertFalse(os.path.exists(self.path))

    def test_add_text_starting_with_dash_prints_usage_error_and_creates_no_file(self):
        code, out, err = run_cli("add", "-pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertTrue(err.endswith("Error: comando o argumentos no válidos.\n"), err)
        self.assertFalse(os.path.exists(self.path))

    def test_add_text_after_double_dash_saves_text_starting_with_dash(self):
        # `--` marca el fin de las opciones: lo que sigue es texto aunque empiece por "-".
        code, out, err = run_cli("add", "--", "-pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -pan\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["text"], "-pan")


class ListCommandTests(CliTestCase):
    def test_list_without_file_prints_no_tasks_and_returns_0(self):
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "No hay tareas.\n")
        self.assertEqual(err, "")

    def test_list_without_file_does_not_create_it(self):
        run_cli("list")
        self.assertFalse(os.path.exists(self.path))

    def test_list_shows_pending_and_done_marks(self):
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
        )
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. Comprar pan\n[x] 2. Llamar a Ana\n")
        self.assertEqual(err, "")

    def test_list_after_add_shows_the_added_task(self):
        run_cli("add", "Comprar pan")
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. Comprar pan\n")

    def test_list_shows_accents_and_emojis(self):
        self.save_tasks({"id": 1, "text": "Mañana café 🛒", "done": False})
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. Mañana café 🛒\n")

    def test_list_with_corrupt_file_prints_error_and_returns_1(self):
        self.write_raw("{esto no es json")
        code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)

    def test_list_with_wrong_structure_prints_error_and_returns_1(self):
        original = b"[]"
        self.write_raw(original)
        code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_list_with_corrupt_file_does_not_modify_it(self):
        original = b"{esto no es json"
        self.write_raw(original)
        run_cli("list")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_list_with_extremely_nested_json_prints_corrupt_error_and_keeps_file(self):
        original = ("[" * 100000).encode("utf-8")
        self.write_raw(original)
        code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)


class ListPendingCommandTests(CliTestCase):
    def test_list_pending_shows_only_pending_tasks(self):
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
            {"id": 3, "text": "Pagar la luz", "done": False},
        )
        code, out, err = run_cli("list", "--pending")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. Comprar pan\n[ ] 3. Pagar la luz\n")
        self.assertEqual(err, "")

    def test_list_pending_when_all_done_prints_no_tasks(self):
        self.save_tasks({"id": 1, "text": "Llamar a Ana", "done": True})
        code, out, err = run_cli("list", "--pending")
        self.assertEqual(code, 0)
        self.assertEqual(out, "No hay tareas.\n")
        self.assertEqual(err, "")

    def test_list_pending_without_file_prints_no_tasks(self):
        code, out, _ = run_cli("list", "--pending")
        self.assertEqual(code, 0)
        self.assertEqual(out, "No hay tareas.\n")

    def test_list_pending_without_file_does_not_create_it(self):
        run_cli("list", "--pending")
        self.assertFalse(os.path.exists(self.path))

    def test_list_pending_with_corrupt_file_prints_error_and_returns_1(self):
        self.write_raw("{esto no es json")
        code, out, err = run_cli("list", "--pending")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)

    def test_list_pending_with_corrupt_file_does_not_modify_it(self):
        original = b"[]"
        self.write_raw(original)
        run_cli("list", "--pending")
        self.assertEqual(self.read_raw_bytes(), original)


class UsageErrorTests(CliTestCase):
    def test_no_command_prints_help_to_stderr_and_returns_1(self):
        code, out, err = run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)

    def test_no_command_ends_stderr_with_missing_command_error(self):
        code, out, err = run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertTrue(err.endswith("\n\nError: falta el comando.\n"), err)

    def test_unknown_command_prints_error_and_returns_1(self):
        code, out, err = run_cli("borrar", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertIn("Error: comando o argumentos no válidos.", err)

    def test_add_with_unknown_option_prints_usage_error_and_returns_1(self):
        code, out, err = run_cli("add", "--x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertIn("Error: comando o argumentos no válidos.", err)


class EndToEndTests(TodoFileTestCase):
    """Ejecuta `python -m todo` en un subproceso, como lo haría el usuario en consola.

    Comprueba el código de salida real, el arranque como módulo y que la salida
    con emojis sale bien. El entorno del subproceso no hereda PYTHONIOENCODING
    ni PYTHONUTF8, así que el test de emoji solo pasa si cli._setup_streams
    reconfigura stdout y stderr a UTF-8. Con stdout en un pipe, Python en
    Windows usa cp1252 por defecto y fallaría sin esa reconfiguración.
    """

    def run_module(self, *args):
        # Se quitan las variables que cambian la codificación de Python: lo que
        # se comprueba es que el propio programa reconfigura la salida.
        env = {k: v for k, v in os.environ.items()
               if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
        env["TODO_FILE"] = self.path
        result = subprocess.run(
            [sys.executable, "-m", "todo", *args],
            cwd=PROJECT_ROOT, env=env, capture_output=True,
            # Un timeout evita que un bloqueo cuelgue toda la suite.
            timeout=60,
        )
        # Windows escribe "\r\n" en la consola; se normaliza para que el test
        # dé el mismo resultado en cualquier plataforma.
        return (result.returncode,
                result.stdout.decode("utf-8").replace("\r\n", "\n"),
                result.stderr.decode("utf-8").replace("\r\n", "\n"))

    def test_add_and_list_with_emoji_work_in_subprocess(self):
        code, out, err = self.run_module("add", "Comprar 🛒 pan")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "Tarea 1 añadida: Comprar 🛒 pan\n")

        code, out, err = self.run_module("list")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "[ ] 1. Comprar 🛒 pan\n")

    def test_list_without_file_in_subprocess_does_not_create_file(self):
        code, out, err = self.run_module("list")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "No hay tareas.\n")
        self.assertFalse(os.path.exists(self.path))

    def test_list_pending_in_subprocess_prints_no_tasks_when_empty(self):
        code, out, err = self.run_module("list", "--pending")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "No hay tareas.\n")

    def test_add_empty_text_in_subprocess_returns_1_with_error(self):
        code, out, err = self.run_module("add", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")

    def test_add_without_text_in_subprocess_returns_1_with_empty_text_error(self):
        code, out, err = self.run_module("add")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: la tarea no puede estar vacía.\n")
        self.assertFalse(os.path.exists(self.path))

    def test_list_corrupt_file_in_subprocess_returns_1_and_keeps_file(self):
        original = b"{esto no es json"
        self.write_raw(original)
        code, out, err = self.run_module("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, CORRUPT_ERROR)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_no_command_in_subprocess_prints_help_and_missing_command_error(self):
        code, out, err = self.run_module()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("uso: todo", err)
        self.assertTrue(err.endswith("\n\nError: falta el comando.\n"), err)

    def test_list_with_missing_folder_in_subprocess_returns_1_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        self.path = os.path.join(folder, "tasks.json")
        code, out, err = self.run_module("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede leer %s: la carpeta no existe.\n"
                         % self.path)
        self.assertFalse(os.path.exists(folder))


class DiskReadErrorCliTests(CliTestCase):
    def test_list_with_missing_folder_prints_read_error_and_returns_1(self):
        path = os.path.join(self._tmpdir.name, "no_existe", "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede leer %s: la carpeta no existe.\n"
                         % path)

    def test_add_with_missing_folder_prints_read_error_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("add", "Comprar pan")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede leer %s: la carpeta no existe.\n"
                         % path)

    def test_list_when_todo_file_is_a_folder_prints_error_and_returns_1(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede leer %s: es una carpeta, no un archivo.\n"
                         % self._tmpdir.name)

    def test_add_when_todo_file_is_a_folder_prints_error_and_returns_1(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            code, out, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede leer %s: es una carpeta, no un archivo.\n"
                         % self._tmpdir.name)


class FailedSaveCliTests(CliTestCase):
    def setUp(self):
        super().setUp()
        # Se guarda una tarea real primero: hay un tasks.json válido que debe quedar intacto.
        code, _, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 0, err)
        self.original_bytes = self.read_raw_bytes()

    def test_add_when_replace_fails_prints_write_error_and_returns_1(self):
        # Simula archivo bloqueado: el reemplazo final falla.
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("add", "nueva")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: no se puede guardar en %s: permiso denegado.\n"
                         % self.path)

    def test_add_when_replace_fails_keeps_original_file_and_no_tmp(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            run_cli("add", "nueva")
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))


class StrictValidationCliTests(CliTestCase):
    INVALID_FILES = {
        "next_id zero": '{"next_id": 0, "tasks": []}',
        "negative next_id": '{"next_id": -3, "tasks": []}',
        "task id zero": '{"next_id": 2, "tasks": [{"id": 0, "text": "pan", "done": false}]}',
        "negative task id": '{"next_id": 2, "tasks": [{"id": -1, "text": "pan", "done": false}]}',
        "duplicate task ids": ('{"next_id": 3, "tasks": ['
                               '{"id": 1, "text": "pan", "done": false}, '
                               '{"id": 1, "text": "leche", "done": true}]}'),
    }

    def test_list_and_add_reject_invalid_ids_and_do_not_modify_the_file(self):
        # subTest: si un caso falla, el informe dice cuál era.
        commands = (("list",), ("add", "nueva"))
        for label, raw in self.INVALID_FILES.items():
            for command in commands:
                with self.subTest(case=label, command=command[0]):
                    original = raw.encode("utf-8")
                    self.write_raw(original)
                    code, out, err = run_cli(*command)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    self.assertEqual(err, CORRUPT_ERROR)
                    self.assertEqual(self.read_raw_bytes(), original)


class ImportMainModuleTests(unittest.TestCase):
    def test_importing_todo_main_does_not_exit_nor_run_the_cli(self):
        # Importar todo/__main__ no debe ejecutar la CLI ni salir: solo debe
        # hacerlo `python -m todo`. Se quita del cache para forzar la importación.
        sys.modules.pop("todo.__main__", None)
        self.addCleanup(sys.modules.pop, "todo.__main__", None)
        with mock.patch("todo.cli.main") as cli_main:
            try:
                importlib.import_module("todo.__main__")
            except SystemExit:
                self.fail("importar todo.__main__ no debe provocar SystemExit")
        cli_main.assert_not_called()


if __name__ == "__main__":
    unittest.main()
