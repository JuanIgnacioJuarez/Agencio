# Agencio

Plataforma de gestión por suscripción para agencias de vehículos, con asistente de IA integrado.
Contexto completo en [`docs/`](docs/): documento de proyecto, modelo de entidades y [`decisiones.md`](docs/decisiones.md).

## Estructura

```
backend/   API REST: Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17
frontend/  React + TypeScript con Vite
docs/      Documento de proyecto y decisiones
```

## Requisitos locales

- [uv](https://docs.astral.sh/uv/) (instala Python 3.13 solo para el proyecto)
- PostgreSQL 17 (`brew install postgresql@17 && brew services start postgresql@17`)
- Node 22

## Backend

```bash
cd backend
cp .env.example .env
createdb agencio && createdb agencio_test
uv sync
uv run alembic upgrade head
# Una sola vez: habilitar el login del rol de la app (la migración lo crea sin contraseña)
psql -d postgres -c "ALTER ROLE agencio_app LOGIN PASSWORD 'agencio_local'"
uv run fastapi dev app/main.py     # http://localhost:8000/docs
uv run pytest
uv run ruff check . && uv run ruff format .
```

### Base de datos y aislamiento por agencia

- La API se conecta como `agencio_app`: no es dueño de las tablas, no es superusuario y no puede saltarse Row-Level Security.
- Las migraciones corren con el dueño de las tablas (`MIGRATIONS_DATABASE_URL`).
- Cada transacción fija `app.agencia_id` (`fijar_agencia` en `app/db/session.py`) y las políticas solo dejan ver y escribir filas de esa agencia. Sin agencia fijada no se ve nada.

### API (v1 hasta ahora)

Documentación interactiva en `http://localhost:8000/docs` (botón **Authorize** con el token del login).

| Endpoint | Quién | Qué hace |
|---|---|---|
| `POST /auth/registro` | público | Alta de agencia + primera sucursal + dueño; devuelve la sesión |
| `POST /auth/login` | público | Email y contraseña → token de sesión (JWT, 12 h) |
| `GET /auth/yo` · `POST /auth/cambiar-password` | logueado | Datos propios · cambio de contraseña |
| `GET /sucursales` | todos | Sucursales de la agencia |
| `POST/PATCH /sucursales` · `GET/POST/PATCH /usuarios` | dueño | Sucursales y vendedores (se desactivan, no se borran) |
| `GET/POST/PATCH /vehiculos` | todos | Stock; el vendedor no ve ni carga el costo |
| `DELETE /vehiculos/{id}` | dueño | Archiva (pasa a retirado) |
| `POST /vehiculos/carga-rapida` | todos | Texto libre → borrador de vehículo con lo que falta completar (no se guarda solo) |
| `POST /vehiculos/{id}/descripcion` | todos | Borrador del texto de venta con Claude Haiku (no se guarda solo) |
| `GET /uso-ia` | dueño | Tokens, costo y latencia de las llamadas a la IA de la agencia |

- El login busca al usuario con la función `auth_buscar_usuario`, que corre como el rol acotado `agencio_auth`: es la única forma de leer un usuario sin tener la agencia fijada.
- El token solo lleva usuario y agencia. El rol y si el usuario sigue activo se leen de la base en cada request.
- Un vendedor nuevo tiene que cambiar la contraseña inicial antes de poder operar.

### IA (asistente Agencio)

- Credenciales: `ant auth login` o una clave en `ANTHROPIC_API_KEY` del `backend/.env` (nunca en git). Sin credenciales, los endpoints de IA responden 503.
- Toda llamada pasa por `app/ia/llamada.py`, que registra en `uso_ia` los tokens, el costo en USD (precios en `app/ia/costos.py`), la latencia y el `stop_reason`. **Nunca se guarda el contenido** del pedido ni de la respuesta.
- Al modelo solo le llegan datos públicos del vehículo (nunca costo ni patente), dentro de etiquetas XML y escapados.
- Los tests usan un cliente falso: no gastan tokens ni necesitan clave.
- **Carga rápida** (`app/ia/carga_rapida.py`): usa salidas estructuradas (`output_config.format`), así la respuesta siempre es un JSON con el esquema pedido. Después, el código aplica las reglas que el esquema no puede expresar (año posible, carrocería según el tipo, etc.).

#### Tasa de acierto de la carga rápida

`evals/casos_carga_rapida.json` tiene 20 textos de ejemplo con los campos que se esperan. El script llama a la API real (unas 20 llamadas a Haiku, menos de un centavo de dólar) y guarda el informe en `evals/resultados/`:

```bash
uv run python -m evals.carga_rapida              # todos los casos
uv run python -m evals.carga_rapida gol-minimo   # solo algunos, por id
```

Un campo que el caso no menciona tiene que venir vacío: así se mide también que el modelo no invente datos. Antes de cambiar el prompt o el modelo, corré los casos antes y después y compará.

### Tests

- Corren contra `agencio_test` (nunca contra otra base: `tests/conftest.py` lo verifica), la migran sola y la vacían entre tests.
- Se conectan como `agencio_app`, igual que la API, así prueban el aislamiento real.
- `tests/test_rls.py`: una agencia no puede leer, crear, modificar ni borrar datos de otra.
- `tests/test_rol_app.py`: el rol de la app no tiene privilegios y **toda tabla nueva** tiene RLS forzado con política. Si agregás una tabla y te olvidás de RLS, este test falla.

## Frontend

```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173
```
