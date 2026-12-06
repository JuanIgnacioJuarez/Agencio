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
uv run fastapi dev app/main.py     # http://localhost:8000/docs
uv run pytest
uv run ruff check . && uv run ruff format .
```

## Frontend

```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173
```
