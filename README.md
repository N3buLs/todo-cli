# todo-cli

Gestor de tareas para la terminal, en Python, construido por un equipo de agentes de Claude Code.

## Demo

```
$ python -m todo add "Comprar pan"
Tarea 1 añadida: Comprar pan

$ python -m todo add "Llamar a Ana"
Tarea 2 añadida: Llamar a Ana

$ python -m todo list
[ ] 1. Comprar pan
[ ] 2. Llamar a Ana

$ python -m todo done 1
Tarea 1 completada: Comprar pan

$ python -m todo list
[x] 1. Comprar pan
[ ] 2. Llamar a Ana
```

## Comandos

| Comando | Qué hace | Ejemplo |
| --- | --- | --- |
| `add <texto>` | Añade una tarea pendiente | `python -m todo add "Comprar pan"` |
| `add -n N <texto>` | Añade una tarea con el número N, si está libre | `python -m todo add -n 34 "Llamar a Ana"` |
| `list` | Muestra todas las tareas | `python -m todo list` |
| `list --pending` | Muestra solo las pendientes | `python -m todo list --pending` |
| `done <id>` | Marca una tarea como hecha | `python -m todo done 1` |
| `undone <id>` | Marca una tarea como pendiente | `python -m todo undone 1` |
| `delete <id>` | Borra una tarea | `python -m todo delete 1` |

`done`, `undone` y `delete` aceptan varios ids: `done 1 2` o `done 1,2`.

> Nota: hay como mucho 100 tareas, numeradas del 1 al 100. `add` usa el menor número libre, así que los números de las tareas borradas se reutilizan.

Para ver la ayuda: `python -m todo --help`.

---

## Instalación y uso

- Requisitos: Python 3. Sin dependencias: solo biblioteca estándar, no hay nada que instalar.
- Ejecuta los comandos desde la raíz del proyecto (la carpeta que contiene `todo/`): `python -m todo <comando>`.
- Por defecto las tareas se guardan en `tasks.json`, en la carpeta actual. La variable `TODO_FILE` cambia la ruta. En PowerShell:

```
$env:TODO_FILE = "C:\ruta\mis_tareas.json"
```

---

## Equipo de agentes

Los agentes están en `.claude/agents/`. La sesión de trabajo se arranca con `claude --agent orchestrator`.

| Agente | Rol | Modelo | Herramientas |
| --- | --- | --- | --- |
| orchestrator | Jefe del equipo. Planifica, reparte el trabajo y comprueba el resultado. No escribe código. | opus | Agent (Explore, implementer, tester, reviewer, documenter), Read, Grep, Glob |
| implementer | Cambia el código en `todo/`. | sonnet | Read, Grep, Glob, Edit, Write, Bash |
| tester | Escribe y ejecuta tests en `tests/`. Si encuentra un fallo, lo explica y no lo arregla. | haiku | Read, Grep, Glob, Edit, Write, Bash |
| reviewer | Revisa los cambios con ojos frescos. Solo lectura. | sonnet (esfuerzo alto) | Read, Grep, Glob |
| documenter | Mantiene `README.md` y `docs/`. No toca código ni tests. | haiku | Read, Grep, Glob, Edit, Write |

- `tester` solo edita `tests/` y `documenter` solo `README.md` y `docs/`. Lo impone el hook `.claude/hooks/restrict_paths.py`.
- `Explore` es un subagente de solo lectura de Claude Code; no está en `.claude/agents/`.

---

## Cómo se ha construido

Flujo para cada funcionalidad:

1. **orchestrator** divide el encargo por zona (`todo/`, `tests/`, `README.md` y `docs/`) según `CLAUDE.md` y `docs/spec.md`.
2. **implementer** hace el cambio en `todo/` y ejecuta `python -m unittest`.
3. **tester** escribe tests para el caso normal y los casos difíciles de `docs/spec.md`.
4. **reviewer** revisa el código contra la spec y da un veredicto: `LISTO` o `HAY QUE CAMBIAR`. Si pide cambios, se vuelve al implementer (como máximo dos veces).
5. **documenter** actualiza README y `docs/` con lo que ve el usuario, cuando el reviewer dice `LISTO`.

---

## Qué salió mal y cómo se arregló

**Estructura inicial mal montada**: al empezar, `docs/`, `tests/` y `todo/` estaban dentro de `.claude/`, el hook se había copiado de otra prueba realizada sin haberla configurado para este proyecto, y `spec.md` y `.gitignore` estaban vacíos. Moví todo a la raíz, configuré y probé el hook con 6 casos. Aprendí a comprobar la estructura antes de lanzar a los agentes.

**Tildes rotas en la consola de Windows**: los mensajes del hook salían mal codificados. Lo arreglé forzando UTF-8 en stderr.

**.gitignore equivocado**: lo sustituí por una plantilla de Node, y `__pycache__` se habría subido a git. Volví a añadir las líneas de Python.

**La ayuda en todos los errores**: al encargar done y delete pedí que cada error mostrara la ayuda. El resultado la ponía antes del mensaje de error y también en errores de disco, y aun así los tests pasaban. Lo detecté probándolo a mano y lo acoté: primero el error, y la ayuda solo en errores de uso. Aprendí que los tests en verde no garantizan que se cumpla la especificación.

**Cambio de diseño en los ids**: al principio los ids no se reutilizaban nunca. Lo cambié yo: si los números no se reutilizan, cada tarea borrada gasta uno, y con un máximo de 100 me quedaría sin poder añadir hasta vaciar la lista. Acepté el riesgo de que un comando escrito antes actúe sobre otra tarea.

**Revisar lo que hacen los agentes**: aprendí a comprobar cada encargo en vez de fiarme del informe final. Así entiendo cómo trabajan y qué contexto tienen del proyecto. En el siguiente encargo sé qué está bien, qué está mal y qué quiero cambiar, y puedo darles instrucciones más claras.

---

## Tests

Desde la raíz del proyecto:

```
python -m unittest
```

Los tests están en `tests/` (`test_core.py`, `test_storage.py`, `test_cli.py`, con `helpers.py` compartido). Usan un archivo temporal mediante `TODO_FILE`, así que **nunca tocan tu `tasks.json`**.

---

Todos los casos de error y decisiones de diseño están en [docs/spec.md](docs/spec.md).
