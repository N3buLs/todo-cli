"""Base compartida para los tests que necesitan un tasks.json temporal.

test_storage y test_cli hacen lo mismo (carpeta temporal, TODO_FILE, escribir y
leer bytes crudos), así que vive aquí una sola vez. Nunca se usa el tasks.json real.
"""
import os
import tempfile
import unittest
from unittest import mock


class TodoFileTestCase(unittest.TestCase):
    """Cada test tiene su propio tasks.json dentro de una carpeta temporal."""

    def setUp(self):
        # addCleanup en vez de tearDown: los cleanup registrados se ejecutan
        # aunque setUp falle a mitad, y tearDown no correría en ese caso.
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.path = os.path.join(self._tmpdir.name, "tasks.json")
        # Apuntar TODO_FILE aquí hace que el programa use el archivo temporal.
        env_patch = mock.patch.dict(os.environ, {"TODO_FILE": self.path})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def write_raw(self, content):
        # Los bytes se escriben tal cual: así se pueden simular archivos
        # no UTF-8 o con bytes basura sin que Python los reinterprete.
        mode = "wb" if isinstance(content, bytes) else "w"
        kwargs = {} if isinstance(content, bytes) else {"encoding": "utf-8"}
        with open(self.path, mode, **kwargs) as f:
            f.write(content)

    def read_raw_bytes(self):
        # Se comparan bytes y no el JSON parseado: así se demuestra que el
        # archivo no se ha reescrito, aunque su contenido "parezca" el mismo.
        with open(self.path, "rb") as f:
            return f.read()
