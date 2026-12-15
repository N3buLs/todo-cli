"""Lógica pura de las tareas: sin print ni acceso a disco.

Al no depender de la consola ni del sistema de archivos, se puede probar
sin preparar nada; storage.py lee/escribe y cli.py imprime.
"""
import re

# Tope único de tareas y de ids (1..MAX_TASKS). Coinciden porque add siempre usa el
# menor id libre: con menos de MAX_TASKS tareas siempre queda algún id libre <= MAX_TASKS.
MAX_TASKS = 100

# Un solo mensaje para todo tipo de daño, para que el usuario vea siempre lo mismo.
CORRUPT_MESSAGE = "tasks.json está dañado."


class TodoError(Exception):
    """Error de uso para el usuario: mensaje en español, sin el prefijo 'Error:' (lo añade cli).

    cli muestra la ayuda debajo, porque el usuario ha escrito mal el comando.
    """


class FileError(TodoError):
    """Error del archivo de tareas (dañado, no se puede leer o guardar).

    Es subclase de TodoError para que cli lo capture igual, pero se distingue
    porque la ayuda de los comandos no arregla un problema de archivo o disco.
    """


class IdError(TodoError):
    """Error con un id concreto (mal escrito, inexistente o repetido).

    El mensaje ya dice qué id falla, así que cli no añade la ayuda.
    """


def new_data():
    """Estado inicial, usado cuando el archivo aún no existe."""
    return {"tasks": []}


def _is_int(value):
    # bool es subclase de int en Python: sin esto, true/false pasarían por ids numéricos.
    return isinstance(value, int) and not isinstance(value, bool)


def validate_data(data):
    """Devuelve data si tiene la estructura esperada; si no, lanza FileError.

    Si el archivo es válido, modifica data en el sitio: descarta next_id (formato
    antiguo) y ordena tasks por id.
    """
    if not isinstance(data, dict):
        raise FileError(CORRUPT_MESSAGE)
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or len(tasks) > MAX_TASKS:
        raise FileError(CORRUPT_MESSAGE)
    seen = set()
    for task in tasks:
        if not isinstance(task, dict):
            raise FileError(CORRUPT_MESSAGE)
        if not _is_int(task.get("id")) or not isinstance(task.get("text"), str):
            raise FileError(CORRUPT_MESSAGE)
        if not isinstance(task.get("done"), bool):
            raise FileError(CORRUPT_MESSAGE)
        if task["id"] < 1 or task["id"] > MAX_TASKS or task["id"] in seen:
            raise FileError(CORRUPT_MESSAGE)
        seen.add(task["id"])
    # next_id ya no existe: en archivos antiguos se descarta (el siguiente guardado
    # lo escribe sin él) y no importa su valor.
    data.pop("next_id", None)
    # Se guardan ordenadas por id; si el archivo viene desordenado se arregla al cargar.
    tasks.sort(key=lambda t: t["id"])
    return data


def clean_text(text):
    """Quita espacios en los extremos y rechaza el texto vacío."""
    text = text.strip()
    if not text:
        raise TodoError("la tarea no puede estar vacía.")
    return text


def add_task(data, text, number=None):
    """Añade una tarea pendiente a data (en el sitio) y la devuelve.

    number permite elegir el id (add -n). Sin number, se usa el menor id libre.
    """
    text = clean_text(text)
    used = {t["id"] for t in data["tasks"]}
    if number is None:
        # Reciclar el menor id libre evita quedarse sin ids al llegar a MAX_TASKS, y
        # hace que el límite de cantidad coincida con el de número. Riesgo aceptado:
        # un comando antiguo con un id reciclado actúa sobre la tarea nueva.
        number = next((n for n in range(1, MAX_TASKS + 1) if n not in used), None)
        if number is None:
            raise IdError("no se pueden crear más tareas: ya hay %d." % MAX_TASKS)
    else:
        # El invariante vive aquí: un id fuera de 1..MAX_TASKS o no entero haría que
        # validate_data rechazase el archivo al recargarlo. Se falla antes de tocar data.
        if not _is_int(number) or number < 1:
            raise _invalid_id(_number_text(number))
        if number > MAX_TASKS:
            raise _out_of_range(_number_text(number))
        if number in used:
            raise IdError("ya existe la tarea %d." % number)
    task = {"id": number, "text": text, "done": False}
    # Se inserta en su sitio para que la lista siga ordenada por id.
    index = sum(1 for t in data["tasks"] if t["id"] < number)
    data["tasks"].insert(index, task)
    return task


_MAX_SHOWN = 20


def _shown(raw):
    return raw if len(raw) <= _MAX_SHOWN else raw[:_MAX_SHOWN] + "…"


# Por encima de estos bits no se formatea el entero: str() de un int enorme lanza
# ValueError (límite de dígitos de Python) y el mensaje se recortaría de todos modos.
_MAX_SHOWN_BITS = 256


def _number_text(number):
    """Texto seguro para mostrar number en un mensaje de error."""
    if _is_int(number) and number.bit_length() > _MAX_SHOWN_BITS:
        return "(demasiado grande)"
    return str(number)


def _out_of_range(raw):
    """IdError de id bien escrito pero mayor que MAX_TASKS."""
    return IdError("el id tiene que estar entre 1 y %d: %s" % (MAX_TASKS, _shown(raw)))


def _invalid_id(raw):
    """IdError de id mal escrito; recorta valores largos para no inundar la terminal."""
    if raw == "":
        # Sin valor que mostrar; sigue siendo IdError para que salga sin ayuda.
        return IdError("el id tiene que ser un número positivo.")
    return IdError("el id tiene que ser un número positivo: %s" % _shown(raw))


def _is_id_format(raw):
    # fullmatch y [0-9] (no \d ni $): \d admitiría dígitos no ASCII y $ un salto de línea final.
    return isinstance(raw, str) and re.fullmatch(r"[1-9][0-9]*", raw) is not None


def _id_error(raw):
    """IdError que corresponde a un texto que no es un id válido (formato o rango).

    Lo usan parse_id y apply_to_ids, para que el mensaje sea siempre el mismo.
    """
    if _is_id_format(raw):
        return _out_of_range(raw)
    return _invalid_id(raw if isinstance(raw, str) else "")


def parse_id(raw):
    """Convierte el texto del id en entero; solo acepta decimales ASCII sin ceros delante."""
    if not _is_id_format(raw):
        raise _id_error(raw)
    # Se descarta por longitud antes de int(): un texto enorme nunca se convierte
    # (evita el límite de conversión de Python). Sin ceros delante, más dígitos que
    # MAX_TASKS implica que se pasa del tope.
    if len(raw) > len(str(MAX_TASKS)) or int(raw) > MAX_TASKS:
        raise _id_error(raw)
    return int(raw)


def split_ids(args):
    """Divide los argumentos por comas y espacios en blanco; devuelve [(texto, id o None)] sin repetidos.

    None marca un id mal escrito o fuera de rango. Los trozos vacíos se ignoran y los repetidos
    solo cuentan la primera vez. Si no queda ningún id, lanza TodoError de uso.
    """
    entries = []
    seen = set()
    for arg in args:
        # Coma o cualquier espacio en blanco separan ids, también dentro de un mismo
        # argumento entre comillas ("1, 2", "1 2"); así los espacios o saltos de línea
        # sueltos no acaban pegados al trozo y provocando un error confuso.
        for piece in re.split(r"[,\s]+", arg):
            if not piece:
                continue
            try:
                value = parse_id(piece)
            except TodoError:
                value = None
            key = value if value is not None else piece
            if key in seen:
                continue
            seen.add(key)
            entries.append((piece, value))
    if not entries:
        raise TodoError("el id tiene que ser un número positivo.")
    return entries


OK, NOTICE, ERROR = "ok", "notice", "error"


def apply_to_ids(data, entries, action):
    """Aplica action ("done", "undone" o "delete") a cada id, en orden.

    Devuelve (results, changed): results es una lista de (estado, mensaje) con
    estado OK, NOTICE o ERROR, en el mismo orden que entries. Modifica data en
    el sitio pero no guarda ni imprime: eso lo decide quien llama.
    """
    results = []
    changed = False
    for raw, task_id in entries:
        if task_id is None:
            # Se reconstruye el mensaje real (formato inválido o fuera de rango)
            # a partir del texto; así siempre hay un error para esta entrada.
            results.append((ERROR, str(_id_error(raw))))
            continue
        try:
            if action == "delete":
                task = delete_task(data, task_id)
                results.append((OK, "Tarea %d borrada: %s" % (task_id, task["text"])))
                changed = True
            elif action == "done":
                task, did = complete_task(data, task_id)
                if did:
                    results.append((OK, "Tarea %d completada: %s" % (task_id, task["text"])))
                    changed = True
                else:
                    results.append((NOTICE, "La tarea %d ya estaba completada." % task_id))
            else:
                task, did = reopen_task(data, task_id)
                if did:
                    results.append((OK, "Tarea %d marcada como pendiente: %s"
                                    % (task_id, task["text"])))
                    changed = True
                else:
                    results.append((NOTICE, "La tarea %d ya estaba pendiente." % task_id))
        except TodoError as e:
            results.append((ERROR, str(e)))
    return results, changed


def _find_task(data, task_id):
    for task in data["tasks"]:
        if task["id"] == task_id:
            return task
    raise IdError("no existe la tarea %d." % task_id)


def complete_task(data, task_id):
    """Marca la tarea como hecha. Devuelve (tarea, changed); changed es False si ya lo estaba."""
    task = _find_task(data, task_id)
    changed = not task["done"]
    task["done"] = True
    return task, changed


def reopen_task(data, task_id):
    """Marca la tarea como pendiente. Devuelve (tarea, changed); changed es False si ya lo estaba."""
    task = _find_task(data, task_id)
    changed = task["done"]
    task["done"] = False
    return task, changed


def delete_task(data, task_id):
    """Borra la tarea y la devuelve. Su id queda libre y add lo reutilizará."""
    task = _find_task(data, task_id)
    data["tasks"].remove(task)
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
