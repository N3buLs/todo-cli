"""Interfaz de línea de comandos: único módulo que imprime.

Traduce los TodoError de core/storage en mensajes "Error: ..." y código 1,
así la lógica y el disco no saben nada de la consola. Llevan la ayuda debajo
solo los errores de comando o argumentos (también tarea vacía o ningún id); los
errores de id (formato, fuera de rango, inexistente, ya existe), el de lista llena
y los de archivo o disco no.
Sin -n, add usa el menor id libre (1 a 100), así que los ids de tareas borradas se reutilizan.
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
        # Sin abreviaturas (--num, --pend): la spec solo contempla los nombres completos.
        kwargs["allow_abbrev"] = False
        # Se desactiva -h por defecto y se añade abajo uno con el texto en español.
        kwargs["add_help"] = False
        super().__init__(*args, **kwargs)
        self._optionals.title = "opciones"
        self._positionals.title = "argumentos"
        self.add_argument("-h", "--help", action="help",
                          help="muestra esta ayuda y sale")

    # Parser raíz: los subparsers lo usan para mostrar siempre la ayuda general.
    root = None
    # Si es True, rechaza el valor pegado a -n/--numero (-n12, -nota, --numero=5).
    strict_number = False

    def parse_known_args(self, args=None, namespace=None):
        # argparse no deja saber si el valor iba pegado a la opción (-n12 se ve igual
        # que -n 12), así que se miran los argumentos antes de parsear. Solo los
        # anteriores a "--": después son texto de tarea y "-nota" debe guardarse tal cual.
        if self.strict_number:
            # Con args=None argparse usa sys.argv[1:]; se hace igual para no saltar la comprobación.
            for arg in (sys.argv[1:] if args is None else args):
                if arg == "--":
                    break
                if arg.startswith("--numero=") or (
                        arg.startswith("-n") and not arg.startswith("--") and len(arg) > 2):
                    # El texto se ignora: error() siempre muestra el mensaje de uso.
                    self.error("")
        return super().parse_known_args(args, namespace)

    def error(self, message):
        # argparse sale con 2 por defecto; la especificación exige 1.
        # Además se evita su mensaje en inglés.
        _print_error(self.root or self, "comando o argumentos no válidos.")
        raise SystemExit(1)


def _print_error(parser, message, with_help=True):
    """Imprime "Error: ..." primero, para que sea lo primero que se lea.

    Con ayuda (errores de uso): línea en blanco y la ayuda general debajo, para
    que el usuario vea cómo escribir bien el comando. Sin ayuda (archivo, disco
    o id concreto): solo el error, porque la ayuda no soluciona ese problema.
    """
    print("Error: %s" % message, file=sys.stderr)
    if with_help:
        print(file=sys.stderr)
        parser.print_help(sys.stderr)


def build_parser():
    """Define los comandos; los subparsers usan _Parser para heredar el español y el código 1."""
    parser = _Parser(prog="todo", description="Gestor de tareas para la terminal.")
    sub = parser.add_subparsers(dest="command", title="comandos", parser_class=_Parser)
    p_add = sub.add_parser("add", help="añade una tarea pendiente")
    # Opcional: PowerShell 5.1 elimina "" y así el texto vacío llega a
    # core.clean_text y da el error de tarea vacía en vez del de argparse.
    p_add.add_argument("text", metavar="texto", nargs="?", default="",
                       help="texto de la tarea")
    p_add.add_argument("-n", "--numero", metavar="N", dest="number", default=None,
                       help="número que tendrá la tarea")
    p_add.strict_number = True
    p_list = sub.add_parser("list", help="muestra las tareas")
    p_list.add_argument("--pending", action="store_true",
                        help="muestra solo las tareas pendientes")
    for name, text in (("done", "marca una tarea como hecha"),
                       ("undone", "marca una tarea como pendiente"),
                       ("delete", "borra una tarea")):
        p = sub.add_parser(name, help=text)
        # nargs="*" por la misma razón que en add: PowerShell 5.1 elimina "" y
        # así el id vacío da el error de uso y no el de argparse.
        p.add_argument("ids", metavar="id", nargs="*",
                       help="uno o varios números de tarea, separados por espacios o comas")
    # Los subparsers (incluido el de "list" y "add") apuntan al raíz para su ayuda en errores.
    for sp in sub.choices.values():
        sp.root = parser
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
    # Orden: texto, luego formato y rango de -n, y solo entonces el disco, para que los
    # errores de uso ganen a cualquier error de archivo.
    text = core.clean_text(args.text)
    number = None if args.number is None else core.parse_id(args.number)
    data = storage.load()
    task = core.add_task(data, text, number)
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


def _run_on_ids(args, action):
    """done/undone/delete con varios ids: calcula todo, guarda y solo después imprime."""
    entries = core.split_ids(args.ids)
    # Sin ningún id bien escrito no se lee el archivo (los errores de formato y rango no dependen de él).
    if any(task_id is not None for _, task_id in entries):
        data = storage.load()
    else:
        data = core.new_data()
    results, changed = core.apply_to_ids(data, entries, action)
    # Se guarda antes de imprimir: si falla, no se ha aplicado nada y no se muestran éxitos falsos.
    if changed:
        storage.save(data)
    failed = False
    for status, message in results:
        if status == core.ERROR:
            failed = True
            # Sin terminal, stdout va en bloque y stderr por líneas: sin vaciar antes,
            # los errores saldrían antes que los éxitos previos (p. ej. con 2>&1).
            sys.stdout.flush()
            print("Error: %s" % message, file=sys.stderr)
        else:
            print(message)
    sys.stdout.flush()
    return 1 if failed else 0


def _cmd_done(args):
    return _run_on_ids(args, "done")


def _cmd_undone(args):
    return _run_on_ids(args, "undone")


def _cmd_delete(args):
    return _run_on_ids(args, "delete")


COMMANDS = {"add": _cmd_add, "list": _cmd_list, "done": _cmd_done,
            "undone": _cmd_undone, "delete": _cmd_delete}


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
        _print_error(parser, "falta el comando.")
        return 1
    try:
        return COMMANDS[args.command](args) or 0
    except core.TodoError as e:
        # FileError (archivo) e IdError (id concreto) salen sin ayuda; el resto es error de uso.
        _print_error(parser, str(e), with_help=not isinstance(e, (core.FileError, core.IdError)))
        return 1
