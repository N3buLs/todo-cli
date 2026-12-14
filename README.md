# todo-cli

Gestor de tareas para la terminal, en Python, construido por un equipo de agentes de Claude Code.

Ejemplo:

```
python -m todo add "Comprar pan"
```

```
Tarea 1 añadida: Comprar pan
```

---

## Instalación y uso

**Requisitos:** Python 3. Solo biblioteca estándar, no hay nada que instalar.

Ejecuta los comandos desde la raíz del proyecto (la carpeta que contiene `todo/`):

```
python -m todo <comando> [opciones]
```

### add: añadir una tarea

Añade una tarea pendiente. Si el texto tiene varias palabras, ponlo entre comillas.

```
python -m todo add "Comprar pan"
```

```
Tarea 1 añadida: Comprar pan
```

Los espacios al principio y al final se quitan. Un texto vacío da error y no guarda nada (ver [Errores](#errores)):

```
python -m todo add "   "
```

```
Error: la tarea no puede estar vacía.
```

Limitación conocida: si el texto empieza por `-`, ponlo después de `--`:

```
python -m todo add -- "-pan"
```

### list: ver las tareas

Muestra todas las tareas. `[ ]` = pendiente, `[x]` = hecha.

```
python -m todo list
```

```
[ ] 1. Comprar pan
[ ] 2. Llamar a Ana
```

Sin tareas muestra `No hay tareas.`

### list --pending: ver solo las pendientes

```
python -m todo list --pending
```

```
[ ] 1. Comprar pan
[ ] 2. Llamar a Ana
```

Sin pendientes muestra `No hay tareas.`

### Próximamente

`done <id>` (marcar como hecha) y `delete <id>` (borrar) todavía no existen.

### Ayuda

```
python -m todo --help
python -m todo add --help
python -m todo list --help
```

```
uso: todo [-h] {add,list} ...

Gestor de tareas para la terminal.

opciones:
  -h, --help  muestra esta ayuda y sale

comandos:
  {add,list}
      add       añade una tarea pendiente
      list      muestra las tareas
```

```
uso: todo add [-h] [texto]

argumentos:
  texto       texto de la tarea

opciones:
  -h, --help  muestra esta ayuda y sale
```

### Dónde se guardan las tareas

- Por defecto, en `tasks.json` de la carpeta actual. Se guarda en UTF-8, así que tildes, ñ y emojis funcionan.
- Si existe la variable `TODO_FILE`, se usa esa ruta en su lugar.

PowerShell:

```
$env:TODO_FILE = "C:\ruta\mis_tareas.json"
python -m todo list
```

bash:

```
TODO_FILE=/ruta/mis_tareas.json python -m todo list
```

- La carpeta del archivo tiene que existir: el programa no la crea.
- Si el archivo no existe pero su carpeta sí, se trata como lista vacía y se crea al añadir la primera tarea.
- Los IDs no se reutilizan: un número ya usado nunca se asigna a otra tarea nueva. Todavía no hay forma de borrar tareas (ver [Próximamente](#próximamente)); cuando exista `delete`, el número de una tarea borrada tampoco se reutilizará.

### Errores

Todos los errores empiezan por `Error:`, salen por la salida de errores (stderr) y terminan con código de salida 1.

- **Tarea vacía** (`add`, `add ""` o solo espacios): `Error: la tarea no puede estar vacía.` Se comprueba antes de leer el archivo, así que sale aunque `tasks.json` esté dañado o su carpeta no exista. En Windows PowerShell 5.1, `add ""` llega al programa sin el argumento vacío, por eso se trata igual que `add`.
- **Comando o argumentos no válidos**: comando desconocido, opción desconocida (`add --x`) o varias palabras sin comillas (`add Comprar pan`). Muestra la ayuda y después `Error: comando o argumentos no válidos.`
- **Falta el comando** (`python -m todo`): muestra la ayuda y después `Error: falta el comando.`
- **Archivo de tareas dañado**: `Error: tasks.json está dañado.` (el mensaje dice siempre `tasks.json`, aunque `TODO_FILE` apunte a otro archivo). El programa no toca el archivo. Se considera dañado si:
  - no es JSON válido o no está en UTF-8;
  - no tiene la estructura esperada: `next_id` y `tasks`, y cada tarea con `id` (entero), `text` (texto) y `done` (`true` o `false`);
  - `next_id` o algún `id` es menor que 1, o algún `id` es igual o mayor que `next_id`;
  - hay dos tareas con el mismo `id`;
  - el JSON está anidado de forma extrema.
- **Errores de disco**: si no se puede leer o guardar el archivo, el mensaje dice la ruta y el motivo:

```
Error: no se puede leer <ruta>: <motivo>.
Error: no se puede guardar en <ruta>: <motivo>.
```

  Motivos posibles: `la carpeta no existe`, `es una carpeta, no un archivo`, `permiso denegado` y `error del sistema (<detalle>)`. Ejemplo:

```
$env:TODO_FILE = "C:\no\existe\tareas.json"
python -m todo list
```

```
Error: no se puede leer C:\no\existe\tareas.json: la carpeta no existe.
```

- **Guardado seguro**: primero se escribe en `<archivo>.tmp` y después se reemplaza el original. Si falla (disco lleno, archivo bloqueado por un antivirus o un programa de sincronización, interrupción), las tareas anteriores quedan intactas y el `.tmp` se borra.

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

TODO: escribir aquí, en primera persona, los problemas que surgieron durante la construcción y cómo se resolvieron.

---

## Tests

Desde la raíz del proyecto:

```
python -m unittest
```

Los tests están en `tests/` (`test_core.py`, `test_storage.py`, `test_cli.py`). Usan un archivo temporal mediante `TODO_FILE`, así que **nunca tocan tu `tasks.json`**.
