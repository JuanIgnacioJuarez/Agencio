---
name: agencio-backend
description: Convenciones del backend de Agencio (FastAPI, SQLAlchemy, PostgreSQL con RLS por agencia, funciones de IA con Claude). Usala antes de agregar o cambiar endpoints, tablas, migraciones, herramientas del asistente o llamadas a la IA en backend/.
---

# Backend de Agencio

SaaS multi-agencia para agencias de autos y motos. El contexto completo está en `docs/`.
Si algo choca, `docs/decisiones.md` manda sobre los PDF. Cada decisión nueva se anota ahí.

## Reglas que no se negocian

1. **Una agencia nunca ve datos de otra.** La agencia y el usuario salen siempre de la
   sesión (`DB`, `UsuarioActual` y `Dueno` en `app/api/deps.py`), nunca del cuerpo, de
   la URL ni de lo que pida el modelo. Row-Level Security lo garantiza también en la base.
2. **Toda tabla con datos de una agencia** lleva `agencia_id` y, en su migración,
   `ENABLE` + `FORCE ROW LEVEL SECURITY` y la política `aislamiento_agencia`.
   `tests/test_rol_app.py` falla si falta. Además:
   - sumala a `TABLAS` en `tests/test_rls.py` y a `crear_agencia` en `tests/conftest.py`;
   - si apunta a otra tabla de la agencia, usá una FK compuesta `(agencia_id, x_id)`
     contra una única `(agencia_id, id)`, así la base impide referencias cruzadas.
3. **Permisos por rol en el backend.** El vendedor no ve costos ni ganancias. Un recurso
   ajeno es 404, no 403.
4. **IA:** toda llamada pasa por `app/ia/llamada.py` (`pedir` o `llamar`), que registra
   tokens y costo en `uso_ia` sin guardar contenido. Al modelo le llegan datos mínimos,
   escapados dentro de etiquetas XML. Los precios de cada modelo van en `app/ia/costos.py`.
5. **Secretos:** solo en `backend/.env`, que nunca se commitea.

## Estilo

- Código, nombres, docstrings y mensajes en español; los mensajes al usuario, de vos.
- Valores de enums sin tildes ni espacios (`dueno`, `en_preparacion`).
- Comentarios que explican el porqué, no el qué.
- Los endpoints que escriben son funciones reutilizables: las herramientas del asistente
  las llaman en vez de duplicar reglas.

## Migraciones

1. `uv run alembic revision --autogenerate -m "..."` desde `backend/`.
2. Revisá el orden: la restricción única que usan otras FK se crea antes que esas FK.
   Un enum que ya existe va con `postgresql.ENUM(..., create_type=False)`.
3. Agregá RLS a mano (regla 2) y que el `downgrade` deshaga todo.
4. `uv run alembic upgrade head`, y probá `downgrade -1` y de nuevo `upgrade head`.
   Los tests migran `agencio_test` solos.
5. **Antes de `downgrade -1`, confirmá con `alembic current` que la base está en la
   migración nueva.** Si el `upgrade` falló, la base sigue en la anterior y `downgrade -1`
   deshace una migración que ya andaba (y sus datos). No filtres la salida de alembic con
   `grep`: un error escondido parece un éxito.

## Tests y verificación

- `uv run pytest` y `uv run ruff check . && uv run ruff format .` desde `backend/`.
- Los tests usan clientes de IA falsos (`tests/ia_falsa.py`): nunca la API real.
- Los scripts que llaman a la API real (`scripts/probar_asistente.py`, `evals/`) cuestan
  plata: los corre el usuario, no Claude.

## Tareas frecuentes

- **Agregar una herramienta al asistente interno:** seguí [herramienta-nueva.md](herramienta-nueva.md).
