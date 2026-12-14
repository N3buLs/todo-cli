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
