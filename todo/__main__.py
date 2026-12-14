"""Punto de entrada de `python -m todo`."""
import sys

from todo.cli import main

# El guard evita ejecutar main() si alguien importa este módulo.
if __name__ == "__main__":
    sys.exit(main())
