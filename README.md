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
