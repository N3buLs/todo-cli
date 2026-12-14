---
tags:
  - portfolio/todo-cli
---

# 📋 Especificación de todo-cli

> [!info] Reglas generales
> - Python, **solo biblioteca estándar**. Tests con `unittest`.
> - Código y nombres en **inglés**; comentarios y docstrings en **español**, explicando el porqué. Textos que ve el usuario en **español**.
> - Código de salida: `0` si todo va bien, `1` si hay un error del usuario (todos los mensajes de error empiezan por `Error:`).

---

## 🧾 Comandos

| Comando | Qué hace | Salida de ejemplo |
| --- | --- | --- |
| `add "<texto>"` | Añade una tarea pendiente | `Tarea 1 añadida: Comprar pan` |
| `list` | Muestra todas las tareas | `[ ] 1. Comprar pan`<br>`[x] 2. Llamar a Ana` |
| `list --pending` | Solo las pendientes | `[ ] 1. Comprar pan` |
| `done <id>` | Marca una tarea como hecha | `Tarea 1 completada: Comprar pan` |
| `delete <id>` | Borra una tarea | `Tarea 1 borrada: Comprar pan` |

> [!warning] `done` y `delete`: pendientes del siguiente encargo; todavía no están implementados.

Si no hay tareas, `list` muestra: `No hay tareas.` Si no hay tareas pendientes, `list --pending` muestra lo mismo.

- `add` sin texto (o con `""` o solo espacios) da `Error: la tarea no puede estar vacía.` → salida 1. `add` sin texto y `add ""` son equivalentes: en Windows PowerShell 5.1, `add ""` llega al programa sin el argumento vacío.
- Si escribes varias palabras sin comillas, una opción desconocida o un texto que empieza por `-`, el programa muestra la ayuda y después `Error: comando o argumentos no válidos.` → salida 1. Para un texto que empieza por `-`, usa `--` (`add -- "-pan"` guarda `-pan`). Es una limitación conocida que se mantiene.
- `add --help` muestra `uso: todo add [-h] [texto]`.

---

## 💾 Dónde se guardan

- Archivo `tasks.json` en la carpeta actual.
- Si existe la variable de entorno `TODO_FILE`, se usa esa ruta. Así los tests trabajan con un archivo temporal y **nunca tocan tus tareas reales**.
- Se guarda en **UTF-8** (tildes, ñ y emojis tienen que funcionar).
- La carpeta del archivo tiene que existir: el programa **no** la crea.
- Si el archivo no existe pero su carpeta sí, no es un error: se trata como lista vacía y se crea al añadir la primera tarea.
- Guardado seguro: primero se escribe en `<archivo>.tmp` y después se reemplaza el original. Si el guardado falla (disco lleno, archivo bloqueado, interrupción), el original queda intacto y el `.tmp` se borra.
- Errores de disco: `Error: no se puede leer <ruta>: <motivo>.` y `Error: no se puede guardar en <ruta>: <motivo>.`, con motivos `la carpeta no existe`, `es una carpeta, no un archivo`, `permiso denegado` o `error del sistema (<detalle>)`.

```json
{
  "next_id": 3,
  "tasks": [
    {"id": 1, "text": "Comprar pan", "done": false},
    {"id": 2, "text": "Llamar a Ana", "done": true}
  ]
}
```

> [!important] Decisión: los IDs no se reutilizan
> Si borras la tarea 2, la siguiente tarea nueva **no** será la 2. Por eso se guarda `next_id`.
> Motivo: si reutilizas IDs, un `done 2` que escribiste antes podría completar una tarea distinta.

---

## ⚠️ Casos difíciles (para el tester y el reviewer)

> [!warning] Los casos de `done` y `delete` son pendientes del siguiente encargo; todavía no están implementados.

| Caso | Comportamiento esperado |
| --- | --- |
| `add ""` o `add "   "` | `Error: la tarea no puede estar vacía.` → salida 1 |
| `add` sin texto | Igual que `add ""`: `Error: la tarea no puede estar vacía.` → salida 1 |
| `add ""` con `tasks.json` dañado o carpeta inexistente | Sale el error de tarea vacía: el texto se valida antes de leer el archivo, así que no se toca el disco |
| `add` con espacios alrededor | Se guarda sin esos espacios: `"  pan  "` → `"pan"` |
| `add Comprar pan` (sin comillas) | Muestra la ayuda y después `Error: comando o argumentos no válidos.` → salida 1 |
| `add --x` / `add -pan` | Igual: ayuda y después `Error: comando o argumentos no válidos.` → salida 1 |
| `add -- "-pan"` | Guarda `-pan` (limitación conocida: un texto que empieza por `-` va después de `--`) |
| `done 99` (no existe) | `Error: no existe la tarea 99.` → salida 1 |
| `done abc` / `done -1` / `done 0` | `Error: el id tiene que ser un número positivo.` → salida 1 |
| `done 1` cuando ya está hecha | `La tarea 1 ya estaba completada.` → salida 0 |
| `tasks.json` no existe (su carpeta sí) | Se trata como lista vacía; se crea al añadir la primera tarea |
| `TODO_FILE` apunta a una carpeta que no existe | `Error: no se puede leer <ruta>: la carpeta no existe.` → salida 1 |
| `TODO_FILE` apunta a una carpeta | `Error: no se puede leer <ruta>: es una carpeta, no un archivo.` → salida 1 |
| Fallo al guardar (disco lleno, archivo bloqueado) | `Error: no se puede guardar en <ruta>: <motivo>.` → salida 1; el original queda intacto y se borra el `.tmp` |
| `tasks.json` dañado: no es JSON válido o no es UTF-8; estructura incorrecta; `next_id` o algún `id` menor que 1; algún `id` mayor o igual que `next_id`; ids repetidos; JSON anidado de forma extrema | `Error: tasks.json está dañado.` → salida 1, **sin sobrescribirlo** |
| Texto con tildes o emojis | Se guarda y se muestra bien |
| Comando desconocido (`foo`) | Muestra la ayuda y después `Error: comando o argumentos no válidos.` → salida 1 |
| Sin comando (`python -m todo`) | Muestra la ayuda y después `Error: falta el comando.` → salida 1 |

---

## 🚫 Fuera de alcance (para no complicarlo)

- Fechas, prioridades o etiquetas → posibles mejoras para más adelante.
- Varios usuarios o sincronización.