"""Lógica pura de las tareas: sin print ni acceso a disco.

Al no depender de la consola ni del sistema de archivos, se puede probar
sin preparar nada; storage.py lee/escribe y cli.py imprime.
"""

# Un solo mensaje para todo tipo de daño, para que el usuario vea siempre lo mismo.
CORRUPT_MESSAGE = "tasks.json está dañado."


class TodoError(Exception):
    """Error para el usuario: mensaje en español, sin el prefijo 'Error:' (lo añade cli)."""


def new_data():
    """Estado inicial, usado cuando el archivo aún no existe."""
    return {"next_id": 1, "tasks": []}


def _is_int(value):
    # bool es subclase de int en Python: sin esto, true/false pasarían por ids numéricos.
    return isinstance(value, int) and not isinstance(value, bool)


def validate_data(data):
    """Devuelve data si tiene la estructura esperada; si no, lanza TodoError."""
    if not isinstance(data, dict):
        raise TodoError(CORRUPT_MESSAGE)
    next_id = data.get("next_id")
    tasks = data.get("tasks")
    if not _is_int(next_id) or not isinstance(tasks, list):
        raise TodoError(CORRUPT_MESSAGE)
    if next_id < 1:
        raise TodoError(CORRUPT_MESSAGE)
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise TodoError(CORRUPT_MESSAGE)
        if not _is_int(task.get("id")) or not isinstance(task.get("text"), str):
            raise TodoError(CORRUPT_MESSAGE)
        if not isinstance(task.get("done"), bool):
            raise TodoError(CORRUPT_MESSAGE)
        # Los ids no se reutilizan: uno < 1, repetido o >= next_id implica
        # que el archivo se editó mal y el próximo id podría chocar.
        if task["id"] < 1 or task["id"] >= next_id or task["id"] in seen:
            raise TodoError(CORRUPT_MESSAGE)
        seen.add(task["id"])
    return data


def clean_text(text):
    """Quita espacios en los extremos y rechaza el texto vacío."""
    text = text.strip()
    if not text:
        raise TodoError("la tarea no puede estar vacía.")
    return text


def add_task(data, text):
    """Añade una tarea pendiente a data (en el sitio) y la devuelve."""
    text = clean_text(text)
    # next_id solo crece: así un id borrado o antiguo nunca se reasigna.
    task = {"id": data["next_id"], "text": text, "done": False}
    data["tasks"].append(task)
    data["next_id"] += 1
    return task


def filter_tasks(data, pending_only=False):
    """Devuelve una lista nueva (las tareas son los mismos diccionarios).

    Añadir o quitar elementos de lo devuelto no afecta a data, pero modificar
    una tarea (por ejemplo t["done"]) sí la cambia también en data.
    """
    tasks = data["tasks"]
    if pending_only:
        return [t for t in tasks if not t["done"]]
    return list(tasks)
