"""Tests de todo.core: lógica pura, sin disco ni print.

Los datos se construyen en memoria (diccionarios), así que estos tests
no dependen de ningún archivo y no pueden tocar el tasks.json real.
"""
import unittest

from todo import core


def make_data(next_id=1, tasks=None):
    return {"next_id": next_id, "tasks": tasks if tasks is not None else []}


class AddTaskTests(unittest.TestCase):
    def test_first_added_task_gets_id_1(self):
        data = core.new_data()
        task = core.add_task(data, "Comprar pan")
        self.assertEqual(task["id"], 1)
        self.assertEqual(task["text"], "Comprar pan")
        self.assertFalse(task["done"])
        self.assertEqual(data["tasks"], [task])

    def test_added_tasks_get_consecutive_ids(self):
        data = core.new_data()
        core.add_task(data, "uno")
        core.add_task(data, "dos")
        task = core.add_task(data, "tres")
        self.assertEqual(task["id"], 3)
        self.assertEqual([t["id"] for t in data["tasks"]], [1, 2, 3])
        self.assertEqual(data["next_id"], 4)

    def test_new_task_uses_next_id_even_when_it_is_not_the_task_count(self):
        # Los IDs no se reutilizan: queda 1 tarea y next_id=5: el id nuevo
        # sale de next_id (5), no de la cuenta de tareas ni de max(id)+1 (2).
        data = make_data(next_id=5, tasks=[
            {"id": 1, "text": "pan", "done": False},
        ])
        task = core.add_task(data, "leche")
        self.assertEqual(task["id"], 5)
        self.assertEqual(data["next_id"], 6)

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
        self.data = make_data(next_id=3, tasks=[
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
    """Base con la comprobación de dato dañado, compartida por las dos clases de validación."""

    def assert_corrupt(self, data):
        with self.assertRaises(core.TodoError) as ctx:
            core.validate_data(data)
        self.assertEqual(str(ctx.exception), core.CORRUPT_MESSAGE)


class ValidateDataTests(CorruptDataTestCase):
    def test_valid_data_is_returned_unchanged(self):
        # assertIs: validate_data devuelve el mismo objeto, no una copia.
        data = make_data(next_id=3, tasks=[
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

    def test_missing_next_id_is_corrupt(self):
        self.assert_corrupt({"tasks": []})

    def test_missing_tasks_is_corrupt(self):
        self.assert_corrupt({"next_id": 1})

    def test_tasks_not_a_list_is_corrupt(self):
        self.assert_corrupt({"next_id": 1, "tasks": {}})

    def test_next_id_as_string_is_corrupt(self):
        self.assert_corrupt({"next_id": "1", "tasks": []})

    def test_next_id_as_bool_is_corrupt(self):
        # En Python bool es subclase de int: True pasaría como 1 si no se comprueba aparte.
        self.assert_corrupt({"next_id": True, "tasks": []})

    def test_task_that_is_not_an_object_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": ["Comprar pan"]})

    def test_task_without_text_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [{"id": 1, "done": False}]})

    def test_task_with_non_string_text_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": 1, "text": 42, "done": False}]})

    def test_task_with_non_boolean_done_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": 1, "text": "pan", "done": "no"}]})

    def test_task_with_string_id_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": "1", "text": "pan", "done": False}]})

    def test_task_id_not_below_next_id_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": 2, "text": "pan", "done": False}]})


class StrictValidateDataTests(CorruptDataTestCase):
    """Reglas de validación más estrictas: rangos de ids y ids repetidos."""

    def test_next_id_zero_is_corrupt(self):
        self.assert_corrupt({"next_id": 0, "tasks": []})

    def test_negative_next_id_is_corrupt(self):
        self.assert_corrupt({"next_id": -3, "tasks": []})

    def test_task_with_id_zero_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": 0, "text": "pan", "done": False}]})

    def test_task_with_negative_id_is_corrupt(self):
        self.assert_corrupt({"next_id": 2, "tasks": [
            {"id": -1, "text": "pan", "done": False}]})

    def test_two_tasks_with_the_same_id_are_corrupt(self):
        self.assert_corrupt({"next_id": 3, "tasks": [
            {"id": 1, "text": "pan", "done": False},
            {"id": 1, "text": "leche", "done": True},
        ]})


if __name__ == "__main__":
    unittest.main()
