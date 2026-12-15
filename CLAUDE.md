# todo-cli

Gestor de tareas para la terminal. Python 3, solo biblioteca estándar.

## Reglas
- Código y nombres en inglés; comentarios en español explicando el porqué; textos para el usuario en español.
- Solo biblioteca estándar: nada de pip install.
- Tests con unittest: `python -m unittest` desde la raíz.
- Los tests NUNCA usan el tasks.json real: usan TODO_FILE con un archivo temporal.
- core.py no hace print ni toca archivos; storage.py es el único que lee/escribe disco; cli.py es el único que imprime.
- Errores del usuario: mensaje que empieza por "Error:" y código de salida 1.
- La especificación completa está en docs/spec.md.
- Los agentes nunca hacen commit ni push: los commits los hace la persona después de revisar.

## Equipo
Se trabaja con `claude --agent orchestrator`. Agentes en .claude/agents/.
