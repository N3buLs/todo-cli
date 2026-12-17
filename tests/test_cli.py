"""Tests de todo.cli: código de salida y texto impreso, más pruebas de extremo a extremo.

Los tests "en proceso" llaman a cli.main() y capturan stdout y stderr: son rápidos
y dejan ver el texto exacto. Los tests con subprocess ejecutan `python -m todo`
como lo haría el usuario en su consola. Todos usan TODO_FILE con una carpeta
temporal (ver helpers.py), nunca el tasks.json real.
"""
import contextlib
import importlib
import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from todo import cli, storage
from tests.helpers import TodoFileTestCase

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Mensaje que va detrás de "Error: " cuando el archivo está dañado (sin el prefijo).
# Es un error de archivo: se comprueba con assert_file_error, sin ayuda debajo.
CORRUPT_MESSAGE = "tasks.json está dañado."

# Todos los comandos que el usuario puede escribir; la ayuda general los lista.
ALL_COMMANDS = ("add", "list", "done", "undone", "delete")
USAGE_LINE = "uso: todo [-h] {add,list,done,undone,delete} ..."

# Textos de id mal escritos que dan el error de id (sin ayuda).
# " 1 " y "1\n" no están: done/undone/delete dividen los argumentos por espacios y
# comas, así que ahí son ids válidos (ver MultipleIdsTests). "" tampoco: sin ningún id
# tras dividir es un error de uso con ayuda, y se prueba aparte.
INVALID_IDS = ["abc", "0", "-1", "01", "+1", "1.5", "１"]

# Id con 5000 dígitos: bien escrito pero muy por encima del tope de 100, así que da el
# error de rango. parse_id lo rechaza por longitud antes de llamar a int(), y el
# límite de dígitos de int() (PYTHONINTMAXSTRDIGITS) no interviene. Es el caso que
# antes provocaba un traceback si la comprobación se hacía después de int().
HUGE_ID = "9" * 5000
# Cómo sale HUGE_ID en el mensaje: el error recorta el valor a 20 caracteres y añade "…".
HUGE_ID_SHOWN = "9" * 20 + "…"

# Mensajes de la política de ids: el tope de tareas y de ids es 100.
FULL_MESSAGE = "Error: no se pueden crear más tareas: ya hay 100.\n"

# Ancho fijo de la ayuda de argparse. argparse lee COLUMNS; sin fijarlo, el texto
# de la ayuda cambia según la terminal y los tests de la ayuda pueden fallar.
TERMINAL_COLUMNS = "80"


def run_cli(*argv):
    """Llama a cli.main(argv) y devuelve (código, stdout, stderr).

    Se redirige stdout y stderr a memoria para leer lo que imprime cli.py
    sin lanzar un proceso aparte.
    """
    out, err = io.StringIO(), io.StringIO()
    env_patch = mock.patch.dict(os.environ, {"COLUMNS": TERMINAL_COLUMNS})
    with env_patch, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def assert_error(test, err, message):
    """Comprueba un error de uso (código 1): primero el error y luego la ayuda.

    stderr empieza por "Error: <mensaje>", una línea en blanco y la ayuda general
    (la de `todo --help`), que lista los cinco comandos en la sección "comandos:".
    El error va primero para que se lea antes que la ayuda, y no puede aparecer
    otra línea "Error:" más abajo.
    """
    prefix = "Error: %s\n\n" % message
    test.assertTrue(err.startswith(prefix), err)
    help_text = err[len(prefix):]
    test.assertTrue(help_text.startswith("uso: todo"), help_text)
    test.assertIn(USAGE_LINE, help_text)
    test.assertIn("comandos:", help_text)
    # Cada comando aparece también en la lista de la sección "comandos:"
    # (sangría de cuatro espacios), no solo en la línea de uso.
    for name in ALL_COMMANDS:
        test.assertIn("\n    %s " % name, help_text)
    test.assertNotIn("Error:", help_text)


def assert_file_error(test, err, message):
    """Comprueba un error de archivo o disco (código 1): solo la línea de error.

    Sin ayuda, porque la ayuda no arregla un tasks.json dañado ni un disco sin
    permiso o inexistente. stderr tiene que ser exactamente "Error: <mensaje>\\n".
    """
    test.assertEqual(err, "Error: %s\n" % message)


def assert_id_error(test, err, shown):
    """Comprueba un error de id mal escrito: stderr exacto, sin ayuda.

    shown es el valor tal como sale en el mensaje (ya recortado si era muy largo).
    No lleva ayuda porque el propio mensaje dice qué id está mal.
    """
    test.assertEqual(err, "Error: el id tiene que ser un número positivo: %s\n" % shown)


def assert_task_missing(test, err, task_id):
    """Comprueba "no existe la tarea N": stderr exacto, sin ayuda (es un id inexistente, no de uso)."""
    test.assertEqual(err, "Error: no existe la tarea %d.\n" % task_id)


def assert_range_error(test, err, shown):
    """Comprueba un id bien escrito pero fuera de 1..100: stderr exacto, sin ayuda.

    shown es el valor tal como sale en el mensaje (recortado a 20 caracteres si era largo).
    """
    test.assertEqual(err, "Error: el id tiene que estar entre 1 y 100: %s\n" % shown)


class CliTestCase(TodoFileTestCase):
    def save_tasks(self, *tasks):
        # Prepara el archivo con storage.save. Solo guarda las tareas: next_id ya no existe.
        storage.save({"tasks": list(tasks)})

    def write_compact_tasks(self, *tasks):
        # JSON en una sola línea y sin espacios. storage.save escribe con sangría de
        # 2 espacios, así que este formato nunca lo genera el propio programa: si cli
        # reescribiera el archivo, los bytes cambiarían.
        data = {"tasks": list(tasks)}
        self.write_raw(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    def save_numbered_tasks(self, count):
        # Archivo con las tareas 1..count (texto "t1", "t2", ...), sin reservar nada a mano.
        self.save_tasks(*[{"id": i, "text": "t%d" % i, "done": False}
                          for i in range(1, count + 1)])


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
        assert_error(self, err, "la tarea no puede estar vacía.")

    def test_add_spaces_only_text_prints_error_and_returns_1(self):
        code, out, err = run_cli("add", "   ")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")

    def test_add_without_text_argument_prints_empty_text_error_and_returns_1(self):
        # Lo que Windows PowerShell 5.1 envía para `todo add ""`: el argumento
        # vacío se pierde y cli.main recibe solo ["add"].
        code, out, err = run_cli("add")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")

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
        assert_file_error(self, err, CORRUPT_MESSAGE)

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
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_takes_the_lowest_free_id_in_a_file_with_a_gap(self):
        # Con la tarea 1 y un hueco, el add sin -n usa el 2: el menor id libre.
        self.save_tasks({"id": 1, "text": "pan", "done": False},
                        {"id": 3, "text": "leche", "done": False})
        code, out, err = run_cli("add", "huevos")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: huevos\n")
        self.assertEqual(err, "")

    def test_add_empty_text_with_corrupt_file_reports_empty_text_first(self):
        # El texto se valida antes de leer el archivo: el error de texto gana al de archivo dañado.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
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
        assert_error(self, err, "la tarea no puede estar vacía.")

    def test_add_valid_text_with_corrupt_file_reports_corrupt_error(self):
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_with_extremely_nested_json_prints_corrupt_error_and_keeps_file(self):
        original = ("[" * 100000).encode("utf-8")
        self.write_raw(original)
        code, out, err = run_cli("add", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_two_loose_words_prints_usage_error_and_creates_no_file(self):
        code, out, err = run_cli("add", "Comprar", "pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_text_starting_with_dash_prints_usage_error_and_creates_no_file(self):
        code, out, err = run_cli("add", "-pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_text_after_double_dash_saves_text_starting_with_dash(self):
        # `--` marca el fin de las opciones: lo que sigue es texto aunque empiece por "-".
        code, out, err = run_cli("add", "--", "-pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -pan\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["text"], "-pan")

    def test_add_text_that_looks_like_negative_number_is_saved_as_is(self):
        # "-1" parece un número negativo: argparse lo trata como texto, no como opción.
        code, out, err = run_cli("add", "-1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -1\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["text"], "-1")

    def test_add_text_starting_with_dash_and_space_is_saved_as_is(self):
        # Un "-" seguido de espacio no es una opción corta, así que argparse lo guarda como texto.
        # Esto no vale para textos que empiezan por "-n" sin espacio (p. ej. "-nota"): ahí
        # "-n" sería una opción con el valor pegado, y hay que escribir "--" antes.
        code, out, err = run_cli("add", "- pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: - pan\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["text"], "- pan")

    def test_add_text_starting_with_dash_and_words_is_saved_as_is(self):
        # "-pan de ayer" tiene espacios: argparse lo guarda como texto.
        code, out, err = run_cli("add", "-pan de ayer")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -pan de ayer\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["text"], "-pan de ayer")

    def test_add_double_dash_option_like_text_prints_usage_error_and_creates_no_file(self):
        # "--urgente" parece una opción larga desconocida: error de uso y no se guarda nada.
        code, out, err = run_cli("add", "--urgente")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_help_prints_usage_of_add_and_returns_0(self):
        code, out, err = run_cli("add", "--help")
        self.assertEqual(code, 0)
        self.assertIn("uso: todo add [-h] [-n N] [texto]", out)
        self.assertIn("-n, --numero N  número que tendrá la tarea", out)
        self.assertEqual(err, "")


class AddNumberOptionTests(CliTestCase):
    """add -n N / --numero N: el usuario elige el id y se usa si está libre."""

    def test_add_with_number_option_uses_that_id(self):
        code, out, err = run_cli("add", "-n", "5", "Comprar pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 5 añadida: Comprar pan\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"][0]["id"], 5)

    def test_add_with_long_number_option_uses_that_id(self):
        code, out, _ = run_cli("add", "--numero", "9", "z")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 9 añadida: z\n")

    def test_add_with_number_option_after_the_text_works(self):
        code, out, _ = run_cli("add", "z", "-n", "9")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 9 añadida: z\n")

    def test_add_with_number_34_and_text_prints_confirmation_and_returns_0(self):
        # Caso de la especificación: el 34 está libre, así que se usa tal cual.
        code, out, err = run_cli("add", "-n", "34", "Llamar a Ana")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 34 añadida: Llamar a Ana\n")
        self.assertEqual(err, "")

    def test_add_with_number_and_empty_text_checks_text_first_and_creates_nothing(self):
        # El texto vacío gana al número: error de tarea vacía con ayuda, y no se crea el archivo.
        code, out, err = run_cli("add", "-n", "34", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_empty_number_and_no_text_checks_text_first_with_help_and_creates_nothing(self):
        # Caso de la spec: `add -n ""` en otras shells llega como ["add", "-n", ""].
        # El texto vacío se comprueba antes que N: error de tarea vacía con ayuda, salida 1
        # y sin crear el archivo. (PowerShell 5.1 lo manda como ["add", "-n"]: ver el test
        # test_add_with_number_option_without_value_prints_usage_error.)
        code, out, err = run_cli("add", "-n", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_number_x_and_empty_text_from_powershell_checks_text_first_with_help_and_creates_nothing(self):
        # Caso de la spec: `add -n "" "x"` simula lo que llega desde PowerShell 5.1,
        # que pierde el "" y manda ["add", "-n", "x"]. N es "x" y el texto queda vacío,
        # así que sale el error de tarea vacía con ayuda, salida 1 y sin crear el archivo.
        code, out, err = run_cli("add", "-n", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_without_number_after_number_option_takes_lowest_free_id(self):
        # El add sin -n no recuerda el id de un -n anterior: en una lista vacía usa el menor
        # id libre, que es el 1, aunque el -n previo fuera el 34.
        run_cli("add", "-n", "34", "x")
        code, out, _ = run_cli("add", "z")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: z\n")

    def test_add_with_number_between_used_ids_keeps_list_sorted_and_next_add_takes_gap(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        code, out, _ = run_cli("add", "-n", "3", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 3 añadida: x\n")
        code, out, _ = run_cli("add", "z")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: z\n")
        code, out, _ = run_cli("list")
        self.assertEqual(out, "[ ] 1. pan\n[ ] 2. z\n[ ] 3. x\n")

    def test_add_with_number_of_a_deleted_task_reuses_that_number(self):
        # Con -n se puede elegir cualquier id libre, también el de una tarea borrada.
        self.save_tasks({"id": 1, "text": "pan", "done": False},
                        {"id": 2, "text": "leche", "done": False})
        run_cli("delete", "2")
        code, out, _ = run_cli("add", "-n", "2", "nueva")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: nueva\n")

    def test_add_with_number_of_an_existing_task_prints_error_without_help(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "-n", "1", "leche")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: ya existe la tarea 1.\n")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_number_on_missing_file_creates_the_file(self):
        # Sin archivo no hay tareas, así que -n 1 no es un duplicado: se crea el archivo.
        code, out, _ = run_cli("add", "-n", "1", "pan")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: pan\n")
        self.assertTrue(os.path.exists(self.path))

    def test_add_with_invalid_number_prints_id_error_without_help_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        for raw in ("abc", "0", "01", "1.5", "-1", "+1", " 1 "):
            with self.subTest(number=raw):
                code, out, err = run_cli("add", "-n", raw, "x")
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_id_error(self, err, raw)
                self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_invalid_number_on_missing_file_creates_nothing(self):
        code, out, err = run_cli("add", "-n", "abc", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_huge_number_prints_truncated_range_error_without_traceback(self):
        # Un número de 5000 dígitos: error de rango con el valor recortado, sin traceback ni ayuda.
        code, out, err = run_cli("add", "-n", HUGE_ID, "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, HUGE_ID_SHOWN)
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_number_100_works_and_is_listed_last(self):
        # 100 es el límite superior y sí se acepta.
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        code, out, err = run_cli("add", "-n", "100", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 100 añadida: x\n")
        self.assertEqual(err, "")
        code, out, _ = run_cli("list")
        self.assertEqual(out, "[ ] 1. pan\n[ ] 100. x\n")

    def test_add_with_number_101_prints_range_error_without_help_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "-n", "101", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "101")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_empty_number_prints_id_error_without_help_and_creates_nothing(self):
        # "" es un id mal escrito sin valor: IdError, así que sale solo la línea de error, sin ayuda.
        code, out, err = run_cli("add", "-n", "", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: el id tiene que ser un número positivo.\n")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_empty_number_keeps_existing_file_unchanged(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "-n", "", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: el id tiene que ser un número positivo.\n")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_19_digit_number_prints_full_range_error_and_creates_nothing(self):
        # 19 dígitos superan el tope pero caben en 20 caracteres: el mensaje los muestra enteros.
        id19 = "1" * 19
        code, out, err = run_cli("add", "-n", id19, "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, id19)
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_number_of_a_zero_padded_100_is_an_id_format_error(self):
        # "0100" tiene ceros delante: es formato mal escrito, no un error de rango.
        code, out, err = run_cli("add", "-n", "0100", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "0100")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_number_option_without_value_prints_usage_error(self):
        code, out, err = run_cli("add", "x", "-n")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_empty_text_is_checked_before_invalid_number(self):
        # El texto se valida primero: con texto vacío sale ese error aunque -n sea incorrecto.
        code, out, err = run_cli("add", "-n", "abc", "")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
        self.assertFalse(os.path.exists(self.path))

    def test_add_with_invalid_number_and_corrupt_file_reports_id_error_first(self):
        # Como en done: el número se valida antes de leer, así que gana su error.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "-n", "abc", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_add_with_valid_number_and_corrupt_file_reports_file_error(self):
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "-n", "5", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)


class StrictNumberOptionTests(CliTestCase):
    """-n y --numero son estrictos: el valor va en una palabra aparte y no hay abreviaturas.

    Las formas pegadas (-nXXX de más de 2 caracteres, --numero=N) y las abreviaturas
    (--num, --pend) dan el error de uso: con ayuda, código 1 y sin tocar el archivo.
    Después de "--" todo es texto de tarea y se guarda tal cual.
    """

    REJECTED_ARGV = [
        ["add", "-nota"],
        ["add", "-n12", "x"],
        ["add", "--num", "5", "x"],
        ["add", "--numero=5", "x"],
        ["add", "-nada"],
        ["add", "-no"],
        ["list", "--pend"],
        ["add", "-nota de ayer"],
        ["add", "-n 1"],
        ["add", "-n=5", "x"],
        ["add", "x", "-n12"],
        ["add", "-n12", "--", "x"],
        ["add", "--he"],
    ]

    def test_glued_or_abbreviated_options_print_usage_error_and_create_no_file(self):
        for argv in self.REJECTED_ARGV:
            with self.subTest(argv=argv):
                code, out, err = run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_error(self, err, "comando o argumentos no válidos.")
                self.assertFalse(os.path.exists(self.path))

    def test_glued_or_abbreviated_options_keep_existing_file_byte_for_byte(self):
        self.save_tasks({"id": 1, "text": "pan", "done": False})
        before = self.read_raw_bytes()
        for argv in self.REJECTED_ARGV:
            with self.subTest(argv=argv):
                code, out, err = run_cli(*argv)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_error(self, err, "comando o argumentos no válidos.")
                self.assertEqual(self.read_raw_bytes(), before)

    def test_glued_option_with_corrupt_file_reports_usage_error_and_keeps_file(self):
        # El error de uso se detecta antes de leer el archivo, así que gana al de archivo.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("add", "-n12", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_number_option_with_separate_value_works_in_short_and_long_form(self):
        code, out, err = run_cli("add", "-n", "12", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 12 añadida: x\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "--numero", "13", "y")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 13 añadida: y\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "z", "-n", "14")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 14 añadida: z\n")
        self.assertEqual(err, "")
        tasks = storage.load()["tasks"]
        self.assertEqual([(t["id"], t["text"]) for t in tasks],
                         [(12, "x"), (13, "y"), (14, "z")])

    def test_text_after_double_dash_saves_glued_looking_words_as_is(self):
        code, out, err = run_cli("add", "--", "-nota")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -nota\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "--", "-nada")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: -nada\n")
        self.assertEqual(err, "")
        self.assertEqual([t["text"] for t in storage.load()["tasks"]], ["-nota", "-nada"])

    def test_text_after_double_dash_keeps_number_like_and_option_like_texts(self):
        # Después de "--" el texto se guarda tal cual, aunque parezca -n o --numero.
        code, out, err = run_cli("add", "--", "-n12")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: -n12\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "--", "--numero=5")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: --numero=5\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "--", "-nota de ayer")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 3 añadida: -nota de ayer\n")
        self.assertEqual(err, "")
        self.assertEqual([t["text"] for t in storage.load()["tasks"]],
                         ["-n12", "--numero=5", "-nota de ayer"])

    def test_number_option_before_double_dash_sets_id_and_keeps_dash_text(self):
        # Antes de "--" va la opción -n (id 5); después, "-nota" es el texto de la tarea.
        code, out, err = run_cli("add", "-n", "5", "--", "-nota")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 5 añadida: -nota\n")
        self.assertEqual(err, "")
        tasks = storage.load()["tasks"]
        self.assertEqual([(t["id"], t["text"]) for t in tasks], [(5, "-nota")])


class IdNumberingTests(CliTestCase):
    """Política de ids: add usa el menor id libre entre 1 y 100 y la lista se guarda ordenada."""

    def test_add_on_empty_list_starts_at_1(self):
        code, out, _ = run_cli("add", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: x\n")

    def test_add_after_deleting_every_task_starts_at_1(self):
        run_cli("add", "a")
        run_cli("add", "b")
        code, out, _ = run_cli("delete", "1", "2")
        self.assertEqual(code, 0)
        code, out, _ = run_cli("add", "c")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: c\n")

    def test_add_reuses_the_gap_left_by_delete(self):
        # Con 1, 2 y 3, al borrar la 2 el add sin -n da 2 (menor id libre), no 4.
        run_cli("add", "a")
        run_cli("add", "b")
        run_cli("add", "c")
        run_cli("delete", "2")
        code, out, _ = run_cli("add", "d")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: d\n")

    def test_add_with_1_to_4_delete_2_then_add_gives_2(self):
        for text in ("a", "b", "c", "d"):
            run_cli("add", text)
        code, _, err = run_cli("delete", "2")
        self.assertEqual(code, 0, err)
        code, out, _ = run_cli("add", "nueva")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: nueva\n")

    def test_delete_1_and_3_then_two_adds_give_1_then_3(self):
        for text in ("a", "b", "c", "d"):
            run_cli("add", text)
        code, _, err = run_cli("delete", "1", "3")
        self.assertEqual(code, 0, err)
        code, out, _ = run_cli("add", "x")
        self.assertEqual(out, "Tarea 1 añadida: x\n")
        code, out, _ = run_cli("add", "y")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 3 añadida: y\n")

    def test_list_is_sorted_after_reusing_a_gap(self):
        run_cli("add", "a")
        run_cli("add", "b")
        run_cli("add", "c")
        run_cli("delete", "2")
        run_cli("add", "d")
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. a\n[ ] 2. d\n[ ] 3. c\n")
        self.assertEqual(err, "")

    def test_list_is_sorted_after_add_with_number(self):
        run_cli("add", "-n", "5", "a")
        run_cli("add", "-n", "2", "b")
        run_cli("add", "-n", "9", "c")
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 2. b\n[ ] 5. a\n[ ] 9. c\n")

    def test_add_after_deleting_the_only_task_3_starts_at_1(self):
        # Lista vacía tras borrar la única tarea (la 3): el add sin -n vuelve al 1.
        self.save_tasks({"id": 3, "text": "pan", "done": False})
        code, _, err = run_cli("delete", "3")
        self.assertEqual(code, 0, err)
        code, out, err = run_cli("add", "Nueva")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: Nueva\n")
        self.assertEqual(err, "")

    def test_add_after_deleting_all_then_add_number_gives_lowest_free_id(self):
        # Al vaciar la lista, add -n 3 deja la 3 y el add sin -n vuelve a usar el 1.
        run_cli("add", "uno")
        run_cli("add", "dos")
        code, out, err = run_cli("delete", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "-n", "3", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 3 añadida: x\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "y")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 añadida: y\n")
        self.assertEqual(err, "")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [1, 3])
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. y\n[ ] 3. x\n")
        self.assertEqual(err, "")


class FullListCliTests(CliTestCase):
    """Lista llena: 100 tareas es el tope. add sin -n da error sin ayuda y no toca el archivo."""

    def test_add_with_100_tasks_prints_full_error_without_help_and_keeps_file_byte_for_byte(self):
        self.save_numbered_tasks(100)
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "b")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        # Solo la línea de error: sin "uso:" ni lista de comandos debajo.
        self.assertEqual(err, FULL_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_delete_50_then_add_gives_50(self):
        self.save_numbered_tasks(100)
        code, _, err = run_cli("delete", "50")
        self.assertEqual(code, 0, err)
        code, out, err = run_cli("add", "nueva")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 50 añadida: nueva\n")
        self.assertEqual(err, "")

    def test_after_deleting_50_and_adding_again_the_next_add_fails(self):
        # Tras borrar la 50 y volver a añadir, la lista vuelve a 100 y el siguiente add da la lista llena.
        self.save_numbered_tasks(100)
        code, _, err = run_cli("delete", "50")
        self.assertEqual(code, 0, err)
        code, out, err = run_cli("add", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 50 añadida: x\n")
        self.assertEqual(err, "")
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "y")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, FULL_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_99_tasks_takes_100_and_the_next_add_fails(self):
        self.save_numbered_tasks(99)
        code, out, _ = run_cli("add", "x")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 100 añadida: x\n")
        code, out, err = run_cli("add", "y")
        self.assertEqual(code, 1)
        self.assertEqual(err, FULL_MESSAGE)

    def test_add_with_number_of_an_existing_id_on_full_list_says_it_already_exists(self):
        self.save_numbered_tasks(100)
        before = self.read_raw_bytes()
        code, out, err = run_cli("add", "-n", "50", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "Error: ya existe la tarea 50.\n")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_add_with_number_101_on_full_list_prints_range_error(self):
        self.save_numbered_tasks(100)
        code, out, err = run_cli("add", "-n", "101", "x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "101")

    def test_list_with_100_tasks_prints_all_of_them_in_order(self):
        self.save_numbered_tasks(100)
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        lines = out.splitlines()
        self.assertEqual(len(lines), 100)
        self.assertEqual(lines[0], "[ ] 1. t1")
        self.assertEqual(lines[-1], "[ ] 100. t100")


class FullListWithNumberCliTests(CliTestCase):
    """Con la lista llena, add -n y delete siguen funcionando dentro de 1..100."""

    def test_add_with_number_and_delete_still_work_on_full_list(self):
        self.save_numbered_tasks(100)
        code, out, err = run_cli("add", "b")
        self.assertEqual(code, 1)
        self.assertEqual(err, FULL_MESSAGE)
        code, out, err = run_cli("delete", "100")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 100 borrada: t100\n")
        self.assertEqual(err, "")
        code, out, err = run_cli("add", "-n", "100", "c")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 100 añadida: c\n")
        self.assertEqual(err, "")

    def test_delete_of_id_100_then_done_on_it_reports_missing_task(self):
        self.save_numbered_tasks(100)
        run_cli("delete", "100")
        code, out, err = run_cli("done", "100")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 100)

    def test_done_100_on_a_list_without_it_reports_missing_task_not_range_error(self):
        # 100 es un id válido: si no existe, es "no existe la tarea 100.", no un error de rango.
        self.save_numbered_tasks(99)
        code, out, err = run_cli("done", "100")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 100)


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
        assert_file_error(self, err, CORRUPT_MESSAGE)

    def test_list_with_wrong_structure_prints_error_and_returns_1(self):
        original = b"[]"
        self.write_raw(original)
        code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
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
        assert_file_error(self, err, CORRUPT_MESSAGE)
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
        assert_file_error(self, err, CORRUPT_MESSAGE)

    def test_list_pending_with_corrupt_file_does_not_modify_it(self):
        original = b"[]"
        self.write_raw(original)
        run_cli("list", "--pending")
        self.assertEqual(self.read_raw_bytes(), original)


class DoneCommandTests(CliTestCase):
    def test_done_marks_task_and_prints_confirmation_with_returns_0(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: Comprar pan\n")
        self.assertEqual(err, "")
        self.assertTrue(storage.load()["tasks"][0]["done"])

    def test_done_leaves_other_tasks_untouched(self):
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": False},
        )
        run_cli("done", "2")
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[ ] 1. Comprar pan\n[x] 2. Llamar a Ana\n")

    def test_done_keeps_accents_and_emojis_in_output(self):
        self.save_tasks({"id": 1, "text": "Mañana café 🛒", "done": False})
        code, out, _ = run_cli("done", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: Mañana café 🛒\n")

    def test_done_on_already_done_task_prints_notice_and_returns_0(self):
        # Es un aviso, no un error: código 0 y sin ayuda en stderr.
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\n")
        self.assertEqual(err, "")

    def test_done_on_already_done_task_does_not_rewrite_the_file(self):
        # Doble comprobación: el archivo está en formato compacto (que storage.save no genera)
        # y save es un espía que ejecuta el real. Si cli guardara, assert_not_called fallaría
        # y además los bytes pasarían del formato compacto a la sangría de 2 espacios.
        self.write_compact_tasks({"id": 1, "text": "Comprar pan", "done": True})
        before = self.read_raw_bytes()
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, out, _ = run_cli("done", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\n")
        save.assert_not_called()
        self.assertEqual(self.read_raw_bytes(), before)

    def test_done_with_huge_id_prints_range_error_and_keeps_file(self):
        # El id tiene miles de dígitos: error de rango recortado, sin traceback ni ayuda.
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("done", HUGE_ID)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, HUGE_ID_SHOWN)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_done_with_19_digit_id_prints_range_error_not_missing_task(self):
        # 19 dígitos está bien escrito pero fuera de 1..100: error de rango, no "no existe".
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("done", "1" * 19)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "1" * 19)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_done_150_prints_range_error_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("done", "150")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "150")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_done_150_with_corrupt_file_reports_range_error_without_reading_it(self):
        # Ningún id es válido (150 está fuera de rango): no se lee el archivo, así que gana el error de rango.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("done", "150")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "150")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_done_100_missing_prints_missing_task_error(self):
        # 100 está dentro del rango: si no existe, es "no existe la tarea 100.".
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        code, out, err = run_cli("done", "100")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 100)

    def test_done_missing_task_prints_error_and_returns_1(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("done", "99")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 99)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_done_on_missing_file_reports_missing_task_and_creates_nothing(self):
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 1)
        self.assertFalse(os.path.exists(self.path))

    def test_done_with_corrupt_file_prints_corrupt_error_and_keeps_file(self):
        original = b"{esto no es json"
        self.write_raw(original)
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_done_with_invalid_id_and_corrupt_file_reports_id_error_first(self):
        # El id se valida antes de leer: gana el error de id, y el archivo no se toca.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("done", "abc")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_done_with_invalid_id_and_missing_folder_reports_id_error_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("done", "abc")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")

    def test_done_with_valid_id_and_missing_folder_reports_read_error_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("done", "1")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: la carpeta no existe." % path)

    def test_done_with_invalid_ids_returns_1_and_does_not_modify_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        for raw in INVALID_IDS:
            with self.subTest(id=raw):
                code, out, err = run_cli("done", raw)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_id_error(self, err, raw)
                self.assertEqual(self.read_raw_bytes(), before)

    def test_done_without_id_prints_id_error_and_returns_1(self):
        # Lo que llega cuando PowerShell 5.1 pierde el "" de `todo done ""`.
        code, out, err = run_cli("done")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "el id tiene que ser un número positivo.")

    def test_done_with_two_ids_marks_both_and_returns_0(self):
        # Desde la versión con varios ids, "done 1 2" es válido: se completan las dos.
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False},
                        {"id": 2, "text": "Llamar a Ana", "done": False})
        code, out, err = run_cli("done", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: Comprar pan\nTarea 2 completada: Llamar a Ana\n")
        self.assertEqual(err, "")
        self.assertEqual([t["done"] for t in storage.load()["tasks"]], [True, True])

    def test_done_help_prints_usage_of_done_and_returns_0(self):
        code, out, err = run_cli("done", "--help")
        self.assertEqual(code, 0)
        self.assertIn("uso: todo done [-h] [id ...]", out)
        self.assertEqual(err, "")


class UndoneCommandTests(CliTestCase):
    def test_undone_marks_task_pending_and_prints_confirmation_returns_0(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        code, out, err = run_cli("undone", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 marcada como pendiente: Comprar pan\n")
        self.assertEqual(err, "")
        self.assertFalse(storage.load()["tasks"][0]["done"])

    def test_undone_on_pending_task_prints_notice_and_returns_0(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        code, out, err = run_cli("undone", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba pendiente.\n")
        self.assertEqual(err, "")

    def test_undone_on_pending_task_does_not_rewrite_the_file(self):
        # Doble comprobación: el archivo está en formato compacto (que storage.save no genera)
        # y save es un espía que ejecuta el real. Si cli guardara, assert_not_called fallaría
        # y además los bytes pasarían del formato compacto a la sangría de 2 espacios.
        self.write_compact_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, out, _ = run_cli("undone", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba pendiente.\n")
        save.assert_not_called()
        self.assertEqual(self.read_raw_bytes(), before)

    def test_undone_with_huge_id_prints_range_error_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        before = self.read_raw_bytes()
        code, out, err = run_cli("undone", HUGE_ID)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, HUGE_ID_SHOWN)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_undone_101_prints_range_error_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        before = self.read_raw_bytes()
        code, out, err = run_cli("undone", "101")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, "101")
        self.assertEqual(self.read_raw_bytes(), before)

    def test_undone_with_invalid_id_and_corrupt_file_reports_id_error_first(self):
        # Igual que en done: el id se valida antes de leer, así que gana su error.
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("undone", "abc")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_undone_missing_task_prints_error_and_returns_1(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        before = self.read_raw_bytes()
        code, out, err = run_cli("undone", "7")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 7)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_undone_with_invalid_ids_returns_1_and_does_not_modify_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": True})
        before = self.read_raw_bytes()
        for raw in INVALID_IDS:
            with self.subTest(id=raw):
                code, out, err = run_cli("undone", raw)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_id_error(self, err, raw)
                self.assertEqual(self.read_raw_bytes(), before)

    def test_undone_with_corrupt_file_prints_corrupt_error_and_keeps_file(self):
        original = b"[]"
        self.write_raw(original)
        code, out, err = run_cli("undone", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)


class DeleteCommandTests(CliTestCase):
    def test_delete_removes_task_and_prints_confirmation_returns_0(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        code, out, err = run_cli("delete", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 borrada: Comprar pan\n")
        self.assertEqual(err, "")
        self.assertEqual(storage.load()["tasks"], [])

    def test_delete_keeps_the_other_tasks(self):
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
        )
        run_cli("delete", "1")
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[x] 2. Llamar a Ana\n")

    def test_add_after_delete_reuses_the_deleted_id_when_it_is_the_lowest_free(self):
        # Política actual: el add sin -n usa el menor id libre, así que el 2 borrado vuelve a salir.
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": False},
        )
        run_cli("delete", "2")
        code, out, _ = run_cli("add", "Pagar la luz")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: Pagar la luz\n")

    def test_done_with_the_old_id_acts_on_the_new_task_that_reused_it(self):
        # Riesgo aceptado de la decisión de ids: el done con el id antiguo toca la tarea nueva.
        self.save_tasks(
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": False},
        )
        run_cli("delete", "2")
        code, out, _ = run_cli("add", "Pagar la luz")
        self.assertEqual(out, "Tarea 2 añadida: Pagar la luz\n")
        code, out, err = run_cli("done", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 completada: Pagar la luz\n")
        self.assertEqual(err, "")

    def test_delete_does_not_write_next_id_to_the_file(self):
        # next_id ya no existe: después de borrar, el archivo no lo tiene.
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        code, _, err = run_cli("delete", "1")
        self.assertEqual(code, 0, err)
        with open(self.path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved, {"tasks": []})

    def test_delete_then_done_on_same_id_reports_missing_task(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        run_cli("delete", "1")
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 1)

    def test_delete_missing_task_prints_error_and_returns_1(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("delete", "5")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 5)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_delete_on_missing_file_reports_missing_task_and_creates_nothing(self):
        code, out, err = run_cli("delete", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_task_missing(self, err, 1)
        self.assertFalse(os.path.exists(self.path))

    def test_delete_with_invalid_ids_returns_1_and_does_not_modify_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        for raw in INVALID_IDS:
            with self.subTest(id=raw):
                code, out, err = run_cli("delete", raw)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_id_error(self, err, raw)
                self.assertEqual(self.read_raw_bytes(), before)

    def test_delete_with_huge_id_prints_range_error_and_keeps_file(self):
        self.save_tasks({"id": 1, "text": "Comprar pan", "done": False})
        before = self.read_raw_bytes()
        code, out, err = run_cli("delete", HUGE_ID)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_range_error(self, err, HUGE_ID_SHOWN)
        self.assertEqual(self.read_raw_bytes(), before)

    def test_delete_with_invalid_id_and_corrupt_file_reports_id_error_first(self):
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("delete", "0")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "0")
        self.assertEqual(self.read_raw_bytes(), original)

    def test_delete_with_valid_id_and_corrupt_file_keeps_file(self):
        original = b"[]"
        self.write_raw(original)
        code, out, err = run_cli("delete", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_delete_with_invalid_id_and_missing_folder_reports_id_error_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("delete", "abc")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")

    def test_delete_help_prints_usage_of_delete_and_returns_0(self):
        code, out, err = run_cli("delete", "--help")
        self.assertEqual(code, 0)
        self.assertIn("uso: todo delete [-h] [id ...]", out)
        self.assertEqual(err, "")


class UsageErrorTests(CliTestCase):
    def test_no_command_starts_stderr_with_missing_command_error(self):
        code, out, err = run_cli()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "falta el comando.")

    def test_unknown_command_prints_error_and_returns_1(self):
        code, out, err = run_cli("borrar", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")

    def test_add_with_unknown_option_prints_usage_error_and_returns_1(self):
        # El error de un subcomando muestra la ayuda GENERAL, no la de add.
        code, out, err = run_cli("add", "--x")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "comando o argumentos no válidos.")

    def test_general_help_lists_all_five_commands_and_returns_0(self):
        code, out, err = run_cli("--help")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        for name in ALL_COMMANDS:
            self.assertIn("\n    %s " % name, out)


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
        # Mismo ancho de ayuda que en run_cli: la salida no depende de la terminal.
        env["COLUMNS"] = TERMINAL_COLUMNS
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

    def test_done_and_delete_with_emoji_work_in_subprocess(self):
        code, out, err = self.run_module("add", "Comprar 🛒 pan 🍞")
        self.assertEqual(code, 0, err)

        code, out, err = self.run_module("done", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "Tarea 1 completada: Comprar 🛒 pan 🍞\n")
        self.assertEqual(err, "")

        code, out, err = self.run_module("list")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "[x] 1. Comprar 🛒 pan 🍞\n")

        code, out, err = self.run_module("delete", "1")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "Tarea 1 borrada: Comprar 🛒 pan 🍞\n")
        self.assertEqual(err, "")

        code, out, err = self.run_module("list")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "No hay tareas.\n")

    def test_help_in_subprocess_lists_all_commands_and_returns_0(self):
        code, out, err = self.run_module("--help")
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        for name in ALL_COMMANDS:
            self.assertIn("\n    %s " % name, out)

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
        assert_error(self, err, "la tarea no puede estar vacía.")

    def test_add_without_text_in_subprocess_returns_1_with_empty_text_error(self):
        code, out, err = self.run_module("add")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "la tarea no puede estar vacía.")
        self.assertFalse(os.path.exists(self.path))

    def test_glued_number_option_in_subprocess_returns_1_and_creates_nothing(self):
        code, out, err = self.run_module("add", "-nota")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith("Error: comando o argumentos no válidos.\n\nuso: todo"), err)
        self.assertFalse(os.path.exists(self.path))

    def test_list_corrupt_file_in_subprocess_returns_1_and_keeps_file(self):
        original = b"{esto no es json"
        self.write_raw(original)
        code, out, err = self.run_module("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_no_command_in_subprocess_prints_help_and_missing_command_error(self):
        code, out, err = self.run_module()
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_error(self, err, "falta el comando.")

    def test_list_with_missing_folder_in_subprocess_returns_1_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        self.path = os.path.join(folder, "tasks.json")
        code, out, err = self.run_module("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: la carpeta no existe." % self.path)
        self.assertFalse(os.path.exists(folder))

    def test_delete_several_ids_with_one_invalid_in_subprocess_prints_in_order_and_returns_1(self):
        # Orden y canales reales: las dos líneas de borrado van por stdout y el error por stderr.
        storage.save({"tasks": [
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 3, "text": "Pagar la luz", "done": False},
        ]})
        code, out, err = self.run_module("delete", "1", "abc", "3")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 borrada: Comprar pan\nTarea 3 borrada: Pagar la luz\n")
        self.assertEqual(err, "Error: el id tiene que ser un número positivo: abc\n")
        self.assertEqual(storage.load()["tasks"], [])

    def test_delete_mixed_ids_keeps_order_when_stdout_and_stderr_share_one_pipe(self):
        # Con 2>&1 (mismo destino) las líneas deben salir en el orden de los ids:
        # cli vacía stdout antes de cada error. Sin eso, el error saldría antes que los éxitos.
        storage.save({"tasks": [
            {"id": 1, "text": "uno", "done": False},
            {"id": 3, "text": "tres", "done": False},
        ]})
        env = {k: v for k, v in os.environ.items()
               if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
        env["TODO_FILE"] = self.path
        env["COLUMNS"] = TERMINAL_COLUMNS
        result = subprocess.run(
            [sys.executable, "-m", "todo", "delete", "1", "abc", "3"],
            cwd=PROJECT_ROOT, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=60,
        )
        merged = result.stdout.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(merged,
                         "Tarea 1 borrada: uno\n"
                         "Error: el id tiene que ser un número positivo: abc\n"
                         "Tarea 3 borrada: tres\n")
        self.assertEqual(storage.load()["tasks"], [])


class DiskReadErrorCliTests(CliTestCase):
    def test_list_with_missing_folder_prints_read_error_and_returns_1(self):
        path = os.path.join(self._tmpdir.name, "no_existe", "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: la carpeta no existe." % path)

    def test_add_with_missing_folder_prints_read_error_and_creates_nothing(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("add", "Comprar pan")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: la carpeta no existe." % path)

    def test_list_when_todo_file_is_a_folder_prints_error_and_returns_1(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            code, out, err = run_cli("list")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: es una carpeta, no un archivo."
                          % self._tmpdir.name)

    def test_add_when_todo_file_is_a_folder_prints_error_and_returns_1(self):
        with mock.patch.dict(os.environ, {"TODO_FILE": self._tmpdir.name}):
            code, out, err = run_cli("add", "Comprar pan")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: es una carpeta, no un archivo."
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
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)

    def test_add_when_replace_fails_keeps_original_file_and_no_tmp(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            run_cli("add", "nueva")
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_done_when_replace_fails_prints_write_error_and_keeps_original_file(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("done", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)

    def test_done_with_lone_surrogate_text_prints_invalid_characters_error_and_keeps_file(self):
        # El escape \ud800 va escrito a mano en el JSON: al cargarse da un sustituto suelto,
        # que no se puede guardar en UTF-8. El archivo debe quedar exactamente como estaba.
        self.write_raw(r'{"tasks":[{"id":1,"text":"\ud800","done":false}]}')
        original = self.read_raw_bytes()
        code, out, err = run_cli("done", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err,
                          "no se puede guardar en %s: el texto tiene caracteres no válidos."
                          % self.path)
        self.assertEqual(self.read_raw_bytes(), original)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_undone_when_replace_fails_prints_write_error_and_keeps_original_file(self):
        # Primero se completa la tarea (con el guardado real) para que undone tenga algo que escribir.
        code, _, err = run_cli("done", "1")
        self.assertEqual(code, 0, err)
        completed_bytes = self.read_raw_bytes()
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("undone", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), completed_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_delete_when_replace_fails_prints_write_error_and_keeps_original_file(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("delete", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))


class StrictValidationCliTests(CliTestCase):
    """Archivos dañados: id fuera de 1..100, ids repetidos, o más de 100 tareas.

    Todos dan "tasks.json está dañado." sin ayuda y sin sobrescribir el archivo.
    """

    TOO_MANY_TASKS = json.dumps({"tasks": [
        {"id": i, "text": "t", "done": False} for i in range(1, 102)]})

    INVALID_FILES = {
        "task id zero": '{"tasks": [{"id": 0, "text": "pan", "done": false}]}',
        "negative task id": '{"tasks": [{"id": -1, "text": "pan", "done": false}]}',
        "task id 101": '{"tasks": [{"id": 101, "text": "pan", "done": false}]}',
        "bool task id": '{"tasks": [{"id": true, "text": "pan", "done": false}]}',
        "duplicate task ids": ('{"tasks": ['
                               '{"id": 1, "text": "pan", "done": false}, '
                               '{"id": 1, "text": "leche", "done": true}]}'),
        "101 tasks": TOO_MANY_TASKS,
        "float task id": '{"tasks": [{"id": 1.0, "text": "pan", "done": false}]}',
        "string task id": '{"tasks": [{"id": "1", "text": "pan", "done": false}]}',
        "task that is not an object": '{"tasks": ["pan"]}',
        "extremely nested json": "[" * 100000,
    }

    def test_list_add_and_done_reject_invalid_files_and_do_not_modify_them(self):
        # subTest: si un caso falla, el informe dice cuál era.
        commands = (("list",), ("add", "nueva"), ("done", "1"))
        for label, raw in self.INVALID_FILES.items():
            for command in commands:
                with self.subTest(case=label, command=command[0]):
                    original = raw.encode("utf-8")
                    self.write_raw(original)
                    code, out, err = run_cli(*command)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    assert_file_error(self, err, CORRUPT_MESSAGE)
                    self.assertEqual(self.read_raw_bytes(), original)

    def test_undone_and_delete_reject_invalid_files_and_keep_their_bytes(self):
        # undone y delete también escriben: no pueden sobrescribir un archivo dañado.
        commands = (("undone", "1"), ("undone", "1", "2"), ("delete", "1"), ("delete", "1", "2"))
        for label, raw in self.INVALID_FILES.items():
            for command in commands:
                with self.subTest(case=label, command=command):
                    original = raw.encode("utf-8")
                    self.write_raw(original)
                    code, out, err = run_cli(*command)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    assert_file_error(self, err, CORRUPT_MESSAGE)
                    self.assertEqual(self.read_raw_bytes(), original)

    def test_every_command_rejects_non_utf8_file_and_keeps_its_bytes(self):
        # Un archivo que no es UTF-8 es dañado para todos los comandos, y no se sobrescribe.
        original = b"\xff\xfe\x00\x81 basura"
        commands = (("list",), ("add", "nueva"), ("done", "1", "2"),
                    ("undone", "1"), ("delete", "1"))
        for command in commands:
            with self.subTest(command=command):
                self.write_raw(original)
                code, out, err = run_cli(*command)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_file_error(self, err, CORRUPT_MESSAGE)
                self.assertEqual(self.read_raw_bytes(), original)


class LegacyNextIdAndOrderCliTests(CliTestCase):
    """Compatibilidad con archivos antiguos (next_id) y orden de las tareas en el archivo."""

    def test_list_accepts_next_id_of_any_value_and_keeps_the_bytes(self):
        # next_id ya no se valida: ni 0, ni negativo, ni texto hacen el archivo dañado.
        for value in ("0", "-3", '"x"', "null", "100000000000000000000000"):
            with self.subTest(next_id=value):
                original = ('{"next_id": %s, "tasks": [{"id": 1, "text": "pan", "done": false}]}'
                            % value).encode("utf-8")
                self.write_raw(original)
                code, out, err = run_cli("list")
                self.assertEqual(code, 0)
                self.assertEqual(out, "[ ] 1. pan\n")
                self.assertEqual(err, "")
                self.assertEqual(self.read_raw_bytes(), original)

    def test_legacy_file_with_next_id_is_saved_without_it_after_add(self):
        self.write_raw('{"next_id": 9, "tasks": [{"id": 1, "text": "pan", "done": false}]}')
        code, out, err = run_cli("add", "leche")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "Tarea 2 añadida: leche\n")
        with open(self.path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved, {"tasks": [
            {"id": 1, "text": "pan", "done": False},
            {"id": 2, "text": "leche", "done": False},
        ]})

    def test_list_shows_an_unsorted_file_sorted_by_id(self):
        self.write_raw('{"tasks": ['
                       '{"id": 3, "text": "tres", "done": false}, '
                       '{"id": 1, "text": "uno", "done": true}, '
                       '{"id": 2, "text": "dos", "done": false}]}')
        code, out, err = run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out, "[x] 1. uno\n[ ] 2. dos\n[ ] 3. tres\n")
        self.assertEqual(err, "")

    def test_add_on_an_unsorted_file_saves_the_list_sorted(self):
        self.write_raw('{"tasks": ['
                       '{"id": 3, "text": "tres", "done": false}, '
                       '{"id": 1, "text": "uno", "done": false}]}')
        code, out, _ = run_cli("add", "-n", "2", "dos")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 2 añadida: dos\n")
        with open(self.path, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual([t["id"] for t in saved["tasks"]], [1, 2, 3])


class MultipleIdsTests(CliTestCase):
    """done, undone y delete con varios ids: separadores, repetidos, avisos y errores en lote."""

    def setUp(self):
        super().setUp()
        self.save_tasks(
            {"id": 1, "text": "uno", "done": False},
            {"id": 2, "text": "dos", "done": False},
            {"id": 3, "text": "tres", "done": False},
        )

    def states(self):
        return [t["done"] for t in storage.load()["tasks"]]

    def test_done_accepts_several_ids_separated_by_spaces(self):
        code, out, err = run_cli("done", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: uno\nTarea 2 completada: dos\n")
        self.assertEqual(err, "")
        self.assertEqual(self.states(), [True, True, False])

    def test_delete_accepts_several_ids_separated_by_commas(self):
        code, out, err = run_cli("delete", "1,2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 borrada: uno\nTarea 2 borrada: dos\n")
        self.assertEqual(err, "")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [3])

    def test_undone_accepts_comma_and_space_inside_one_argument(self):
        self.save_tasks(*[{"id": i, "text": t, "done": True}
                          for i, t in ((1, "uno"), (2, "dos"), (3, "tres"))])
        code, out, err = run_cli("undone", "1, 2 3")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 marcada como pendiente: uno\n"
                              "Tarea 2 marcada como pendiente: dos\n"
                              "Tarea 3 marcada como pendiente: tres\n")
        self.assertEqual(err, "")
        self.assertEqual(self.states(), [False, False, False])

    def test_delete_with_spaces_around_id_works(self):
        # " 1 " es inválido para parse_id, pero delete lo divide antes: aquí es válido.
        code, out, err = run_cli("delete", " 1 ")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 borrada: uno\n")
        self.assertEqual(err, "")

    def test_done_with_newline_after_id_works(self):
        # "1\n" tampoco es válido para parse_id (un $ lo aceptaría), pero aquí se divide antes.
        code, out, err = run_cli("done", "1\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: uno\n")
        self.assertEqual(err, "")

    def test_empty_pieces_between_separators_are_ignored(self):
        code, out, err = run_cli("delete", ",1,,2 ,")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 borrada: uno\nTarea 2 borrada: dos\n")
        self.assertEqual(err, "")

    def test_delete_accepts_every_separator_form_from_the_spec(self):
        # Mismos ids con distintos separadores: cada uno da su línea, en orden, y salida 0.
        expected = "Tarea 1 borrada: uno\nTarea 2 borrada: dos\nTarea 3 borrada: tres\n"
        for args in (("1", "2", "3"), ("1,2,3",), ("1, 2 3",)):
            with self.subTest(args=args):
                self.save_tasks(
                    {"id": 1, "text": "uno", "done": False},
                    {"id": 2, "text": "dos", "done": False},
                    {"id": 3, "text": "tres", "done": False},
                )
                code, out, err = run_cli("delete", *args)
                self.assertEqual(code, 0)
                self.assertEqual(out, expected)
                self.assertEqual(err, "")
                self.assertEqual(storage.load()["tasks"], [])

    def test_delete_accepts_quoted_ids_with_comma_and_space(self):
        code, out, err = run_cli("delete", "1, 2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 borrada: uno\nTarea 2 borrada: dos\n")
        self.assertEqual(err, "")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [3])

    def test_done_with_one_notice_and_one_completion_returns_0(self):
        self.save_tasks({"id": 1, "text": "uno", "done": True},
                        {"id": 2, "text": "dos", "done": False})
        code, out, err = run_cli("done", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\nTarea 2 completada: dos\n")
        self.assertEqual(err, "")
        self.assertEqual([t["done"] for t in storage.load()["tasks"]], [True, True])

    def test_delete_existing_and_missing_id_saves_the_deletion_of_the_existing_one(self):
        # "delete 1 99" con 1, 2 y 3: se borra la 1, sale el error de la 99 y se guarda el borrado.
        code, out, err = run_cli("delete", "1", "99")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 borrada: uno\n")
        self.assertEqual(err, "Error: no existe la tarea 99.\n")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [2, 3])

    def test_repeated_invalid_id_across_arguments_prints_one_error(self):
        code, out, err = run_cli("delete", "abc", "abc")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "abc")
        self.assertEqual(len(storage.load()["tasks"]), 3)

    def test_repeated_ids_are_processed_once(self):
        code, out, err = run_cli("done", "1", "1,1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 1 completada: uno\n")
        self.assertEqual(err, "")

    def test_repeated_done_id_prints_its_notice_once(self):
        self.save_tasks({"id": 1, "text": "uno", "done": True})
        code, out, err = run_cli("done", "1", "1")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\n")
        self.assertEqual(err, "")

    def test_ids_are_processed_in_argument_order(self):
        code, out, _ = run_cli("delete", "3", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Tarea 3 borrada: tres\nTarea 1 borrada: uno\nTarea 2 borrada: dos\n")

    def test_valid_invalid_and_missing_ids_print_in_order_and_return_1(self):
        code, out, err = run_cli("delete", "1", "abc", "9", "2")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 borrada: uno\nTarea 2 borrada: dos\n")
        self.assertEqual(err, "Error: el id tiene que ser un número positivo: abc\n"
                              "Error: no existe la tarea 9.\n")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [3])

    def test_delete_1_150_3_deletes_1_and_3_and_reports_the_range_error_for_150(self):
        # 150 está bien escrito pero fuera de 1..100: su error de rango sale en su sitio
        # y no impide borrar la 1 y la 3. Sale con 1 y el error no lleva ayuda.
        code, out, err = run_cli("delete", "1", "150", "3")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 borrada: uno\nTarea 3 borrada: tres\n")
        self.assertEqual(err, "Error: el id tiene que estar entre 1 y 100: 150\n")
        self.assertEqual([t["id"] for t in storage.load()["tasks"]], [2])

    def test_out_of_range_ids_in_a_batch_print_in_id_order_without_help(self):
        # El orden de líneas es el de los ids escritos, mezclando éxitos y errores de rango.
        code, out, err = run_cli("done", "101", "2", "100")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 2 completada: dos\n")
        self.assertEqual(err, "Error: el id tiene que estar entre 1 y 100: 101\n"
                              "Error: no existe la tarea 100.\n")

    def test_valid_ids_are_applied_even_when_another_id_fails(self):
        code, out, err = run_cli("done", "9", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 completada: uno\n")
        self.assertEqual(err, "Error: no existe la tarea 9.\n")
        self.assertEqual(self.states(), [True, False, False])

    def test_notice_and_error_in_one_batch_return_1(self):
        self.save_tasks({"id": 1, "text": "uno", "done": False},
                        {"id": 2, "text": "dos", "done": True},
                        {"id": 3, "text": "tres", "done": False})
        code, out, err = run_cli("done", "2", "9", "3")
        self.assertEqual(code, 1)
        self.assertEqual(out, "La tarea 2 ya estaba completada.\nTarea 3 completada: tres\n")
        self.assertEqual(err, "Error: no existe la tarea 9.\n")

    def test_done_with_only_notices_returns_0(self):
        self.save_tasks({"id": 1, "text": "uno", "done": True},
                        {"id": 2, "text": "dos", "done": True})
        code, out, err = run_cli("done", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\n"
                              "La tarea 2 ya estaba completada.\n")
        self.assertEqual(err, "")

    def test_undone_with_only_notices_returns_0(self):
        code, out, err = run_cli("undone", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(out, "La tarea 1 ya estaba pendiente.\n"
                              "La tarea 2 ya estaba pendiente.\n")
        self.assertEqual(err, "")

    def test_delete_missing_and_existing_ids_deletes_the_existing_one(self):
        code, out, err = run_cli("delete", "9", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 borrada: uno\n")
        self.assertEqual(err, "Error: no existe la tarea 9.\n")

    def test_only_separators_print_usage_error_with_help_and_keep_file(self):
        # Tras dividir no queda ningún id: error de uso con ayuda y archivo intacto.
        before = self.read_raw_bytes()
        for command, raw in (("done", ""), ("undone", ""), ("delete", ""),
                             ("delete", ","), ("delete", " "), ("done", " , ")):
            with self.subTest(command=command, raw=raw):
                code, out, err = run_cli(command, raw)
                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                assert_error(self, err, "el id tiene que ser un número positivo.")
                self.assertEqual(self.read_raw_bytes(), before)


class MultipleIdsFileTests(CliTestCase):
    """Varios ids y el archivo: un guardado al final, nada si no hay cambios, y errores de archivo."""

    def setUp(self):
        super().setUp()
        self.save_tasks(
            {"id": 1, "text": "uno", "done": False},
            {"id": 2, "text": "dos", "done": False},
            {"id": 3, "text": "tres", "done": False},
        )
        self.original_bytes = self.read_raw_bytes()

    def test_corrupt_file_with_one_valid_id_reports_only_the_file_error(self):
        # Hay un id con formato válido, así que se lee el archivo: sale su error y no el del id "abc".
        original = b"{bad"
        self.write_raw(original)
        code, out, err = run_cli("done", "abc", "1")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, CORRUPT_MESSAGE)
        self.assertEqual(self.read_raw_bytes(), original)

    def test_missing_folder_with_valid_and_invalid_ids_reports_read_error(self):
        folder = os.path.join(self._tmpdir.name, "no_existe")
        path = os.path.join(folder, "tasks.json")
        with mock.patch.dict(os.environ, {"TODO_FILE": path}):
            code, out, err = run_cli("delete", "1", "abc")
            self.assertFalse(os.path.exists(folder))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede leer %s: la carpeta no existe." % path)

    def test_several_ids_are_saved_once_with_delete(self):
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, _, _ = run_cli("delete", "1", "2", "3")
        self.assertEqual(code, 0)
        save.assert_called_once()
        self.assertEqual(storage.load()["tasks"], [])

    def test_repeated_ids_are_saved_once_with_done(self):
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, _, _ = run_cli("done", "1", "1", "2")
        self.assertEqual(code, 0)
        save.assert_called_once()

    def test_no_save_when_only_notices_and_errors(self):
        self.write_compact_tasks({"id": 1, "text": "uno", "done": True})
        before = self.read_raw_bytes()
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, out, err = run_cli("done", "1", "9", "abc")
        self.assertEqual(code, 1)
        self.assertEqual(out, "La tarea 1 ya estaba completada.\n")
        save.assert_not_called()
        self.assertEqual(self.read_raw_bytes(), before)

    def test_no_save_when_all_ids_are_missing(self):
        with mock.patch("todo.storage.save", wraps=storage.save) as save:
            code, out, err = run_cli("delete", "8", "9")
        self.assertEqual(code, 1)
        save.assert_not_called()
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)

    def test_success_lines_are_printed_only_after_saving(self):
        # Al guardar todavía no debe haber nada en stdout: las líneas de éxito van después.
        stdout_at_save = []
        real_save = storage.save

        def save_and_record(data):
            # Dentro de run_cli, sys.stdout es el StringIO donde se captura la salida.
            stdout_at_save.append(sys.stdout.getvalue())
            real_save(data)

        with mock.patch("todo.storage.save", side_effect=save_and_record):
            code, out, _ = run_cli("done", "1", "2")
        self.assertEqual(code, 0)
        self.assertEqual(stdout_at_save, [""])
        self.assertEqual(out, "Tarea 1 completada: uno\nTarea 2 completada: dos\n")

    def test_failed_save_with_several_ids_prints_only_the_write_error_and_keeps_file(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("done", "1", "2")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_failed_save_on_delete_several_ids_keeps_every_task(self):
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("delete", "1", "2", "3")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_failed_save_hides_the_missing_id_error_too(self):
        # Si el guardado falla, no se muestra ni el aviso ni el error de un id inexistente.
        with mock.patch("todo.storage.os.replace",
                        side_effect=PermissionError(13, "Permission denied")):
            code, out, err = run_cli("done", "1", "9")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_file_error(self, err, "no se puede guardar en %s: permiso denegado." % self.path)
        self.assertEqual(self.read_raw_bytes(), self.original_bytes)


class LongInvalidIdTests(CliTestCase):
    """El valor de un id mal escrito se recorta a 20 caracteres y, si era más largo, añade "…"."""

    def test_id_of_20_characters_is_shown_in_full(self):
        code, out, err = run_cli("done", "a" * 20)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "a" * 20)

    def test_id_of_21_characters_is_cut_to_20_and_an_ellipsis(self):
        code, out, err = run_cli("delete", "a" * 21)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        assert_id_error(self, err, "a" * 20 + "…")

    def test_long_invalid_id_in_a_batch_is_cut_too(self):
        self.save_tasks({"id": 1, "text": "uno", "done": True})
        code, out, err = run_cli("undone", "1", "b" * 30)
        self.assertEqual(code, 1)
        self.assertEqual(out, "Tarea 1 marcada como pendiente: uno\n")
        assert_id_error(self, err, "b" * 20 + "…")


class IdHelpTests(CliTestCase):
    """La ayuda de done, undone y delete describe varios ids; la de add, la opción -n."""

    def test_undone_help_prints_usage_of_undone_and_returns_0(self):
        code, out, err = run_cli("undone", "--help")
        self.assertEqual(code, 0)
        self.assertIn("uso: todo undone [-h] [id ...]", out)
        self.assertEqual(err, "")

    def test_id_help_of_done_undone_and_delete_describes_several_ids(self):
        for command in ("done", "undone", "delete"):
            with self.subTest(command=command):
                code, out, err = run_cli(command, "--help")
                self.assertEqual(code, 0)
                self.assertIn("uno o varios números de tarea, separados por espacios o comas", out)
                self.assertEqual(err, "")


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
