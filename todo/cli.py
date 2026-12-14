"""Interfaz de línea de comandos: único módulo que imprime.

Traduce los TodoError de core/storage en mensajes "Error: ..." y código 1,
así la lógica y el disco no saben nada de la consola.
"""
import argparse
import sys

from todo import core, storage


class _Formatter(argparse.HelpFormatter):
    # argparse escribe "usage:" en inglés; se cambia para que la ayuda salga en español.
    def add_usage(self, usage, actions, groups, prefix=None):
        if prefix is None:
            prefix = "uso: "
        super().add_usage(usage, actions, groups, prefix)


class _Parser(argparse.ArgumentParser):
    """ArgumentParser con textos en español y salida con código 1."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("formatter_class", _Formatter)
        # Se desactiva -h por defecto y se añade abajo uno con el texto en español.
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self._optionals.title = "opciones"
        self._positionals.title = "argumentos"
        self.add_argument("-h", "--help", action="help",
                          help="muestra esta ayuda y sale")

    def error(self, message):
        # argparse sale con 2 por defecto; la especificación exige 1.
        # Además se evita su mensaje en inglés.
        self.print_help(sys.stderr)
        self.exit(1, "\nError: comando o argumentos no válidos.\n")


def build_parser():
    """Define los comandos; los subparsers usan _Parser para heredar el español y el código 1."""
    parser = _Parser(prog="todo", description="Gestor de tareas para la terminal.")
    sub = parser.add_subparsers(dest="command", title="comandos", parser_class=_Parser)
    p_add = sub.add_parser("add", help="añade una tarea pendiente")
    # Opcional: PowerShell 5.1 elimina "" y así el texto vacío llega a
    # core.clean_text y da el error de tarea vacía en vez del de argparse.
    p_add.add_argument("text", metavar="texto", nargs="?", default="",
                       help="texto de la tarea")
    p_list = sub.add_parser("list", help="muestra las tareas")
    p_list.add_argument("--pending", action="store_true",
                        help="muestra solo las tareas pendientes")
    return parser


def _setup_streams():
    # La consola de Windows usa otra codificación y fallaría con tildes o emojis.
    # Si el flujo no se puede reconfigurar (p. ej. en tests), se deja como está.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _cmd_add(args):
    # Se valida antes de leer el archivo para que el error de tarea vacía
    # gane a cualquier error de disco.
    text = core.clean_text(args.text)
    data = storage.load()
    task = core.add_task(data, text)
    storage.save(data)
    print("Tarea %d añadida: %s" % (task["id"], task["text"]))


def _cmd_list(args):
    data = storage.load()
    tasks = core.filter_tasks(data, pending_only=args.pending)
    if not tasks:
        print("No hay tareas.")
        return
    for t in tasks:
        mark = "x" if t["done"] else " "
        print("[%s] %d. %s" % (mark, t["id"], t["text"]))


def main(argv=None):
    """Ejecuta el CLI y devuelve el código de salida (0 bien, 1 error)."""
    _setup_streams()
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        # argparse sale con SystemExit (también en --help, código 0); se devuelve el código.
        return e.code if isinstance(e.code, int) else 1
    # Sin comando argparse no falla (subparsers opcionales), así que se trata aquí.
    if args.command is None:
        parser.print_help(sys.stderr)
        print("\nError: falta el comando.", file=sys.stderr)
        return 1
    try:
        {"add": _cmd_add, "list": _cmd_list}[args.command](args)
    except core.TodoError as e:
        print("Error: %s" % e, file=sys.stderr)
        return 1
    return 0
