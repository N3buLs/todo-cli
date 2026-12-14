---
tags:
  - portfolio/todo-cli
---

# 📋 Especificación de todo-cli

> [!info] Reglas generales
> - Python, **solo biblioteca estándar**. Tests con `unittest`.
> - Código en **inglés**. Textos que ve el usuario en **español**.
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

Si no hay tareas, `list` muestra: `No hay tareas.`

---

## 💾 Dónde se guardan

- Archivo `tasks.json` en la carpeta actual.
- Si existe la variable de entorno `TODO_FILE`, se usa esa ruta. Así los tests trabajan con un archivo temporal y **nunca tocan tus tareas reales**.
- Se guarda en **UTF-8** (tildes, ñ y emojis tienen que funcionar).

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

| Caso | Comportamiento esperado |
| --- | --- |
| `add ""` o `add "   "` | `Error: la tarea no puede estar vacía.` → salida 1 |
| `add` con espacios alrededor | Se guarda sin esos espacios: `"  pan  "` → `"pan"` |
| `done 99` (no existe) | `Error: no existe la tarea 99.` → salida 1 |
| `done abc` / `done -1` / `done 0` | `Error: el id tiene que ser un número positivo.` → salida 1 |
| `done 1` cuando ya está hecha | `La tarea 1 ya estaba completada.` → salida 0 |
| `tasks.json` no existe | Se trata como lista vacía; se crea al añadir la primera tarea |
| `tasks.json` corrupto (no es JSON válido) | `Error: tasks.json está dañado.` → salida 1, **sin sobrescribirlo** |
| Texto con tildes o emojis | Se guarda y se muestra bien |
| Comando desconocido / sin comando | Muestra la ayuda → salida 1 |

---

## 🚫 Fuera de alcance (para no complicarlo)

- Fechas, prioridades o etiquetas → posibles mejoras para más adelante.
- Varios usuarios o sincronización.

