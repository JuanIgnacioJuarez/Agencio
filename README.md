# Agencio

Plataforma de gestión por suscripción para agencias de vehículos, con asistente de IA integrado.
Contexto completo en [`docs/`](docs/): documento de proyecto, modelo de entidades y [`decisiones.md`](docs/decisiones.md).

## Estructura

```
backend/   API REST: Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17
frontend/  React + TypeScript con Vite, Tailwind, React Router y TanStack Query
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
| `GET /agencia` · `PATCH /agencia` | todos · dueño | Datos de la agencia (nombre, email, teléfono, WhatsApp); el slug no se cambia |
| `PUT/DELETE /agencia/logo` | dueño | Logo de la agencia (PNG con transparencia, hasta 600 px): va en el panel público y en el PDF |
| `GET/POST/PATCH /vehiculos` | todos | Stock; el vendedor no ve ni carga el costo. La lista busca por marca, modelo, versión, patente o año (`?buscar=`), filtra por origen y por consignados sin acuerdo (`?sin_acuerdo=true`) y trae la foto de portada |
| `DELETE /vehiculos/{id}` | dueño | Archiva (pasa a retirado) |
| `DELETE /vehiculos/{id}/definitivo` | dueño | Borra el vehículo con sus fotos e historial, si no tiene señas, presupuestos ni ventas |
| `POST/GET /vehiculos/{id}/traslados` | todos | Traslado a otra sucursal · historial de traslados |
| `GET /vehiculos/{id}/precios` | todos | Historial de cambios de precio |
| `GET /notificaciones` · `GET /notificaciones/resumen` | todos | Avisos propios (costo pendiente, cambio de precio de un vendedor) · cantidad sin leer |
| `POST /notificaciones/{id}/leida` · `POST /notificaciones/leidas` | todos | Marcar una o todas como leídas |
| `GET/POST /vehiculos/{id}/fotos` | todos | Fotos del vehículo; la primera es la portada (hasta 20) |
| `PUT /vehiculos/{id}/fotos/{foto}/portada` · `PUT .../fotos/orden` · `DELETE .../fotos/{foto}` | todos | Portada, orden y borrado (solo con el vehículo editable) |
| `POST /vehiculos/carga-rapida` | todos | Texto libre → borrador de vehículo con lo que falta completar (no se guarda solo) |
| `POST /vehiculos/{id}/descripcion` | todos | Borrador del texto de venta con Claude Haiku (no se guarda solo) |
| `GET/POST/PATCH /clientes` | todos | Clientes; el vendedor solo ve y edita los suyos. Búsqueda por nombre, DNI o teléfono. Solo el dueño los pasa a otro vendedor (`usuario_id`) |
| `GET/POST /presupuestos` | todos | Presupuestos; el vendedor solo los suyos y solo a sus clientes. Con seña descontada, forma de pago opcional y cotización del dólar. Filtro por estado (`?estado=vencido` incluye los vigentes cuya fecha pasó). Cada uno trae el nombre del cliente y del vehículo y su `link` online |
| `POST /presupuestos/{id}/aceptar` · `POST /presupuestos/{id}/rechazar` | todos | Respuesta del cliente (solo presupuestos vigentes) |
| `GET /presupuestos/{id}/pdf` | todos | PDF para mandarle al cliente, con número correlativo, foto, forma de pago y QR al link online. Se arma en cada descarga |
| `GET/POST /senas` · `GET /senas/{id}` | todos | Señas; registrar una pasa el vehículo a señado. El vendedor solo las suyas. Cada una trae el nombre del cliente y del vehículo |
| `POST /senas/{id}/devolver` · `POST /senas/{id}/perder` | todos | Cierra la seña y el vehículo vuelve a disponible |
| `GET/POST /ventas` · `GET /ventas/{id}` | todos | Ventas con pagos mixtos, seña aplicada y permutas (el vehículo que entra se da de alta). El vendedor solo las suyas, sin ganancia. Cada una trae el nombre del cliente, del vehículo y de quien vendió |
| `POST /ventas/{id}/anular` | dueño | Anula la venta: el vehículo vuelve al stock y la permuta se archiva |
| `POST /ventas/{id}/permutas/{pago}` | dueño | Destino de una permuta pendiente en la venta de un consignado (agencia o consignante) |
| `GET/POST /consignaciones` · `GET/PATCH /consignaciones/{id}` | dueño | Acuerdos de consignación (porcentaje, monto fijo o precio pactado); con el nombre del consignante y del vehículo, y lo que hay que liquidar (o por qué todavía no se puede) |
| `GET /consignaciones/{id}/cambios` | dueño | Historial de cambios del acuerdo |
| `POST /consignaciones/{id}/liquidar` · `POST /consignaciones/{id}/retirar` | dueño | Liquidación al consignante (calculada) · retiro sin vender |
| `GET /metricas` | dueño | Ganancia por mes, vendidos, días en stock, ventas por vendedor, capital invertido y deuda con consignantes (por moneda) |
| `GET /textos` · `POST/PATCH/DELETE /textos` | todos · dueño | Textos de la agencia (financiación, garantía, horarios), con búsqueda de texto completo (`?buscar=`) |
| `POST /asistente` | todos | Asistente interno: responde consultas y arma presupuestos usando herramientas |
| `GET /uso-ia` | dueño | Tokens, costo y latencia de las llamadas a la IA de la agencia; gasto del mes y límite. No está en el panel: pasa al panel de administración |
| `POST /importaciones` | dueño | Sube un Excel o CSV de stock y reconoce sus columnas (no carga nada todavía) |
| `POST /importaciones/{id}/interpretar` | dueño | Interpreta la tanda de filas que sigue |
| `GET /importaciones`, `GET/DELETE /importaciones/{id}` | dueño | Las que quedaron sin terminar; ver o descartar una |
| `PATCH /importaciones/{id}/filas` | dueño | Corrige, saca o recupera una o varias filas |
| `POST /importaciones/{id}/confirmar` | dueño | Carga al stock las filas listas |
| `GET /publico/agencias/{slug}` | sin sesión | Encabezado del catálogo: nombre, logo, WhatsApp, si está pausada y marcas publicadas |
| `GET /publico/agencias/{slug}/vehiculos` | sin sesión | Catálogo de vehículos disponibles con filtros (tipo, marca, moneda y precio, año, combustible, transmisión, carrocería) |
| `GET /publico/agencias/{slug}/vehiculos/{id}` | sin sesión | Detalle público con fotos, sucursal y WhatsApp |
| `GET /publico/presupuestos/{token}` | sin sesión | Link del presupuesto compartido: datos si está vigente o aceptado; si no, el aviso y el contacto |

- El login busca al usuario con la función `auth_buscar_usuario`, que corre como el rol acotado `agencio_auth`: es la única forma de leer un usuario sin tener la agencia fijada.
- El token solo lleva usuario y agencia. El rol y si el usuario sigue activo se leen de la base en cada request.
- Un vendedor nuevo tiene que cambiar la contraseña inicial antes de poder operar.
- El panel público y el link del presupuesto no tienen sesión: leen con funciones `publico_*` que corren como los roles `agencio_catalogo` y `agencio_link`. Esos roles solo pueden leer columnas públicas (nunca costo, patente ni datos de clientes) y, por políticas propias, solo vehículos disponibles o el presupuesto del token pedido.

### Fotos

- Cada foto se valida con Pillow: se mira el contenido, no la extensión. Después se gira según la cámara, se achica a 1920 px como máximo y se guarda como WebP **sin metadatos**, porque las fotos de un celular traen la ubicación GPS.
- **En local** (`ALMACEN=local`) se guardan en `backend/media/` (fuera de git) y la API las sirve en `/media`.
- **En producción** (`ALMACEN=r2`) van a un bucket de Cloudflare R2 y las sirve Cloudflare por el dominio público del bucket. Para configurarlo:
  1. En el panel de Cloudflare, **R2 → Create bucket** (por ejemplo `agencio-fotos`).
  2. En el bucket, **Settings → Public access**: activá el dominio `r2.dev` para pruebas o conectá un dominio propio (`fotos.agencio.com.ar`) para producción. Esa URL va en `R2_URL_PUBLICA`.
  3. **R2 → Manage API tokens → Create API token** con permiso *Object Read & Write* solo sobre ese bucket. El *Access Key ID* y el *Secret Access Key* van en `R2_ACCESS_KEY_ID` y `R2_SECRET_ACCESS_KEY`; el *Account ID* (está en la página de R2) va en `R2_ACCOUNT_ID`.
  4. Verificá la conexión (sube, descarga por la URL pública y borra un archivo de prueba): `uv run python -m scripts.verificar_almacen`
- Los tests nunca usan R2: fuerzan `ALMACEN=local` y reemplazan el almacenamiento por uno en memoria.
- Las rutas llevan ids aleatorios (`agencias/<id>/vehiculos/<id>/<id>.webp`): el bucket es de lectura pública, pero no se puede listar ni adivinar una foto.

### Vista previa de los links

Al compartir un link por WhatsApp aparecen la foto, el nombre y el precio. Esas etiquetas las pone la API en `/paginas/...` (`app/api/paginas.py`), sobre el `index.html` del sitio (`URL_SITIO`). En producción, el sitio estático tiene que derivarle las direcciones públicas. En Render van como reglas *Rewrite*, **en este orden** (falta probarlas al publicar, en la semana 8):

| Source | Destination |
|---|---|
| `/ingresar`, `/registro`, `/cambiar-password`, `/panel`, `/panel/*` (una regla cada una) | `/index.html` |
| `/p/:token` | `https://<api>/paginas/p/:token` |
| `/:slug/:vehiculo` | `https://<api>/paginas/:slug/:vehiculo` |
| `/:slug` | `https://<api>/paginas/:slug` |
| `/*` | `/index.html` |

En local, Vite no deriva nada. Para ver las etiquetas: `curl http://localhost:8000/paginas/<slug>`.

### IA (asistente Agencio)

- Credenciales: `ant auth login` o una clave en `ANTHROPIC_API_KEY` del `backend/.env` (nunca en git). Sin credenciales, los endpoints de IA responden 503.
- Toda llamada pasa por `app/ia/llamada.py`, que registra en `uso_ia` los tokens, el costo en USD (precios en `app/ia/costos.py`), la latencia y el `stop_reason`. **Nunca se guarda el contenido** del pedido ni de la respuesta.
- Al modelo solo le llegan datos públicos del vehículo (nunca costo ni patente), dentro de etiquetas XML y escapados.
- Los tests usan un cliente falso: no gastan tokens ni necesitan clave.
- **Carga rápida** (`app/ia/carga_rapida.py`): usa salidas estructuradas (`output_config.format`), así la respuesta siempre es un JSON con el esquema pedido. Después, el código aplica las reglas que el esquema no puede expresar (año posible, carrocería según el tipo, etc.).

- **Asistente interno** (`app/ia/asistente.py` y `app/ia/herramientas.py`): Claude Sonnet 5.5 con siete herramientas (`buscar_vehiculos`, `buscar_clientes`, `buscar_info_agencia`, `ver_ventas`, `ver_metricas`, `crear_cliente`, `crear_presupuesto`). Las herramientas que escriben llaman a los mismos endpoints de la API, así que aplican los mismos permisos. La conversación se guarda en la tabla `conversacion` y solo la puede continuar quien la empezó.
- **Ahorro de tokens:** el asistente usa prompt caching (herramientas + system fijos y la conversación), así cada vuelta del bucle paga completo solo lo nuevo. Una conversación de más de 40 mensajes se resume con Haiku (`app/ia/resumen.py`) y sigue. Detalle y mediciones en `docs/decisiones.md`.

#### Probar el asistente con la API real

Crea una agencia de prueba en la base de desarrollo, hace las dos preguntas del entregable de la semana 3 ("¿qué autos llevan más de 90 días?" y armar un presupuesto) y la borra al terminar. Muestra los tokens y el costo de cada llamada, cuánto se leyó de la caché y cuánto habría costado sin ella. Cuesta unos centavos de dólar:

```bash
uv run python -m scripts.probar_asistente              # --conservar para dejar la agencia
uv run python -m scripts.probar_asistente --semana5    # stock con permuta y textos de la agencia
uv run python -m scripts.probar_importacion            # interpreta un Excel desprolijo y cuenta los aciertos
uv run python -m scripts.probar_importacion --archivo  # gratis: guarda ese Excel en backend/media/ para subirlo desde el panel
uv run python -m scripts.generar_fotos_chicas          # una vez por base: versiones chicas y de vista previa de las fotos viejas
```

#### Servidor MCP (de práctica)

`app/servidor_mcp.py` expone las herramientas del asistente (mismos permisos) y los textos de la agencia a Claude Code o Claude Desktop. Opera como un usuario de Agencio, que se configura en `backend/.env` (`MCP_EMAIL` y `MCP_PASSWORD`). El repo lo declara en `.mcp.json`, así que Claude Code lo ofrece solo al abrir una sesión en el proyecto (hay que aprobarlo la primera vez). En otro cliente, el comando es `uv --directory <ruta>/backend run python -m app.servidor_mcp`.

El servidor no llama a Claude: no suma costo de IA en Agencio. Lo que devuelven las herramientas lo lee el modelo del cliente.

#### Evals del asistente

`evals/casos_asistente.json` tiene 38 casos: stock, presupuestos, textos, ventas, métricas, permisos por rol, prompt injection y alcance. El script arma una agencia de prueba, corre cada caso por la API real, puntúa con reglas fijas y con un modelo juez, y guarda el informe en `evals/resultados/`. Cuesta alrededor de USD 0,50:

```bash
uv run python -m evals.asistente                      # todos
uv run python -m evals.asistente permisos injection   # por categoría o por id
```

#### Límite de gasto de IA

Cada agencia tiene un límite mensual (USD 10 por defecto, `LIMITE_IA_USD_MENSUAL`). Al llegar, las funciones de IA responden 429 hasta el mes siguiente, con un mensaje sin montos: la IA está incluida en la cuota y su costo lo ve solo la plataforma.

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

## Skill del proyecto para Claude Code

`.claude/skills/agencio-backend/` tiene las convenciones del backend y el paso a paso para agregar una herramienta al asistente. Claude Code la carga sola cuando la tarea es del backend.

## Frontend

Necesita el backend andando en `http://localhost:8000` (o la dirección de `VITE_API_URL` en `frontend/.env.local`; ver `frontend/.env.example`).

```bash
cd frontend
npm install
npm run dev                         # http://localhost:5173
npm test                            # tests (Vitest + Testing Library, con la API simulada)
npm run lint                        # oxlint
npm run build                       # chequeo de tipos y build de producción en dist/
```

**Tipos de la API:** salen del OpenAPI del backend; no se escriben a mano. Si cambiás la API:

```bash
cd backend && uv run python -m scripts.exportar_openapi   # escribe frontend/openapi.json
cd frontend && npm run tipos                               # genera src/api/esquema.d.ts
```

`tests/test_openapi.py` (backend) falla si te olvidaste del primero.

Estructura de `frontend/src/`:

- `api/`: el cliente de la API (`api()` suma el token y convierte los errores en `ErrorApi` con un mensaje para mostrar), los tipos generados y las consultas de cada tema (`agencia.ts`: datos, logo, sucursales y equipo; `vehiculos.ts`: stock).
- `sesion/`: el token (en `localStorage`), el usuario y la agencia de la sesión, y salir.
- `app/`: rutas, la puerta del panel (`RequiereSesion`), el layout y el manejo global de errores de sesión.
- `paginas/`: una pantalla por archivo, agrupadas por tema (`agencia/`, `stock/`, `clientes/`, `presupuestos/`, `ventas/`, `consignaciones/`, `asistente/`, `textos/`, `notificaciones/`, `metricas/`). `ui/`: piezas reutilizables (botón, campo y selector, aviso, confirmar, la banda con la bandera a cuadros) la ayuda para formularios (`formulario.ts`) el formato de montos, kilómetros y fechas como en el PDF (`formato.ts`), el achique de fotos antes de subirlas (`achicarFoto.ts`) y el link de WhatsApp de un teléfono argentino (`whatsapp.ts`).

Rutas: el panel interno vive bajo `/panel`; `/ingresar`, `/registro` y `/cambiar-password`, afuera. Las públicas siguen el documento: `/<slug>` (catálogo) y `/<slug>/<id>` (ficha del vehículo), en `src/paginas/publico/`, y `/p/<token>` (el presupuesto que se comparte por link).
