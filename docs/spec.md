---
tags:
  - portfolio/todo-cli
---

# 📋 Especificación de todo-cli

> [!info] Reglas generales
> - Python, **solo biblioteca estándar**. Tests con `unittest`.
> - Código y nombres en **inglés**; comentarios y docstrings en **español**, explicando el porqué. Textos que ve el usuario en **español**.
> - Código de salida: `0` si todo va bien, `1` si hay un error del usuario.
> - Formato de los errores (código `1`, por stderr): primero `Error: <mensaje>`. Los errores de uso (comando o argumentos no válidos, falta el comando, tarea vacía, `done`/`undone`/`delete` sin ningún id) añaden una línea en blanco y debajo la ayuda general. Los errores de id (mal escrito, fuera de rango, no existe, ya existe, lista llena) y los de archivo o disco llevan solo la línea `Error: <mensaje>`. Los avisos con código `0` y las salidas normales no llevan ayuda.

---

## 🧾 Comandos

| Comando | Qué hace | Salida de ejemplo |
| --- | --- | --- |
| `add "<texto>"` | Añade una tarea pendiente | `Tarea 1 añadida: Comprar pan` |
| `add -n <N> "<texto>"` | Añade una tarea con el número N (si está libre) | `Tarea 34 añadida: Llamar a Ana` |
| `list` | Muestra todas las tareas | `[ ] 1. Comprar pan`<br>`[x] 2. Llamar a Ana` |
| `list --pending` | Solo las pendientes | `[ ] 1. Comprar pan` |
| `done <id> [id …]` | Marca una o varias tareas como hechas | `Tarea 1 completada: Comprar pan` |
| `undone <id> [id …]` | Marca una o varias tareas como pendientes | `Tarea 1 marcada como pendiente: Comprar pan` |
| `delete <id> [id …]` | Borra una o varias tareas | `Tarea 1 borrada: Comprar pan` |

Si no hay tareas, `list` muestra: `No hay tareas.` Si no hay tareas pendientes, `list --pending` muestra lo mismo.

- `add` sin texto (o con `""` o solo espacios) da `Error: la tarea no puede estar vacía.` → salida 1. `add` sin texto y `add ""` son equivalentes: en Windows PowerShell 5.1, `add ""` llega al programa sin el argumento vacío.
- Si escribes varias palabras sin comillas o una opción desconocida, el programa muestra `Error: comando o argumentos no válidos.` y debajo la ayuda → salida 1. Lo mismo pasa con un texto que empieza por `-` y parece una opción (`-pan`, `--urgente`). En cambio, un texto que empieza por `-` pero parece un número (`add -1`) o tiene espacios (`add "- pan"`, `add "-pan de ayer"`) se guarda tal cual (salvo que empiece por `-n`, ver la viñeta de `add -n`). Para un texto que empieza por `-` y da error, usa `--` (`add -- "-pan"` guarda `-pan`). Es una limitación conocida que se mantiene.
- `add --help` muestra `uso: todo add [-h] [-n N] [texto]`, con la opción `-n, --numero N  número que tendrá la tarea`.
- `add -n N "<texto>"` o `add --numero N "<texto>"` (también `add "<texto>" -n N`) crea la tarea con el número N si está entre 1 y 100 y libre, aunque sea el de una tarea borrada: `Tarea 34 añadida: …`. Si ese número ya existe: `Error: ya existe la tarea 34.` → salida 1, sin ayuda y sin guardar. N mal escrito (`0`, `01`, `abc`) da el error de id `Error: el id tiene que ser un número positivo: <valor>` (sin ayuda). N bien escrito pero mayor que 100 (`101`, `1234567890123456789`) da `Error: el id tiene que estar entre 1 y 100: <valor>` (sin ayuda; el valor se recorta a 20 caracteres y se añade `…`). N vacío con texto (`add -n "" "x"`) da `Error: el id tiene que ser un número positivo.` (sin los dos puntos ni el valor, también sin ayuda). El texto vacío se comprueba antes que N: `add -n 34 ""` y `add -n ""` dan `Error: la tarea no puede estar vacía.` con ayuda. En Windows PowerShell 5.1, `""` se pierde: `add -n ""` llega como `add -n` y da `Error: comando o argumentos no válidos.` con ayuda; `add -n "" "x"` llega como `add -n x`, toma `x` como N y el texto queda vacío, así que da `Error: la tarea no puede estar vacía.` con ayuda (no el error de id). El `add` sin `-n` no continúa desde N: usa siempre el menor número libre (ver la decisión de ids).
- `-n` es estricto. El valor va en una palabra aparte (`-n 12`, `--numero 12`): `-n12`, `-n=5`, `-nota` o `--numero=5` dan `Error: comando o argumentos no válidos.` con ayuda, antes de leer el archivo. Tampoco admite espacios alrededor del número: `-n " 1 "` da el error de id con el valor, a diferencia de `done`, `undone` y `delete`. Las opciones solo se aceptan con su nombre completo (`--num` y `list --pend` dan el error de uso), y un texto que empieza por `-n` necesita `--` (`add -- "-nota de ayer"`).
- `done`, `undone` y `delete` aceptan uno o varios ids, separados por espacios, comas o ambos, también dentro de comillas: `delete 1 2 3`, `delete 1,2,3`, `delete 1, 2 3`, `delete "1, 2"`. Los espacios alrededor de un id no importan (`delete " 3 "`) y los repetidos cuentan una vez.
- Se hace lo que se puede, en el orden escrito. Cada id válido se aplica con su línea (`Tarea 1 borrada: …`, `Tarea 1 completada: …` o `Tarea 1 marcada como pendiente: …`) o su aviso. Cada id mal escrito da `Error: el id tiene que ser un número positivo: <valor>`, cada id bien escrito mayor que 100 da `Error: el id tiene que estar entre 1 y 100: <valor>` y cada id que no existe da `Error: no existe la tarea 99.` Si el valor pasa de 20 caracteres, se recorta a 20 y se añade `…`. Ningún error de id lleva ayuda, aunque sea uno solo. Por ejemplo, `delete 1 abc 3` da `Tarea 1 borrada: Comprar pan`, `Error: el id tiene que ser un número positivo: abc` y `Tarea 3 borrada: Llamar a Ana`, con salida 1.
- Código de salida: `1` si algún id falló, `0` si no. Los avisos no son errores.
- Un id válido es un entero de 1 a 100, sin ceros delante (`1`, `42`). Un valor con ceros delante (`01`), con signo (`+1`) o que no es un entero (`abc`, `1.5`) cuenta como mal escrito. Un entero bien escrito mayor que 100 (`101`, `150`) cuenta como fuera de rango.
- Sin ningún id (`delete`, `delete ","` o `done ""` en PowerShell 5.1) da `Error: el id tiene que ser un número positivo.` y debajo la ayuda → salida 1. Si ningún id es válido (mal escrito o fuera de rango), no se lee `tasks.json`: por ejemplo, `done 150` y `add -n 101` no lo leen.
- Si `tasks.json` está dañado o hay un error de disco, no se aplica ningún id: sale solo ese error, sin ayuda. El archivo se guarda una vez al final y solo si algo cambió. Las líneas de éxito salen después de guardar: si el guardado falla, solo sale el error de guardado y no se ha borrado ni marcado nada.
- `done` sobre una tarea ya hecha muestra `La tarea 1 ya estaba completada.` → salida 0. `undone` sobre una tarea ya pendiente muestra `La tarea 1 ya estaba pendiente.` → salida 0. Son avisos, no errores: no llevan ayuda y no modifican el archivo.
- `done --help` muestra `uso: todo done [-h] [id ...]`, con `id  uno o varios números de tarea, separados por espacios o comas`. `undone --help` y `delete --help` cambian solo el nombre del comando.

---

## 💾 Dónde se guardan

- Archivo `tasks.json` en la carpeta actual.
- Si existe la variable de entorno `TODO_FILE`, se usa esa ruta. Así los tests trabajan con un archivo temporal y **nunca tocan tus tareas reales**.
- Se guarda en **UTF-8** (tildes, ñ y emojis tienen que funcionar).
- La carpeta del archivo tiene que existir: el programa **no** la crea.
- Si el archivo no existe pero su carpeta sí, no es un error: se trata como lista vacía y se crea al añadir la primera tarea.
- Guardado seguro: primero se escribe en `<archivo>.tmp` y después se reemplaza el original. Si el guardado falla (disco lleno, archivo bloqueado, interrupción), el original queda intacto y el `.tmp` se borra.
- Errores de disco (sin ayuda): `Error: no se puede leer <ruta>: <motivo>.` y `Error: no se puede guardar en <ruta>: <motivo>.`, con motivos `la carpeta no existe`, `es una carpeta, no un archivo`, `permiso denegado` o `error del sistema (<detalle>)`. Al guardar, además, `el texto tiene caracteres no válidos` (solo si alguien edita `tasks.json` a mano con un sustituto Unicode suelto, como `"\ud800"`).

```json
{
  "tasks": [
    {"id": 1, "text": "Comprar pan", "done": false},
    {"id": 2, "text": "Llamar a Ana", "done": true}
  ]
}
```

> [!important] Decisión: política de IDs
> - Hay como mucho **100 tareas**, numeradas del 1 al 100.
> - `add` sin `-n` usa el **menor número libre**. Con las tareas 1, 2, 3 y 4, si borras la 2 y luego añades una, la nueva es la 2. Con las tareas 1 y 3 borradas, los siguientes `add` dan 1 y luego 3.
> - Con 100 tareas, `add` sin `-n` falla con `Error: no se pueden crear más tareas: ya hay 100.` y no guarda nada. Si se borra una, por ejemplo la 50, el siguiente `add` crea la 50.
> - Con `add -n N` se puede usar **a propósito** un número libre entre 1 y 100, también el de una tarea borrada. Un `add` posterior sin `-n` no continúa desde N: usa el menor libre.
> - El archivo guarda las tareas ordenadas por id y sin `next_id`. Un archivo antiguo con `next_id` se carga igual y ese campo se quita en el siguiente guardado.
>
> Motivo: reutilizar el menor número libre evita quedarse sin números al llegar al 100. El límite de cantidad y el de número coinciden, porque con menos de 100 tareas siempre queda un número libre entre 1 y 100.
>
> Riesgo aceptado: un comando escrito antes (por ejemplo `done 2`) puede actuar sobre otra tarea si el 2 se ha reutilizado.

---

## ⚠️ Casos difíciles (para el tester y el reviewer)

En la columna de comportamiento, "ayuda" es la ayuda general (ver las reglas generales). Los errores de uso salen con `Error: ...` y después la ayuda; los de id (mal escrito, fuera de rango, no existe, ya existe, lista llena) y los de archivo o disco salen solo con `Error: ...`.

| Caso | Comportamiento esperado |
| --- | --- |
| `add ""` o `add "   "` | `Error: la tarea no puede estar vacía.` y después la ayuda → salida 1 |
| `add` sin texto | Igual que `add ""`: `Error: la tarea no puede estar vacía.` y después la ayuda → salida 1 |
| `add ""` con `tasks.json` dañado o carpeta inexistente | Sale el error de tarea vacía (con ayuda): el texto se valida antes de leer el archivo, así que no se toca el disco |
| `add` con espacios alrededor | Se guarda sin esos espacios: `"  pan  "` → `"pan"` |
| `add Comprar pan` (sin comillas) | `Error: comando o argumentos no válidos.` y después la ayuda → salida 1 |
| `add --x` / `add -pan` | Igual: `Error: comando o argumentos no válidos.` y después la ayuda → salida 1 |
| `add -- "-pan"` | Guarda `-pan` (limitación conocida: un texto que parece una opción va después de `--`) |
| `add -1` / `add "- pan"` / `add "-pan de ayer"` | Se guardan tal cual: no parecen opciones (son un número o tienen espacios, y no empiezan por `-n`; ver la fila siguiente) |
| `add "-nota de ayer"` / `add "-n 1"` | `Error: comando o argumentos no válidos.` y después la ayuda → salida 1. Un texto que empieza por `-n` no se guarda aunque tenga espacios: usa `--` |
| `add -nota` / `add -n12 x` / `add -n=5 x` / `add --numero=5 x` | `Error: comando o argumentos no válidos.` y después la ayuda → salida 1, antes de leer el archivo (con `tasks.json` dañado sale el mismo error). `add -n 12 x` y `add --numero 13 y` sí funcionan |
| `add --num 5 x` / `list --pend` | `Error: comando o argumentos no válidos.` y después la ayuda → salida 1: las opciones solo se aceptan con su nombre completo |
| `add -- -nota` / `add -- "-nota de ayer"` / `add -n 5 -- -nota` | Después de `--` el texto se guarda tal cual, sin mirar si parece opción. `add -n 5 -- -nota` da `Tarea 5 añadida: -nota` → salida 0 |
| `done 1` cuando ya está hecha | `La tarea 1 ya estaba completada.` → salida 0, sin ayuda y sin modificar el archivo |
| `undone 1` cuando ya está pendiente | `La tarea 1 ya estaba pendiente.` → salida 0, sin ayuda y sin modificar el archivo |
| `done 99` / `undone 99` / `delete 99` (no existe) | `Error: no existe la tarea 99.` → salida 1, sin ayuda |
| `delete 2` y luego `add Nueva` (tenía 1, 2, 3 y 4) | `Tarea 2 añadida: Nueva`: el `add` sin `-n` usa el menor id libre |
| `delete 1` y `delete 3` (tenía 1, 2, 3 y 4) y luego dos `add` sin `-n` | `Tarea 1 añadida: …` y después `Tarea 3 añadida: …` |
| `list` con una tarea nueva que reutiliza el 2 (había 1 y 3) | `[ ] 1. …`, `[ ] 2. …`, `[ ] 3. …`: sale ordenada por id. El archivo también se guarda ordenado |
| `done abc` / `done -1` / `done 0` | `Error: el id tiene que ser un número positivo: abc` (o `: -1`, `: 0`) → salida 1, sin ayuda |
| `done 01` / `done +1` / `done 1.5` | Igual, con el valor: `Error: el id tiene que ser un número positivo: 01` (o `+1`, `1.5`) → salida 1, sin ayuda |
| `done` sin id / `done ","` / `done ""` | `Error: el id tiene que ser un número positivo.` y después la ayuda → salida 1 (en PowerShell 5.1, `done ""` llega sin argumento) |
| `done` con un id de miles de dígitos | `Error: el id tiene que estar entre 1 y 100:` seguido de los primeros 20 caracteres y `…` → salida 1, sin ayuda y sin traceback |
| `done abc` con `tasks.json` dañado | Sale el error de id (sin ayuda). Si ningún id es válido (mal escrito o fuera de rango), no se lee el archivo; vale también para `done 150` |
| `delete 1,2,3` / `delete 1, 2 3` / `delete "1, 2"` / `delete 1 2 3` | Cada id da su línea, en el orden escrito → salida 0 si todos van bien |
| `delete " 3 "` | Igual que `delete 3`: los espacios alrededor no importan |
| `done 1 1` / `delete abc abc` | Los repetidos cuentan una vez: `done 1 1` da una sola línea; `delete abc abc` da un solo error (`…: abc`) |
| `delete 1 abc 3` (existen 1 y 3) | `Tarea 1 borrada: …`, `Error: el id tiene que ser un número positivo: abc` y `Tarea 3 borrada: …` → salida 1, sin ayuda; se guarda lo que se aplicó |
| `delete 1 99` (existe 1) | `Tarea 1 borrada: …` y `Error: no existe la tarea 99.` → salida 1, sin ayuda; se guarda el borrado de la 1 |
| `done 1 2` con la 1 ya hecha y la 2 pendiente | `La tarea 1 ya estaba completada.` y `Tarea 2 completada: …` → salida 0 |
| `done 150` | `Error: el id tiene que estar entre 1 y 100: 150` → salida 1, sin ayuda |
| `done 1000000000000000000` (19 dígitos) | `Error: el id tiene que estar entre 1 y 100: 1000000000000000000` → salida 1, sin ayuda |
| `delete 1 150 3` (existen 1 y 3) | `Tarea 1 borrada: …`, `Error: el id tiene que estar entre 1 y 100: 150` y `Tarea 3 borrada: …` → salida 1, sin ayuda; se guarda lo que se aplicó |
| `done 100` (no existe la tarea 100) | `Error: no existe la tarea 100.` → salida 1, sin ayuda |
| `add -n 34 "Llamar a Ana"` (el 34 está libre) | `Tarea 34 añadida: Llamar a Ana` → salida 0. El siguiente `add` sin `-n` no continúa desde el 34: usa el menor id libre (con la lista vacía, el 1) |
| `add -n 34 "…"` (la tarea 34 ya existe) | `Error: ya existe la tarea 34.` → salida 1, sin ayuda y sin guardar |
| `add -n 34 "…"` (la tarea 34 se borró antes) | `Tarea 34 añadida: …`: el número antiguo se puede usar a propósito |
| `add -n 0` / `add -n 01` / `add -n abc` | `Error: el id tiene que ser un número positivo: <valor>` → salida 1, sin ayuda |
| `add -n 101` / `add -n 1234567890123456789` | `Error: el id tiene que estar entre 1 y 100: <valor>` → salida 1, sin ayuda y sin guardar |
| `add -n 100 "x"` (el 100 está libre) | `Tarea 100 añadida: x` → salida 0 |
| `add -n 34 ""` | `Error: la tarea no puede estar vacía.` y después la ayuda → salida 1: el texto se comprueba antes que el número |
| `add -n " 1 " x` | `Error: el id tiene que ser un número positivo:  1 ` → salida 1, sin ayuda. `-n` no quita los espacios alrededor, a diferencia de `done`, `undone` y `delete` (`delete " 3 "` funciona) |
| `add -n ""` | PowerShell 5.1: llega como `add -n` → `Error: comando o argumentos no válidos.` y después la ayuda → salida 1. Otras shells: `Error: la tarea no puede estar vacía.` y después la ayuda → salida 1 (el texto se comprueba antes que N) |
| `add -n "" "x"` | PowerShell 5.1: llega como `add -n x`. N es `x` y el texto queda vacío → `Error: la tarea no puede estar vacía.` y después la ayuda → salida 1. Otras shells: `Error: el id tiene que ser un número positivo.` sin ayuda → salida 1 |
| Lista vacía (se borró la única tarea, que era la 3) y luego `add Nueva` | `Tarea 1 añadida: Nueva`: el menor id libre es el 1 |
| 100 tareas y `add "x"` sin `-n` | `Error: no se pueden crear más tareas: ya hay 100.` → salida 1, sin ayuda y sin guardar |
| 100 tareas, se borra la 50 y luego `add "x"` | `Tarea 50 añadida: x`: la lista vuelve a tener 100 y el siguiente `add` sin `-n` da la lista llena |
| `done 1 2` con fallo al guardar (disco lleno, archivo bloqueado) | Solo `Error: no se puede guardar en <ruta>: <motivo>.` → salida 1, sin ayuda. No sale ninguna línea de éxito y ni la 1 ni la 2 cambian |
| `delete 1 2` con `tasks.json` dañado | Solo `Error: tasks.json está dañado.` → salida 1, sin ayuda. No se borra nada |
| `tasks.json` no existe (su carpeta sí) | Se trata como lista vacía; se crea al añadir la primera tarea |
| `TODO_FILE` apunta a una carpeta que no existe | `Error: no se puede leer <ruta>: la carpeta no existe.` → salida 1, sin ayuda |
| `TODO_FILE` apunta a una carpeta | `Error: no se puede leer <ruta>: es una carpeta, no un archivo.` → salida 1, sin ayuda |
| Fallo al guardar (disco lleno, archivo bloqueado) | `Error: no se puede guardar en <ruta>: <motivo>.` → salida 1, sin ayuda; el original queda intacto y se borra el `.tmp` |
| Texto guardado con un sustituto Unicode suelto (`"\ud800"`, solo si se edita `tasks.json` a mano) | `Error: no se puede guardar en <ruta>: el texto tiene caracteres no válidos.` → salida 1, sin ayuda; el original queda intacto |
| `tasks.json` dañado: no es JSON válido o no es UTF-8; estructura incorrecta; más de 100 tareas; algún `id` que no sea entero (`1.0`), menor que 1 o mayor que 100; ids repetidos; JSON anidado de forma extrema | `Error: tasks.json está dañado.` → salida 1, sin ayuda y **sin sobrescribirlo**. Un archivo de una versión antigua con ids mayores que 100 entra aquí: hay que editarlo a mano |
| `tasks.json` antiguo con `next_id` (cualquier valor) | Se carga sin error. El siguiente guardado lo escribe sin `next_id` |
| `add` sin `-n` con una tarea nueva que reutiliza un id borrado y un `done` con el id antiguo | El `done` actúa sobre la tarea nueva: es el riesgo aceptado de la decisión de ids |
| Texto con tildes o emojis | Se guarda y se muestra bien |
| Comando desconocido (`foo`) | `Error: comando o argumentos no válidos.` y después la ayuda → salida 1 |
| Sin comando (`python -m todo`) | `Error: falta el comando.` y después la ayuda → salida 1 |

---

## 🚫 Fuera de alcance (para no complicarlo)

- Fechas, prioridades o etiquetas → posibles mejoras para más adelante.
- Varios usuarios o sincronización.
