"""Único módulo que lee y escribe el archivo de tareas.

Concentrar el disco aquí deja a core sin efectos secundarios y hace que
todos los fallos de E/S se conviertan en errores claros para el usuario.
"""
import json
import os

from todo import core

DEFAULT_FILE = "tasks.json"


def get_path():
    # Se lee TODO_FILE en cada llamada (no al importar) para que los tests puedan cambiarlo.
    return os.environ.get("TODO_FILE") or DEFAULT_FILE


def _parent_exists(path):
    # dirname vacío significa carpeta actual, que siempre existe.
    return os.path.isdir(os.path.dirname(path) or ".")


def _reason(error):
    """Traduce un OSError a un motivo fijo en español."""
    if isinstance(error, FileNotFoundError):
        return "la carpeta no existe"
    if isinstance(error, PermissionError):
        return "permiso denegado"
    return "error del sistema (%s)" % (error.strerror or str(error))


def _read_error(path, reason):
    return core.FileError("no se puede leer %s: %s." % (path, reason))


def _write_error(path, reason):
    return core.FileError("no se puede guardar en %s: %s." % (path, reason))


def load():
    """Devuelve los datos validados; si el archivo no existe, lista vacía (sin crearlo)."""
    path = get_path()
    # En Windows abrir una carpeta da PermissionError, y el mensaje sería engañoso.
    if os.path.isdir(path):
        raise _read_error(path, "es una carpeta, no un archivo")
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        if _parent_exists(path):
            return core.new_data()
        raise _read_error(path, "la carpeta no existe")
    # RecursionError: un JSON con anidamiento enorme también es un archivo dañado.
    except (ValueError, RecursionError):
        raise core.FileError(core.CORRUPT_MESSAGE)
    except OSError as e:
        raise _read_error(path, _reason(e))
    return core.validate_data(raw)


def save(data):
    """Guarda data de forma atómica para no dejar el archivo a medias."""
    path = get_path()
    if os.path.isdir(path):
        raise _write_error(path, "es una carpeta, no un archivo")
    if not _parent_exists(path):
        raise _write_error(path, "la carpeta no existe")
    # Se escribe en .tmp y luego os.replace: si algo falla, el original queda intacto.
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    # BaseException para borrar el .tmp también con Ctrl+C...
    except BaseException as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        # ...pero solo OSError y UnicodeEncodeError se convierten en error para el usuario;
        # lo demás (fallo del programa, Ctrl+C) se relanza tal cual.
        if isinstance(e, OSError):
            raise _write_error(path, _reason(e))
        # Un sustituto Unicode suelto (p. ej. "\ud800" escrito a mano en el JSON)
        # no se puede codificar en UTF-8: es un dato del usuario, no un fallo del programa.
        if isinstance(e, UnicodeEncodeError):
            raise _write_error(path, "el texto tiene caracteres no válidos")
        raise
