"""Tests de todo.core: lógica pura, sin disco ni print.

Los datos se construyen en memoria (diccionarios), así que estos tests
no dependen de ningún archivo y no pueden tocar el tasks.json real.
"""
import contextlib
import copy
import io
import unittest

from todo import core


def make_data(tasks=None):
    # Sin next_id: ese campo ya no existe. El id nuevo sale de los ids libres de la lista.
    return {"tasks": tasks if tasks is not None else []}


def full_list():
    """Lista con las 100 tareas (ids 1..100): el tope de MAX_TASKS."""
    return make_data([{"id": i, "text": "t%d" % i, "done": False}
                      for i in range(1, 101)])


class MaxTasksTests(unittest.TestCase):
    def test_max_tasks_is_100(self):
        # El límite de cantidad y el de ids son el mismo número: si cambia, cambian los mensajes.
        self.assertEqual(core.MAX_TASKS, 100)


class AddTaskTests(unittest.TestCase):
    def test_first_added_task_gets_id_1(self):
        data = core.new_data()
        task = core.add_task(data, "Comprar pan")
        self.assertEqual(task["id"], 1)
        self.assertEqual(task["text"], "Comprar pan")
        self.assertFalse(task["done"])
        self.assertEqual(data["tasks"], [task])

    def test_added_tasks_get_the_lowest_free_ids_in_order(self):
        data = core.new_data()
        core.add_task(data, "uno")
        core.add_task(data, "dos")
        task = core.add_task(data, "tres")
        self.assertEqual(task["id"], 3)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 2, 3])

    def test_new_data_is_an_empty_task_list_without_next_id(self):
        self.assertEqual(core.new_data(), {"tasks": []})

    def test_add_does_not_create_next_id(self):
        # next_id ya no existe: ni al añadir ni al crear la lista.
        data = core.new_data()
        core.add_task(data, "uno")
        self.assertEqual(data, {"tasks": [{"id": 1, "text": "uno", "done": False}]})

    def test_add_reuses_lowest_free_id_after_delete(self):
        # Con 1-4, al borrar la 2 el siguiente add tiene que dar 2 (el menor id libre).
        data = make_data([{"id": i, "text": "t%d" % i, "done": False} for i in range(1, 5)])
        core.delete_task(data, 2)
        task = core.add_task(data, "nueva")
        self.assertEqual(task["id"], 2)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 2, 3, 4])

    def test_two_adds_after_deleting_1_and_3_give_1_then_3(self):
        data = make_data([{"id": i, "text": "t%d" % i, "done": False} for i in range(1, 5)])
        core.delete_task(data, 1)
        core.delete_task(data, 3)
        self.assertEqual(core.add_task(data, "x")["id"], 1)
        self.assertEqual(core.add_task(data, "y")["id"], 3)

    def test_list_stays_sorted_when_a_gap_is_filled(self):
        data = core.new_data()
        core.add_task(data, "a")
        core.add_task(data, "b")
        core.add_task(data, "c")
        core.delete_task(data, 2)
        core.add_task(data, "d")
        self.assertEqual([(t["id"], t["text"]) for t in data["tasks"]],
                         [(1, "a"), (2, "d"), (3, "c")])

    def test_surrounding_spaces_are_removed_from_text(self):
        data = core.new_data()
        task = core.add_task(data, "  pan  ")
        self.assertEqual(task["text"], "pan")
        self.assertEqual(data["tasks"][0]["text"], "pan")

    def test_accents_and_emojis_are_kept_in_text(self):
        data = core.new_data()
        task = core.add_task(data, "  Mañana café 🛒  ")
        self.assertEqual(task["text"], "Mañana café 🛒")

    def test_empty_text_raises_todo_error_and_leaves_data_unchanged(self):
        data = core.new_data()
        with self.assertRaises(core.TodoError) as ctx:
            core.add_task(data, "")
        self.assertEqual(str(ctx.exception), "la tarea no puede estar vacía.")
        self.assertEqual(data, core.new_data())

    def test_text_with_only_spaces_raises_todo_error(self):
        data = core.new_data()
        with self.assertRaises(core.TodoError):
            core.add_task(data, "   ")
        self.assertEqual(data, core.new_data())

    def test_text_with_only_tabs_and_newlines_raises_todo_error(self):
        # strip() quita cualquier espacio en blanco, no solo el espacio normal.
        data = core.new_data()
        with self.assertRaises(core.TodoError):
            core.add_task(data, "\t \n ")
        self.assertEqual(data, core.new_data())

    def test_add_without_number_on_full_list_raises_id_error_and_leaves_data_unchanged(self):
        # Con 100 tareas no hay id libre: IdError (sin ayuda en cli) y data intacta.
        data = full_list()
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche")
        self.assertEqual(str(ctx.exception), "no se pueden crear más tareas: ya hay 100.")
        self.assertEqual(data, before)

    def test_add_without_number_takes_the_last_free_id_100(self):
        # Con 99 tareas, el único id libre es el 100: se usa sin dar error.
        data = make_data([{"id": i, "text": "t%d" % i, "done": False} for i in range(1, 100)])
        task = core.add_task(data, "última")
        self.assertEqual(task["id"], 100)
        self.assertEqual(len(data["tasks"]), 100)


class AddTaskNumberTests(unittest.TestCase):
    """add_task con number (add -n): el id lo elige el usuario, entre 1 y 100 y libre."""

    def test_number_that_is_free_becomes_the_id(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        task = core.add_task(data, "leche", 5)
        self.assertEqual(task["id"], 5)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 5])

    def test_number_of_an_existing_task_raises_id_error_and_leaves_data_unchanged(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche", 1)
        self.assertEqual(str(ctx.exception), "ya existe la tarea 1.")
        self.assertEqual(data, before)

    def test_number_is_inserted_in_id_order(self):
        # add -n no añade al final: la lista se mantiene ordenada por id.
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        core.add_task(data, "cinco", 5)
        core.add_task(data, "tres", 3)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 3, 5])

    def test_number_on_empty_list_is_used_as_is(self):
        data = core.new_data()
        task = core.add_task(data, "leche", 7)
        self.assertEqual(task["id"], 7)
        self.assertEqual([t["id"] for t in data["tasks"]], [7])

    def test_add_without_number_after_number_option_takes_lowest_free_id(self):
        # Tras -n 34 en una lista vacía, el siguiente add sin número usa el 1.
        data = core.new_data()
        core.add_task(data, "x", 34)
        task = core.add_task(data, "z")
        self.assertEqual(task["id"], 1)

    def test_number_100_is_accepted(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        task = core.add_task(data, "último", 100)
        self.assertEqual(task["id"], 100)

    def test_invalid_numbers_raise_positive_number_error_with_value_and_leave_data_unchanged(self):
        # 0 y negativos no son ids; True y False son bool (int en Python) y "5" es texto.
        # Ninguno es un entero entre 1 y 100, así que todos dan el mensaje de "número positivo"
        # con el valor en str(). El 101 tiene su propio test porque da el mensaje de rango.
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        cases = [
            (0, "0"),
            (-1, "-1"),
            (True, "True"),
            (False, "False"),
            ("5", "5"),
            (2.0, "2.0"),
        ]
        for number, shown in cases:
            with self.subTest(number=number):
                with self.assertRaises(core.IdError) as ctx:
                    core.add_task(data, "leche", number)
                self.assertEqual(str(ctx.exception),
                                 "el id tiene que ser un número positivo: %s" % shown)
                self.assertEqual(data, before)

    def test_number_above_max_raises_range_error_and_leaves_data_unchanged(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche", 101)
        self.assertEqual(str(ctx.exception), "el id tiene que estar entre 1 y 100: 101")
        self.assertEqual(data, before)

    def test_number_far_above_max_raises_range_error_with_the_value(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche", 10**18)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que estar entre 1 y 100: 1000000000000000000")
        self.assertEqual(data, before)

    def test_huge_number_above_max_shows_too_large_instead_of_its_digits(self):
        # 10**5000 tiene más de 256 bits: str() ni siquiera lo convierte (límite de dígitos
        # de Python), así que el mensaje pone "(demasiado grande)" en lugar del número.
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche", 10**5000)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que estar entre 1 y 100: (demasiado grande)")
        self.assertEqual(data, before)

    def test_huge_negative_number_shows_too_large_instead_of_its_digits(self):
        # Mismo caso por el lado negativo: sale como número no positivo, sin formatear el valor.
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        before = copy.deepcopy(data)
        with self.assertRaises(core.IdError) as ctx:
            core.add_task(data, "leche", -10**5000)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que ser un número positivo: (demasiado grande)")
        self.assertEqual(data, before)

    def test_result_of_add_with_number_passes_validate_data(self):
        data = core.new_data()
        core.add_task(data, "uno", 4)
        core.add_task(data, "dos", 2)
        task = core.add_task(data, "tres")
        self.assertEqual(task["id"], 1)
        self.assertIs(core.validate_data(data), data)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 2, 4])


class CleanTextTests(unittest.TestCase):
    """clean_text valida el texto antes de que add_task toque los datos."""

    def test_clean_text_strips_spaces(self):
        self.assertEqual(core.clean_text("  pan  "), "pan")

    def test_clean_text_rejects_empty_string(self):
        with self.assertRaises(core.TodoError):
            core.clean_text("")

    def test_clean_text_rejects_spaces_only(self):
        with self.assertRaises(core.TodoError):
            core.clean_text("   ")


class FilterTasksTests(unittest.TestCase):
    def setUp(self):
        self.data = make_data(tasks=[
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
        ])

    def test_filter_without_pending_only_returns_all_tasks(self):
        ids = [t["id"] for t in core.filter_tasks(self.data)]
        self.assertEqual(ids, [1, 2])

    def test_filter_pending_only_excludes_done_tasks(self):
        tasks = core.filter_tasks(self.data, pending_only=True)
        self.assertEqual([t["id"] for t in tasks], [1])

    def test_filter_pending_only_returns_empty_when_all_are_done(self):
        self.data["tasks"][0]["done"] = True
        self.assertEqual(core.filter_tasks(self.data, pending_only=True), [])

    def test_filter_on_empty_data_returns_empty_list(self):
        self.assertEqual(core.filter_tasks(core.new_data()), [])
        self.assertEqual(core.filter_tasks(core.new_data(), pending_only=True), [])


class CorruptDataTestCase(unittest.TestCase):
    """Base con la comprobación de dato dañado, compartida por las dos clases de validación.

    Un archivo con estructura incorrecta es un error de archivo (FileError), no de
    uso: cli lo muestra sin ayuda, porque escribir el comando de otra forma no lo arregla.
    """

    def assert_corrupt(self, data):
        with self.assertRaises(core.FileError) as ctx:
            core.validate_data(data)
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)


class ValidateDataTests(CorruptDataTestCase):
    def test_valid_data_is_returned_unchanged(self):
        # assertIs: validate_data devuelve el mismo objeto, no una copia.
        data = make_data(tasks=[
            {"id": 1, "text": "Comprar pan", "done": False},
            {"id": 2, "text": "Llamar a Ana", "done": True},
        ])
        self.assertIs(core.validate_data(data), data)

    def test_empty_valid_data_is_accepted(self):
        data = core.new_data()
        self.assertIs(core.validate_data(data), data)

    def test_list_at_top_level_is_corrupt(self):
        self.assert_corrupt([])

    def test_string_at_top_level_is_corrupt(self):
        self.assert_corrupt("tasks")

    def test_missing_tasks_is_corrupt(self):
        self.assert_corrupt({"next_id": 1})

    def test_tasks_not_a_list_is_corrupt(self):
        self.assert_corrupt({"tasks": {}})

    def test_data_without_next_id_is_accepted(self):
        # Ya no se exige next_id: su ausencia es lo normal con el formato actual.
        data = {"tasks": []}
        self.assertIs(core.validate_data(data), data)

    def test_next_id_of_any_value_is_ignored_and_removed(self):
        # Archivos antiguos: el valor de next_id no importa (ni 0, ni negativo, ni texto),
        # se descarta y el archivo sigue siendo válido.
        for value in (0, -3, "1", True, None, [1], 10**30):
            with self.subTest(next_id=value):
                data = {"next_id": value, "tasks": [
                    {"id": 1, "text": "pan", "done": False}]}
                self.assertIs(core.validate_data(data), data)
                self.assertNotIn("next_id", data)
                self.assertEqual(data["tasks"], [{"id": 1, "text": "pan", "done": False}])

    def test_task_that_is_not_an_object_is_corrupt(self):
        self.assert_corrupt({"tasks": ["Comprar pan"]})

    def test_task_without_text_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": 1, "done": False}]})

    def test_task_with_non_string_text_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": 1, "text": 42, "done": False}]})

    def test_task_with_non_boolean_done_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": 1, "text": "pan", "done": "no"}]})

    def test_task_with_string_id_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": "1", "text": "pan", "done": False}]})

    def test_task_with_bool_id_is_corrupt(self):
        # True vale 1 en Python: sin la comprobación aparte pasaría como id 1.
        self.assert_corrupt({"tasks": [{"id": True, "text": "pan", "done": False}]})

    def test_task_with_float_id_is_corrupt(self):
        # 1.0 vale lo mismo que 1, pero es un número decimal, no un id entero.
        self.assert_corrupt({"tasks": [{"id": 1.0, "text": "pan", "done": False}]})

    def test_task_with_huge_id_is_corrupt(self):
        # Entero válido, pero muy por encima de 100: no puede ser un id.
        self.assert_corrupt({"tasks": [{"id": 10**30, "text": "pan", "done": False}]})

    def test_more_than_100_tasks_is_corrupt(self):
        tasks = [{"id": i, "text": "t", "done": False} for i in range(1, 102)]
        self.assert_corrupt({"tasks": tasks})

    def test_exactly_100_tasks_is_accepted(self):
        data = full_list()
        self.assertIs(core.validate_data(data), data)

    def test_unsorted_tasks_are_sorted_by_id_when_validated(self):
        # Un archivo válido pero desordenado se ordena al cargar, para listar y guardar en orden.
        data = {"tasks": [
            {"id": 3, "text": "tres", "done": False},
            {"id": 1, "text": "uno", "done": False},
            {"id": 2, "text": "dos", "done": True},
        ]}
        core.validate_data(data)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 2, 3])


class StrictValidateDataTests(CorruptDataTestCase):
    """Reglas de validación más estrictas: rangos de ids (1..100) y ids repetidos."""

    def test_task_with_id_zero_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": 0, "text": "pan", "done": False}]})

    def test_task_with_negative_id_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": -1, "text": "pan", "done": False}]})

    def test_task_with_id_101_is_corrupt(self):
        self.assert_corrupt({"tasks": [{"id": 101, "text": "pan", "done": False}]})

    def test_task_with_id_100_is_accepted(self):
        data = {"tasks": [{"id": 100, "text": "pan", "done": False}]}
        self.assertIs(core.validate_data(data), data)

    def test_two_tasks_with_the_same_id_are_corrupt(self):
        self.assert_corrupt({"tasks": [
            {"id": 1, "text": "pan", "done": False},
            {"id": 1, "text": "leche", "done": True},
        ]})


class ParseIdTests(unittest.TestCase):
    """parse_id solo acepta decimales ASCII positivos sin ceros delante, y que estén entre 1 y 100."""

    def test_plain_positive_numbers_are_parsed_to_int(self):
        self.assertEqual(core.parse_id("1"), 1)
        self.assertEqual(core.parse_id("42"), 42)
        self.assertEqual(core.parse_id("100"), 100)

    def test_invalid_ids_raise_id_error_with_the_value_in_the_message(self):
        # Cada caso es una entrada de la tabla de la especificación. " 1 " y "1\n"
        # se rechazan a propósito: parse_id es estricto (strip() o $ los aceptarían).
        # Que sean válidos en done/undone/delete lo decide split_ids, antes de llegar aquí.
        invalid = ["abc", "0", "-1", "01", "+1", "1.5", " 1 ", "1\n", "１"]
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(core.IdError) as ctx:
                    core.parse_id(raw)
                self.assertEqual(str(ctx.exception),
                                 "el id tiene que ser un número positivo: %s" % raw)

    def test_empty_id_raises_id_error_without_value_so_cli_prints_no_help(self):
        # "" es un IdError sin valor que mostrar: cli lo imprime sin ayuda, como cualquier id mal escrito.
        # (Sin ningún id tras dividir, split_ids sí da error de uso con ayuda; ver SplitIdsTests.)
        with self.assertRaises(core.IdError) as ctx:
            core.parse_id("")
        self.assertEqual(str(ctx.exception), "el id tiene que ser un número positivo.")

    def test_id_101_raises_range_error_with_the_value(self):
        # Bien escrito pero fuera de 1..100: error de rango, no de formato.
        for raw in ("101", "150", "1000"):
            with self.subTest(raw=raw):
                with self.assertRaises(core.IdError) as ctx:
                    core.parse_id(raw)
                self.assertEqual(str(ctx.exception),
                                 "el id tiene que estar entre 1 y 100: %s" % raw)

    def test_id_of_19_digits_raises_range_error_with_the_full_value(self):
        # 19 dígitos superan el tope, pero caben en 20 caracteres: no se recortan.
        with self.assertRaises(core.IdError) as ctx:
            core.parse_id("1" * 19)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que estar entre 1 y 100: " + "1" * 19)

    def test_id_with_too_many_digits_raises_range_error_with_cut_value(self):
        # Un id de 5000 dígitos se rechaza por longitud, antes de llamar a int(): así
        # nunca llega a int() y no depende de su límite de dígitos. El valor sale
        # recortado a 20 caracteres y "…", para no llenar la terminal.
        with self.assertRaises(core.IdError) as ctx:
            core.parse_id("9" * 5000)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que estar entre 1 y 100: " + "9" * 20 + "…")

    def test_value_of_exactly_20_characters_is_not_cut(self):
        with self.assertRaises(core.IdError) as ctx:
            core.parse_id("a" * 20)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que ser un número positivo: " + "a" * 20)

    def test_value_of_21_characters_is_cut_to_20_and_an_ellipsis(self):
        with self.assertRaises(core.IdError) as ctx:
            core.parse_id("a" * 21)
        self.assertEqual(str(ctx.exception),
                         "el id tiene que ser un número positivo: " + "a" * 20 + "…")

    def test_non_string_ids_are_rejected(self):
        for raw in (None, 1, 1.0):
            with self.subTest(raw=raw):
                with self.assertRaises(core.TodoError):
                    core.parse_id(raw)


class CompleteTaskTests(unittest.TestCase):
    def test_pending_task_is_marked_done_and_changed_is_true(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        task, changed = core.complete_task(data, 1)
        self.assertTrue(task["done"])
        self.assertTrue(changed)
        self.assertTrue(data["tasks"][0]["done"])

    def test_already_done_task_gives_changed_false_and_stays_done(self):
        data = make_data([{"id": 1, "text": "pan", "done": True}])
        task, changed = core.complete_task(data, 1)
        self.assertTrue(task["done"])
        self.assertFalse(changed)

    def test_only_the_given_task_is_changed(self):
        data = make_data([
            {"id": 1, "text": "pan", "done": False},
            {"id": 2, "text": "leche", "done": False},
        ])
        core.complete_task(data, 2)
        self.assertFalse(data["tasks"][0]["done"])
        self.assertTrue(data["tasks"][1]["done"])

    def test_missing_task_raises_todo_error_and_data_is_unchanged(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        with self.assertRaises(core.TodoError) as ctx:
            core.complete_task(data, 99)
        self.assertEqual(str(ctx.exception), "no existe la tarea 99.")
        self.assertEqual(data["tasks"], [{"id": 1, "text": "pan", "done": False}])


class ReopenTaskTests(unittest.TestCase):
    def test_done_task_is_marked_pending_and_changed_is_true(self):
        data = make_data([{"id": 1, "text": "pan", "done": True}])
        task, changed = core.reopen_task(data, 1)
        self.assertFalse(task["done"])
        self.assertTrue(changed)
        self.assertFalse(data["tasks"][0]["done"])

    def test_pending_task_gives_changed_false_and_stays_pending(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        task, changed = core.reopen_task(data, 1)
        self.assertFalse(task["done"])
        self.assertFalse(changed)

    def test_missing_task_raises_todo_error_and_data_is_unchanged(self):
        data = make_data([{"id": 1, "text": "pan", "done": True}])
        with self.assertRaises(core.TodoError) as ctx:
            core.reopen_task(data, 5)
        self.assertEqual(str(ctx.exception), "no existe la tarea 5.")
        self.assertEqual(data["tasks"], [{"id": 1, "text": "pan", "done": True}])


class DeleteTaskTests(unittest.TestCase):
    def test_delete_removes_the_task_and_returns_it(self):
        data = make_data([
            {"id": 1, "text": "pan", "done": False},
            {"id": 2, "text": "leche", "done": True},
        ])
        task = core.delete_task(data, 1)
        self.assertEqual(task, {"id": 1, "text": "pan", "done": False})
        self.assertEqual([t["id"] for t in data["tasks"]], [2])

    def test_add_after_delete_reuses_the_deleted_id_when_it_is_the_lowest_free(self):
        data = core.new_data()
        core.add_task(data, "uno")
        core.add_task(data, "dos")
        core.delete_task(data, 2)
        task = core.add_task(data, "tres")
        self.assertEqual(task["id"], 2)

    def test_missing_task_raises_todo_error_and_data_is_unchanged(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        with self.assertRaises(core.TodoError) as ctx:
            core.delete_task(data, 3)
        self.assertEqual(str(ctx.exception), "no existe la tarea 3.")
        self.assertEqual(data["tasks"], [{"id": 1, "text": "pan", "done": False}])


class ErrorKindTests(unittest.TestCase):
    """Distingue los errores de uso (TodoError) de los de archivo (FileError).

    cli muestra la ayuda solo con los de uso. Si un error de uso fuera FileError,
    saldría sin ayuda; si un error de archivo no lo fuera, saldría con ayuda
    que no lo soluciona. Por eso estos tests fijan la jerarquía.
    """

    def test_file_error_is_a_subclass_of_todo_error(self):
        self.assertTrue(issubclass(core.FileError, core.TodoError))

    def test_empty_text_error_is_todo_error_but_not_file_error(self):
        with self.assertRaises(core.TodoError) as ctx:
            core.clean_text("   ")
        self.assertNotIsInstance(ctx.exception, core.FileError)

    def test_invalid_id_error_is_todo_error_but_not_file_error(self):
        with self.assertRaises(core.TodoError) as ctx:
            core.parse_id("abc")
        self.assertNotIsInstance(ctx.exception, core.FileError)

    def test_range_error_is_todo_error_but_not_file_error(self):
        with self.assertRaises(core.TodoError) as ctx:
            core.parse_id("101")
        self.assertNotIsInstance(ctx.exception, core.FileError)

    def test_missing_task_error_is_todo_error_but_not_file_error(self):
        data = make_data([{"id": 1, "text": "pan", "done": False}])
        with self.assertRaises(core.TodoError) as ctx:
            core.complete_task(data, 9)
        self.assertNotIsInstance(ctx.exception, core.FileError)

    def test_corrupt_data_error_is_file_error(self):
        with self.assertRaises(core.FileError) as ctx:
            core.validate_data({"tasks": {}})
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)


class SplitIdsTests(unittest.TestCase):
    """split_ids divide los argumentos de done/undone/delete en [(texto, id o None)]."""

    HUGE = "9" * 5000

    def test_one_argument_gives_one_entry(self):
        self.assertEqual(core.split_ids(["1"]), [("1", 1)])

    def test_each_argument_is_one_id(self):
        self.assertEqual(core.split_ids(["1", "2"]), [("1", 1), ("2", 2)])

    def test_comma_separates_ids_inside_one_argument(self):
        self.assertEqual(core.split_ids(["1,2"]), [("1", 1), ("2", 2)])

    def test_comma_and_space_separate_ids_inside_one_argument(self):
        self.assertEqual(core.split_ids(["1, 2 3"]), [("1", 1), ("2", 2), ("3", 3)])

    def test_spaces_and_newlines_around_an_id_are_ignored(self):
        # strip() no basta aquí: se divide por cualquier espacio en blanco.
        self.assertEqual(core.split_ids([" 3 ", "1\n"]), [("3", 3), ("1", 1)])

    def test_empty_pieces_are_ignored(self):
        self.assertEqual(core.split_ids([",1,,2,"]), [("1", 1), ("2", 2)])

    def test_repeated_ids_are_kept_once_in_first_position(self):
        self.assertEqual(core.split_ids(["1", "2", "1,2"]), [("1", 1), ("2", 2)])

    def test_invalid_pieces_keep_their_text_and_have_no_value(self):
        self.assertEqual(core.split_ids(["abc", "01"]), [("abc", None), ("01", None)])

    def test_order_of_arguments_is_kept_with_invalid_pieces_in_between(self):
        self.assertEqual(core.split_ids(["3", "abc", "1"]),
                         [("3", 3), ("abc", None), ("1", 1)])

    def test_repeated_invalid_piece_is_kept_once(self):
        self.assertEqual(core.split_ids(["abc,abc"]), [("abc", None)])

    def test_id_with_too_many_digits_is_an_invalid_piece(self):
        self.assertEqual(core.split_ids([self.HUGE]), [(self.HUGE, None)])

    def test_id_above_100_is_an_invalid_piece_that_keeps_its_text(self):
        # Bien escrito pero fuera de rango: no tiene valor, y el texto sirve para el mensaje.
        self.assertEqual(core.split_ids(["150", "1"]), [("150", None), ("1", 1)])

    def test_no_ids_after_splitting_raise_todo_error_of_use(self):
        for args in ([], [""], [" "], [","], [" , "]):
            with self.subTest(args=args):
                with self.assertRaises(core.TodoError) as ctx:
                    core.split_ids(args)
                self.assertNotIsInstance(ctx.exception, core.IdError)
                self.assertEqual(str(ctx.exception), "el id tiene que ser un número positivo.")


class ApplyToIdsTests(unittest.TestCase):
    """apply_to_ids aplica una acción a cada id en orden y devuelve (results, changed)."""

    def make(self):
        return make_data([
            {"id": 1, "text": "pan", "done": False},
            {"id": 2, "text": "leche", "done": True},
            {"id": 3, "text": "huevos", "done": False},
        ])

    def test_delete_reports_each_id_in_order_and_changes_data(self):
        data = self.make()
        results, changed = core.apply_to_ids(data, core.split_ids(["3", "1"]), "delete")
        self.assertEqual(results, [(core.OK, "Tarea 3 borrada: huevos"),
                                   (core.OK, "Tarea 1 borrada: pan")])
        self.assertTrue(changed)
        self.assertEqual([t["id"] for t in data["tasks"]], [2])

    def test_done_reports_completed_and_notice_for_a_done_task(self):
        data = self.make()
        results, changed = core.apply_to_ids(data, core.split_ids(["1", "2"]), "done")
        self.assertEqual(results, [(core.OK, "Tarea 1 completada: pan"),
                                   (core.NOTICE, "La tarea 2 ya estaba completada.")])
        self.assertTrue(changed)

    def test_done_with_only_notices_gives_changed_false_and_no_change(self):
        data = self.make()
        before = copy.deepcopy(data)
        results, changed = core.apply_to_ids(data, core.split_ids(["2"]), "done")
        self.assertEqual(results, [(core.NOTICE, "La tarea 2 ya estaba completada.")])
        self.assertFalse(changed)
        self.assertEqual(data, before)

    def test_undone_reports_notice_for_pending_task_and_change_for_done_one(self):
        data = self.make()
        results, changed = core.apply_to_ids(data, core.split_ids(["1", "2"]), "undone")
        self.assertEqual(results, [(core.NOTICE, "La tarea 1 ya estaba pendiente."),
                                   (core.OK, "Tarea 2 marcada como pendiente: leche")])
        self.assertTrue(changed)
        self.assertFalse(data["tasks"][1]["done"])

    def test_missing_id_is_an_error_and_the_others_still_apply(self):
        data = self.make()
        results, changed = core.apply_to_ids(data, core.split_ids(["9", "1"]), "delete")
        self.assertEqual(results, [(core.ERROR, "no existe la tarea 9."),
                                   (core.OK, "Tarea 1 borrada: pan")])
        self.assertTrue(changed)
        self.assertEqual([t["id"] for t in data["tasks"]], [2, 3])

    def test_out_of_range_id_is_an_error_with_range_message_and_others_still_apply(self):
        # "delete 1 150 3": la 150 da el error de rango y la 1 y la 3 se borran igual.
        data = self.make()
        results, changed = core.apply_to_ids(data, core.split_ids(["1", "150", "3"]), "delete")
        self.assertEqual(results, [
            (core.OK, "Tarea 1 borrada: pan"),
            (core.ERROR, "el id tiene que estar entre 1 y 100: 150"),
            (core.OK, "Tarea 3 borrada: huevos"),
        ])
        self.assertTrue(changed)
        self.assertEqual([t["id"] for t in data["tasks"]], [2])

    def test_invalid_piece_is_an_error_with_its_value(self):
        data = self.make()
        results, _ = core.apply_to_ids(data, core.split_ids(["abc", "2"]), "done")
        self.assertEqual(results, [(core.ERROR, "el id tiene que ser un número positivo: abc"),
                                   (core.NOTICE, "La tarea 2 ya estaba completada.")])

    def test_long_invalid_piece_is_cut_to_20_characters_and_an_ellipsis(self):
        data = self.make()
        results, _ = core.apply_to_ids(data, core.split_ids(["x" * 21]), "delete")
        self.assertEqual(results, [(core.ERROR,
                                    "el id tiene que ser un número positivo: " + "x" * 20 + "…")])

    def test_only_errors_gives_changed_false_and_no_change(self):
        data = self.make()
        before = copy.deepcopy(data)
        results, changed = core.apply_to_ids(data, core.split_ids(["9", "abc"]), "delete")
        self.assertEqual([state for state, _ in results], [core.ERROR, core.ERROR])
        self.assertFalse(changed)
        self.assertEqual(data, before)

    def test_apply_neither_prints_nor_touches_disk(self):
        # core no imprime: la salida tiene que quedar vacía aunque haya avisos y errores.
        data = self.make()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            core.apply_to_ids(data, core.split_ids(["1", "2", "9", "abc", "150"]), "done")
        self.assertEqual(out.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
