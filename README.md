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

(Después del error sale una línea en blanco y la ayuda general.)

Limitación conocida: un texto que empieza por `-` y parece una opción (`-pan`, `--urgente`) da error. Ponlo después de `--`:

```
python -m todo add -- "-pan"
```

Un texto que empieza por `-` pero parece un número (`add -1`) o tiene espacios (`add "- pan"`) se guarda tal cual.

Con `-n` (o `--numero`) eliges tú el número de la tarea, entre 1 y 100. Sirve si ese número está libre, también si era el de una tarea que borraste:

```
python -m todo add -n 34 "Llamar a Ana"
```

```
Tarea 34 añadida: Llamar a Ana
```

Si el número ya existe, da error y no guarda nada:

```
python -m todo add -n 34 "Otra tarea"
```

```
Error: ya existe la tarea 34.
```

Un `add` sin `-n` no continúa desde ese número: usa el menor número libre (ver [Dónde se guardan las tareas](#dónde-se-guardan-las-tareas)). Por eso el número de una tarea borrada se reutiliza. Si borras la 2 y añades otra:

```
python -m todo delete 2
```

```
Tarea 2 borrada: Llamar a Ana
```

```
python -m todo add "Nueva"
```

```
Tarea 2 añadida: Nueva
```

Hay como mucho 100 tareas. Con 100, `add` sin `-n` da error y no guarda nada:

```
python -m todo add "Otra tarea"
```

```
Error: no se pueden crear más tareas: ya hay 100.
```

Un número fuera de 1 a 100 da error (ver [Errores](#errores)):

```
python -m todo add -n 101 "Otra tarea"
```

```
Error: el id tiene que estar entre 1 y 100: 101
```

### list: ver las tareas

Muestra todas las tareas, ordenadas por número. `[ ]` = pendiente, `[x]` = hecha.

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

### done: marcar una tarea como hecha

Usa el número que muestra `list`. Puedes poner varios, separados por espacios o comas (también entre comillas, `"1, 2"`). Los repetidos cuentan una vez.

```
python -m todo done 1
```

```
Tarea 1 completada: Comprar pan
```

Con varios ids:

```
python -m todo done 1 2
```

```
Tarea 1 completada: Comprar pan
Tarea 2 completada: Llamar a Ana
```

Si ya estaba hecha, muestra `La tarea 1 ya estaba completada.` y no cambia nada (sale con código 0). Si algún id está mal escrito o no existe, los demás se aplican igual y el código de salida es 1 (ver [Errores](#errores)).

### undone: marcar una tarea como pendiente

Acepta uno o varios ids, igual que `done`.

```
python -m todo undone 1
```

```
Tarea 1 marcada como pendiente: Comprar pan
```

Si ya estaba pendiente, muestra `La tarea 1 ya estaba pendiente.` y no cambia nada (sale con código 0).

### delete: borrar una tarea

Acepta uno o varios ids, igual que `done`.

```
python -m todo delete 1
```

```
Tarea 1 borrada: Comprar pan
```

Si uno de los ids está mal escrito, los demás se borran igual y sale con código 1. Con las tareas 1 y 3 existentes:

```
python -m todo delete 1 abc 3
```

```
Tarea 1 borrada: Comprar pan
Error: el id tiene que ser un número positivo: abc
Tarea 3 borrada: Llamar a Ana
```

### Ayuda

```
python -m todo --help
python -m todo add --help
python -m todo list --help
python -m todo delete --help
```

Los bloques de abajo son la salida de Python 3.14 con 80 columnas. Con otra versión de Python u otro ancho de terminal puede verse algo distinta: Python 3.12 o anterior muestra `-n N, --numero N` en `add`.

```
uso: todo [-h] {add,list,done,undone,delete} ...

Gestor de tareas para la terminal.

opciones:
  -h, --help            muestra esta ayuda y sale

comandos:
  {add,list,done,undone,delete}
    add                 añade una tarea pendiente
    list                muestra las tareas
    done                marca una tarea como hecha
    undone              marca una tarea como pendiente
    delete              borra una tarea
```

```
uso: todo add [-h] [-n N] [texto]

argumentos:
  texto           texto de la tarea

opciones:
  -h, --help      muestra esta ayuda y sale
  -n, --numero N  número que tendrá la tarea
```

```
uso: todo list [-h] [--pending]

opciones:
  -h, --help  muestra esta ayuda y sale
  --pending   muestra solo las tareas pendientes
```

```
uso: todo delete [-h] [id ...]

argumentos:
  id          uno o varios números de tarea, separados por espacios o comas

opciones:
  -h, --help  muestra esta ayuda y sale
```

`done` y `undone` tienen la misma ayuda que `delete`, cambiando solo el nombre del comando.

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
- Los números van del 1 al 100 y hay como mucho 100 tareas. `add` sin `-n` usa el menor número libre.
- Se reutilizan números, así que un comando escrito antes (por ejemplo `done 2`) puede actuar sobre otra tarea si el 2 ya se ha reutilizado. Es un riesgo aceptado: a cambio, la lista nunca se queda sin números antes de llegar a 100.
- Las tareas se guardan ordenadas por número. Un `tasks.json` de una versión anterior con `next_id` se carga igual; ese campo se quita en el siguiente guardado.
- Si un `tasks.json` de una versión antigua tiene ids mayores que 100 (o más de 100 tareas), el programa lo considera dañado (`Error: tasks.json está dañado.`) y no lo toca: hay que editarlo a mano para dejar ids de 1 a 100.

### Errores

Todos los errores (código de salida 1) salen por la salida de errores (stderr), con la línea `Error: ...` primero:

- **Errores de uso** (tarea vacía, argumentos no válidos, falta el comando, ningún id en `done`/`undone`/`delete`): una línea en blanco y debajo la ayuda general (la de `python -m todo --help`).
- **Errores de id** (mal escrito, fuera de rango, no existe, ya existe, lista llena) y **errores de archivo o disco** (archivo dañado, no se puede leer o guardar): solo la línea `Error: ...`, sin ayuda, porque la ayuda no arregla un id ni un problema del archivo.

Los avisos con código 0, como `La tarea 1 ya estaba completada.`, no llevan ayuda.

- **Tarea vacía** (`add`, `add ""` o solo espacios): `Error: la tarea no puede estar vacía.` Se comprueba antes de leer el archivo, así que sale aunque `tasks.json` esté dañado o su carpeta no exista. En Windows PowerShell 5.1, `add ""` llega al programa sin el argumento vacío, por eso se trata igual que `add`.
- **Id no válido** (`done`, `undone`, `delete`, `add -n`): solo se acepta un número entero entre 1 y 100, sin ceros delante (`1`, `42`). `done abc`, `done 0`, `done -1`, `done 01`, `done +1` o `done 1.5` dan `Error: el id tiene que ser un número positivo: <valor>`. Un número bien escrito fuera de rango (`done 101`, `done 1000000000000000000`) da `Error: el id tiene que estar entre 1 y 100: <valor>`. Si el valor tiene más de 20 caracteres, se muestran 20 y `…`. Si ningún id es válido (mal escrito o fuera de rango), el archivo no se lee. Con varios ids, cada error sale en su línea y los demás se aplican (ver [done](#done-marcar-una-tarea-como-hecha)).
- **Sin ningún id** (`done`, o `done ""` en PowerShell 5.1): `Error: el id tiene que ser un número positivo.` Es un error de uso, así que lleva la ayuda debajo.
- **Tarea que no existe** (`done 99`, `undone 99`, `delete 99`): `Error: no existe la tarea 99.`
- **Tarea que ya existe** (`add -n 34` con la tarea 34 ocupada): `Error: ya existe la tarea 34.`
- **Lista llena** (`add` sin `-n` con 100 tareas): `Error: no se pueden crear más tareas: ya hay 100.` Sin ayuda y sin guardar. Si borras una tarea, vuelve a haber un número libre y el siguiente `add` lo usa.
- **Fuera de rango** (`add -n 101`, `done 150`, `delete 1 150 3`): `Error: el id tiene que estar entre 1 y 100: <valor>`. Sin ayuda. Con varios ids, los demás se aplican igual.
- **Comando o argumentos no válidos**: comando desconocido, opción desconocida (`add --x`), varias palabras sin comillas (`add Comprar pan`), un texto que parece una opción (`add -pan`) o `-n` sin número (`add -n`). Es `Error: comando o argumentos no válidos.` En Windows PowerShell 5.1, `add -n ""` llega como `add -n` y da este mismo error. `add -n "" "x"` llega como `add -n x`: el texto queda vacío y da `Error: la tarea no puede estar vacía.` con ayuda.
- **Falta el comando** (`python -m todo`): `Error: falta el comando.`
- **Archivo de tareas dañado**: `Error: tasks.json está dañado.` (el mensaje dice siempre `tasks.json`, aunque `TODO_FILE` apunte a otro archivo). El programa no toca el archivo. Se considera dañado si:
  - no es JSON válido o no está en UTF-8;
  - no tiene la estructura esperada: `tasks`, y cada tarea con `id` (entero), `text` (texto) y `done` (`true` o `false`);
  - tiene más de 100 tareas;
  - algún `id` no es entero (`1.0`), es menor que 1 o es mayor que 100;
  - hay dos tareas con el mismo `id`;
  - el JSON está anidado de forma extrema.
- **Errores de disco**: si no se puede leer o guardar el archivo, el mensaje dice la ruta y el motivo: `Error: no se puede leer <ruta>: <motivo>.` o `Error: no se puede guardar en <ruta>: <motivo>.` Motivos posibles: `la carpeta no existe`, `es una carpeta, no un archivo`, `permiso denegado` y `error del sistema (<detalle>)`. Al guardar, también `el texto tiene caracteres no válidos` (solo si alguien edita `tasks.json` a mano con un sustituto Unicode suelto, como `"\ud800"`; el original queda intacto). Ejemplo, con `$env:TODO_FILE = "C:\no\existe\tareas.json"` y `python -m todo list`:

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

Los tests están en `tests/` (`test_core.py`, `test_storage.py`, `test_cli.py`, con `helpers.py` compartido). Usan un archivo temporal mediante `TODO_FILE`, así que **nunca tocan tu `tasks.json`**.
