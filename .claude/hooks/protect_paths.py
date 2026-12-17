"""Hook PreToolUse (Edit|Write): lista NEGRA de rutas que ningún agente puede escribir.

Es lo contrario de restrict_paths.py:
- restrict_paths.py: "este agente SOLO puede escribir aquí" (lista blanca, por agente).
- protect_paths.py:  "NADIE puede escribir aquí" (lista negra, para todo el proyecto).

Uso (en .claude/settings.json):
    python "${CLAUDE_PROJECT_DIR}/.claude/hooks/protect_paths.py" docs/spec.md carpeta/

Cada argumento es un archivo o una carpeta (acabada en /), relativo a la raíz del proyecto.
Salida 0 = se permite. Salida 2 = se bloquea, y el agente lee el mensaje de stderr.

Límite conocido: los hooks de Edit|Write no ven Bash. Un agente con Bash podría
escribir el archivo con un comando de terminal.
"""
import json
import os
import sys
from pathlib import Path


def normalize(relative: str) -> str:
    """Deja la ruta en una forma única para poder compararla.

    Windows trata como el mismo archivo varias formas de escribirlo, y cada una
    sería una forma de saltarse el hook si no se normaliza:
    - mayúsculas: DOCS/Spec.md
    - barras invertidas: docs\\spec.md
    - punto o espacio al final: docs/spec.md.  (Windows los quita al abrir)
    - el flujo de datos principal: docs/spec.md::$DATA
    """
    relative = relative.replace("\\", "/")
    if relative.lower().endswith("::$data"):
        relative = relative[: -len("::$data")]
    parts = [part.rstrip(". ") for part in relative.split("/")]
    return "/".join(part for part in parts if part).casefold()


def is_protected(relative: str, protected: list[str]) -> bool:
    relative = normalize(relative)
    for rule in protected:
        is_folder = rule.replace("\\", "/").endswith("/")
        rule = normalize(rule)
        if relative == rule:
            return True
        # Una carpeta protege todo lo que hay dentro. Un archivo NO protege
        # docs/spec.md.bak: por eso se compara con rule + "/" y no con startswith(rule).
        if is_folder and relative.startswith(rule + "/"):
            return True
    return False


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # tildes bien en la consola de Windows
    protected = sys.argv[1:]

    try:
        data = json.load(sys.stdin)
        file_path = data.get("tool_input", {}).get("file_path", "")
    except (ValueError, AttributeError):
        # Si Claude Code manda algo que no es el JSON esperado, se deja pasar:
        # bloquear aquí impediría escribir CUALQUIER archivo del proyecto.
        # Es un riesgo pequeño a cambio de no romper todo el trabajo.
        return 0
    if not file_path or not isinstance(file_path, str):
        return 0

    project = Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve()
    target = Path(file_path)
    if not target.is_absolute():
        target = project / target
    # resolve() quita los ".." (docs/../docs/spec.md) y sigue los enlaces simbólicos.
    target = target.resolve()

    try:
        relative = target.relative_to(project).as_posix()
    except ValueError:
        # Fuera del proyecto no es asunto de este hook (de eso ya se encarga
        # restrict_paths.py en los agentes que lo tienen).
        return 0

    if not is_protected(relative, protected):
        return 0

    print(
        f"Bloqueado: {relative} está protegido. Solo lo cambia la persona. "
        "Propón el cambio en tu respuesta y para.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
