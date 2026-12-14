"""Tests de todo.storage: el único módulo que lee y escribe el disco.

Todos los tests usan una carpeta temporal a través de TODO_FILE (ver helpers.py),
nunca el tasks.json real. Los errores de disco se simulan parcheando funciones
de storage; no hace falta provocarlos de verdad.
"""
import json
import os
import tempfile
import unittest
from unittest import mock

from todo import core, storage
from tests.helpers import TodoFileTestCase


class GetPathTests(TodoFileTestCase):
    def test_get_path_uses_todo_file_environment_variable(self):
        self.assertEqual(storage.get_path(), self.path)


class LoadTests(TodoFileTestCase):
    def test_load_missing_file_returns_empty_data(self):
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(storage.load(), core.new_data())

    def test_load_missing_file_does_not_create_the_file(self):
        # Leer nunca debe crear el archivo: solo se crea al guardar.
        storage.load()
        self.assertFalse(os.path.exists(self.path))

    def test_load_reads_valid_file_with_accents_and_emojis(self):
        content = {"next_id": 3, "tasks": [
            {"id": 1, "text": "Mañana café 🛒", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
        ]}
        self.write_raw(json.dumps(content, ensure_ascii=False))
        self.assertEqual(storage.load(), content)

    def test_load_invalid_json_raises_corrupt_error(self):
        self.write_raw("{esto no es json")
        with self.assertRaises(core.TodoError) as ctx:
            storage.load()
        self.assertEqual(str(ctx.exception), "tasks.json está dañado.")

    def test_load_invalid_json_does_not_modify_the_file(self):
        original = b"{esto no es json"
        self.write_raw(original)
        with self.assertRaises(core.TodoError):
            storage.load()
        self.assertEqual(self.read_raw_bytes(), original)

    def test_load_empty_file_raises_corrupt_error(self):
        # Un archivo vacío existe pero no es JSON: es dañado, no "sin tareas".
        self.write_raw(b"")
        with self.assertRaises(core.TodoError) as ctx:
            storage.load()
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)

    def test_load_valid_json_with_wrong_structure_raises_corrupt_error(self):
        self.write_raw("[]")
        with self.assertRaises(core.TodoError) as ctx:
            storage.load()
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)

    def test_load_wrong_structure_does_not_modify_the_file(self):
        original = b"[]"
        self.write_raw(original)
        with self.assertRaises(core.TodoError):
            storage.load()
        self.assertEqual(self.read_raw_bytes(), original)

    def test_load_non_utf8_file_raises_corrupt_error(self):
        self.write_raw(b"\xff\xfe\x00\x81 basura")
        with self.assertRaises(core.TodoError) as ctx:
            storage.load()
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)

    def test_load_extremely_nested_json_raises_corrupt_error(self):
        # 100000 corchetes abiertos agotan la pila del parser: debe salir como
        # dato dañado y no como un fallo sin control.
        self.write_raw("[" * 100000)
        with self.assertRaises(core.TodoError) as ctx:
            storage.load()
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)

    def test_load_extremely_nested_json_does_not_modify_the_file(self):
        original = ("[" * 100000).encode("utf-8")
        self.write_raw(original)
        with self.assertRaises(core.TodoError):
            storage.load()
        self.assertEqual(self.read_raw_bytes(), original)


class SaveTests(TodoFileTestCase):
    def test_save_creates_the_file_when_missing(self):
        storage.save(core.new_data())
        self.assertTrue(os.path.exists(self.path))

    def test_save_then_load_returns_the_same_data(self):
        data = core.new_data()
        core.add_task(data, "Comprar pan")
        core.add_task(data, "Mañana café 🛒")
        storage.save(data)
        self.assertEqual(storage.load(), data)

    def test_save_writes_next_id_and_task_fields(self):
        data = core.new_data()
        core.add_task(data, "Comprar pan")
        storage.save(data)
        with open(self.path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved["next_id"], 2)
        self.assertEqual(saved["tasks"], [
            {"id": 1, "text": "Comprar pan", "done": False},
        ])

    def test_save_writes_utf8_without_escaping_accents_and_emojis(self):
        # Se busca el texto en bytes UTF-8 y se comprueba que no hay escapes \u,
        # para que el archivo se pueda leer a simple vista.
        data = core.new_data()
        core.add_task(data, "Año nuevo, señal 🛒")
        storage.save(data)
        raw = self.read_raw_bytes()
        self.assertIn("Año nuevo, señal 🛒".encode("utf-8"), raw)
        self.assertNotIn(b"\\u", raw)

    def test_save_keeps_next_id_so_ids_are_not_reused(self):
        data = {"next_id": 5, "tasks": [
            {"id": 1, "text": "pan", "done": False},
        ]}
        storage.save(data)
        loaded = storage.load()
        task = core.add_task(loaded, "leche")
        self.assertEqual(task["id"], 5)


class ReadErrorTests(TodoFileTestCase):
    def missing_folder_path(self):
        # Ruta dentro de una carpeta que no existe. Cada test la aplica con
        # mock.patch.dict sobre TODO_FILE, sustituyendo la del setUp.
        return os.path.join(self._tmpdir.name, "no_existe", "tasks.json")

    def test_load_with_missing_folder_raises_read_error_naming_the_path(self):
        path = self.missing_folder_path()
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            with self.assertRaises(core.TodoError) as ctx:
                storage.load()
        self.assertEqual(str(ctx.exception),
                         "no se puede leer %s: la carpeta no existe." % path)

    def test_load_with_missing_folder_does_not_create_the_folder(self):
        # El programa no crea carpetas: es responsabilidad del usuario.
        path = self.missing_folder_path()
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            with self.assertRaises(core.TodoError):
                storage.load()
        self.assertFalse(os.path.exists(os.path.dirname(path)))

    def test_load_when_path_is_a_folder_raises_read_error(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            with self.assertRaises(core.TodoError) as ctx:
                storage.load()
        self.assertEqual(str(ctx.exception),
                         "no se puede leer %s: es una carpeta, no un archivo."
                         % self._tmpdir.name)

    # En los dos tests siguientes se parchea storage.open (create=True porque
    # storage no tiene ese nombre como atributo) para simular el error del sistema.
    def test_load_permission_denied_raises_read_error(self):
        with mock.patch("todo.storage.open",
                        side_effect=PermissionError(13, "Permission denied"),
                        create=True):
            with self.assertRaises(core.TodoError) as ctx:
                storage.load()
        self.assertEqual(str(ctx.exception),
                         "no se puede leer %s: permiso denegado." % self.path)

    def test_load_generic_os_error_reports_system_reason(self):
        with mock.patch("todo.storage.open",
                        side_effect=OSError(5, "fallo raro"), create=True):
            with self.assertRaises(core.TodoError) as ctx:
                storage.load()
        self.assertEqual(str(ctx.exception),
                         "no se puede leer %s: error del sistema (fallo raro)."
                         % self.path)


class WriteErrorTests(TodoFileTestCase):
    def test_save_with_missing_folder_raises_write_error_naming_the_path(self):
        path = os.path.join(self._tmpdir.name, "no_existe", "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(core.new_data())
        self.assertEqual(str(ctx.exception),
                         "no se puede guardar en %s: la carpeta no existe." % path)
        self.assertFalse(os.path.exists(os.path.dirname(path)))

    def test_save_when_path_is_a_folder_raises_write_error(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(core.new_data())
        self.assertEqual(str(ctx.exception),
                         "no se puede guardar en %s: es una carpeta, no un archivo."
                         % self._tmpdir.name)

    # Igual que en lectura: se simula el fallo del sistema parcheando storage.open.
    def test_save_permission_denied_raises_write_error(self):
        with mock.patch("todo.storage.open",
                        side_effect=PermissionError(13, "Permission denied"),
                        create=True):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(core.new_data())
        self.assertEqual(str(ctx.exception),
                         "no se puede guardar en %s: permiso denegado." % self.path)

    def test_save_generic_os_error_reports_system_reason(self):
        with mock.patch("todo.storage.open",
                        side_effect=OSError(5, "fallo raro"), create=True):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(core.new_data())
        self.assertEqual(str(ctx.exception),
                         "no se puede guardar en %s: error del sistema (fallo raro)."
                         % self.path)


class AtomicSaveTests(TodoFileTestCase):
    """Un guardado fallido debe dejar el tasks.json anterior byte a byte intacto."""

    def setUp(self):
        super().setUp()
        original = core.new_data()
        core.add_task(original, "Comprar pan")
        storage.save(original)
        self.original_bytes = self.read_raw_bytes()
        self.new_data = core.new_data()
        core.add_task(self.new_data, "Mañana café 🛒")

    def assert_original_intact_and_no_tmp(self):
        # El guardado escribe en <archivo>.tmp: si falla, ese .tmp debe borrarse.
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_disk_full_while_writing_keeps_original_and_raises_write_error(self):
        # Simula disco lleno a mitad de escritura: se escribe un trozo y luego falla.
        def partial_dump(obj, fp, **kwargs):
            fp.write('{"next_')
            raise OSError(28, "No space left on device")

        with mock.patch("todo.storage.json.dump", side_effect=partial_dump):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(self.new_data)
        self.assertTrue(str(ctx.exception).startswith("no se puede guardar en"))
        self.assert_original_intact_and_no_tmp()

    def test_failed_replace_keeps_original_and_raises_permission_error_message(self):
        # Simula archivo bloqueado: el .tmp se escribió bien pero no se puede
        # reemplazar el original, así que el original debe quedar intacto.
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            with self.assertRaises(core.TodoError) as ctx:
                storage.save(self.new_data)
        self.assertEqual(str(ctx.exception),
                         "no se puede guardar en %s: permiso denegado." % self.path)
        self.assert_original_intact_and_no_tmp()

    def test_non_os_error_during_save_is_reraised_unchanged(self):
        # Los errores que no son de disco no se convierten en TodoError: son bugs
        # y deben verse tal cual, pero el original sigue sin tocarse.
        with mock.patch("todo.storage.json.dump",
                        side_effect=TypeError("objeto no serializable")):
            with self.assertRaises(TypeError) as ctx:
                storage.save(self.new_data)
        self.assertNotIsInstance(ctx.exception, core.TodoError)
        self.assertEqual(str(ctx.exception), "objeto no serializable")
        self.assert_original_intact_and_no_tmp()

    def test_keyboard_interrupt_during_save_is_reraised_and_keeps_original(self):
        # Ctrl+C a mitad de guardado: el usuario ve la interrupción y los datos no se corrompen.
        with mock.patch("todo.storage.json.dump", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                storage.save(self.new_data)
        self.assert_original_intact_and_no_tmp()


class RelativePathTests(unittest.TestCase):
    """Sin carpeta en TODO_FILE, tasks.json está en la carpeta actual.

    Estos tests no usan TodoFileTestCase porque necesitan cambiar el directorio
    de trabajo: se hace chdir a una carpeta temporal para que el tasks.json
    relativo se cree allí y no en la carpeta del proyecto.
    """

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        original_cwd = os.getcwd()
        os.chdir(self._tmpdir.name)
        # Se restaura el directorio al final, aunque el test falle.
        self.addCleanup(os.chdir, original_cwd)

    def assert_load_and_save_round_trip_in_current_folder(self):
        # Comprobación defensiva: si el chdir de setUp no ha funcionado, se para
        # antes de escribir nada en otra carpeta.
        self.assertTrue(os.path.samefile(os.getcwd(), self._tmpdir.name))
        self.assertEqual(storage.load(), core.new_data())
        self.assertFalse(os.path.exists("tasks.json"))

        data = core.new_data()
        core.add_task(data, "Comprar pan")
        storage.save(data)
        self.assertTrue(os.path.exists(os.path.join(self._tmpdir.name, "tasks.json")))
        self.assertFalse(os.path.exists("tasks.json.tmp"))
        self.assertEqual(storage.load(), data)

    def test_relative_todo_file_round_trip_uses_current_folder(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": "tasks.json"}):
            self.assertEqual(storage.get_path(), "tasks.json")
            self.assert_load_and_save_round_trip_in_current_folder()

    def test_missing_todo_file_variable_round_trip_uses_current_folder(self):
        # patch.dict restaura el entorno al salir; el pop solo afecta a este test.
        with mock.patch.dict(os.environ):
            os.environ.pop("TODO_FILE", None)
            self.assertEqual(storage.get_path(), "tasks.json")
            self.assert_load_and_save_round_trip_in_current_folder()


if __name__ == "__main__":
    unittest.main()
