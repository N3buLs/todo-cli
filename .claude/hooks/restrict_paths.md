---
tags:
  - portfolio/todo-cli
  - ia/hooks
archivo: .claude/hooks/restrict_paths.py
---

# 🔒 Hook: restrict_paths.py

> [!abstract] Qué hace
> Antes de cada `Edit` o `Write` de un agente, comprueba que el archivo está dentro de las rutas permitidas.
> - Si está permitido → sale con código **0** y Claude Code deja seguir.
> - Si no → sale con código **2**, Claude Code **bloquea** la acción y le enseña el mensaje al agente.

> [!tip] La mejora respecto a HelloAgents
> En HelloAgents el hook tenía `tests/` escrito dentro del script. Aquí las rutas se pasan como **argumentos**, así que el mismo script sirve para cualquier agente:
>
> | Agente | Comando del hook |
> | --- | --- |
> | tester | `python "${CLAUDE_PROJECT_DIR}/.claude/hooks/restrict_paths.py" tests/` |
> | documenter | `python "${CLAUDE_PROJECT_DIR}/.claude/hooks/restrict_paths.py" README.md docs/` |

---

## 📄 Código

Copiar tal cual a `.claude/hooks/restrict_paths.py`:

```python
"""PreToolUse hook: only allow Edit/Write inside the paths given as arguments.

Usage in an agent's frontmatter:
    python "${CLAUDE_PROJECT_DIR}/.claude/hooks/restrict_paths.py" tests/
    python "${CLAUDE_PROJECT_DIR}/.claude/hooks/restrict_paths.py" README.md docs/

Exit 0 = allowed. Exit 2 = blocked (Claude Code shows stderr to the agent).
"""
import json
import os
import sys
from pathlib import Path


def is_allowed(relative: str, allowed: list[str]) -> bool:
    for rule in allowed:
        rule = rule.replace("\\", "/").rstrip("/")
        if relative == rule or relative.startswith(rule + "/"):
            return True
    return False


def main() -> int:
    sys.stderr.reconfigure(encoding="utf-8")  # tildes OK on Windows
    allowed = sys.argv[1:]
    data = json.load(sys.stdin)
    file_path = data.get("tool_input", {}).get("file_path", "")
    if not file_path:
        return 0

    project = Path(os.environ.get("CLAUDE_PROJECT_DIR", ".")).resolve()
    target = Path(file_path)
    if not target.is_absolute():
        target = project / target
    target = target.resolve()

    try:
        relative = target.relative_to(project).as_posix()
    except ValueError:
        print(f"Bloqueado: {file_path} está fuera del proyecto.", file=sys.stderr)
        return 2

    if is_allowed(relative, allowed):
        return 0

    print(
        f"Bloqueado: este agente solo puede escribir en {', '.join(allowed)}. "
        f"Has intentado escribir en {relative}.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
```

---

## 🧩 Cómo funciona, paso a paso

1. Claude Code ejecuta el script y le pasa por la entrada estándar (stdin) un JSON con la acción. Lo importante es `tool_input.file_path`.
2. El script convierte la ruta en relativa al proyecto: `C:\...\todo-cli\tests\test_core.py` → `tests/test_core.py`.
3. La compara con cada ruta permitida.
   - `rule + "/"` evita un truco: con `tests/` permitido, **`testsX/a.py` se bloquea**, aunque empiece igual.
4. Si la ruta está fuera del proyecto, se bloquea siempre.

---

## 🧪 Pruebas que ya pasó

| Ruta | Permitido | Resultado |
| --- | --- | --- |
| `tests/test_core.py` | `tests/` | ✅ 0 |
| `todo/core.py` | `tests/` | ⛔ 2 |
| `testsX/a.py` | `tests/` | ⛔ 2 |
| `README.md` | `README.md docs/` | ✅ 0 |
| `docs/spec.md` | `README.md docs/` | ✅ 0 |
| `C:/other/x.py` (fuera) | `tests/` | ⛔ 2 |
| `C:\proj\tests\a.py` (barras de Windows) | `tests/` | ✅ 0 |

> [!warning] Recuerda
> - Los hooks de los agentes del proyecto solo se activan **después de aceptar el aviso de confianza** de la carpeta.
> - El hook vigila `Edit` y `Write`, pero **no** `Bash`: un agente con Bash podría escribir un archivo con un comando. Por eso el documenter no tiene Bash. Apúntalo en el [[my_proyects/01 - todo-cli/05 Diario|Diario]] si lo ves pasar con el tester.

← [[my_proyects/01 - todo-cli/todo-cli|todo-cli]]
