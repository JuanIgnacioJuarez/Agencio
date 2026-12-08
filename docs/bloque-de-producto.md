# Bloque de producto: lo que falta de la v1 antes de la semana 8

Brief para una sesión dedicada a este bloque. Escrito el 8/12/2026, con las semanas 1 a 7
terminadas (último commit: `b3bde7b`).

## Por qué existe este bloque

El plan de 8 semanas avanza por temas de IA. Al terminar la semana 7, el backend tiene la
base, el stock y las funciones de IA, pero falta la mitad comercial de la v1 y no hay
frontend. Se decidió (`docs/decisiones.md`, punto 7b) meter este bloque entre la semana 7
y la 8. Así la demo final muestra un producto usable.

## Antes de empezar, leé

1. `docs/decisiones.md`: manda sobre los PDF si algo choca. Cada decisión nueva se anota ahí.
2. `docs/Agencio_documento_de_proyecto_final.pdf`: sección 4 (alcance de la v1), 5 (roles
   y permisos), 6 (panel público), 8 (modelo de datos), 9 (reglas de negocio) y 10
   (privacidad y seguridad). Se lee con `pdftotext -layout`.
3. `docs/Agencio — Modelo de entidades.png`.
4. La skill `.claude/skills/agencio-backend/` (convenciones del backend) y el `README.md`.

## Cómo se trabaja con Nacho

- Todo en español rioplatense, de vos.
- **Commit y push solo cuando Nacho lo pide.** Antes de cada commit, verificá que no entre
  ningún `.env`, ni `.claude/settings.local.json`, ni otro secreto.
- Las credenciales las pone él en `backend/.env`. Nunca se piden ni se pegan en el chat.
- Lo que llama a la API real de Claude cuesta plata: le pasás el comando y lo corre él.
- **Avisale qué temas conviene que estudie** en cada paso: lo que sea importante, no
  todo. Por ejemplo: funciones `SECURITY DEFINER`, transacciones, cálculo con dinero,
  routing y estado en React.
- Al terminar cada paso: tests en verde, `ruff` limpio, decisiones anotadas, y un
  resumen corto de qué se hizo y cómo probarlo.

## Lo que ya existe (no rehacer)

| Área | Estado |
|---|---|
| Base multi-agencia | RLS forzado en toda tabla, rol `agencio_app` sin privilegios, FK compuestas `(agencia_id, x_id)`. Tests en `tests/test_rls.py` y `tests/test_rol_app.py`. |
| Login y equipo | Registro de agencia, login JWT, roles dueño y vendedor, alta y baja de vendedores, cambio de contraseña inicial. |
| Vehículos | CRUD con permisos (el vendedor no ve costo), estados, archivado, fotos en R2 sin metadatos. Campos `recibe_permuta`, `descripcion`, `patente`, `costo`. |
| Clientes | CRUD; el vendedor ve solo los suyos. Búsqueda sin tildes. |
| Presupuestos | Solo alta y consulta. Tienen `token_publico`, `estado` y `fecha_vencimiento` calculada. "Vencido" se muestra al leer. |
| Textos de la agencia | `/textos` con búsqueda de texto completo. |
| IA | Descripciones, carga rápida, asistente interno con 5 herramientas, caché, resumen, límite de gasto, evals (30 casos), servidor MCP. |
| Frontend | **Solo la plantilla de Vite** (React 19 + TypeScript). No hay ninguna pantalla. |

## Lo que falta, en orden sugerido

El orden sigue las dependencias. Cada paso termina en algo que se puede probar. Si Nacho
prefiere ver pantallas antes, el paso 8 (base del frontend) se puede adelantar.

### 1. Panel público y link público del presupuesto (backend)

- Catálogo por `slug` de la agencia y detalle del vehículo, **sin sesión**. Solo vehículos
  `disponible` y solo campos públicos (nunca costo, patente ni datos internos), con fotos y
  el WhatsApp de la sucursal. Decisiones 6 y 6d: funciones `SECURITY DEFINER` acotadas,
  como `auth_buscar_usuario`. Filtros del catálogo con SQL.
- Link del presupuesto con `token_publico`. Muestra vehículo, precio y vencimiento. Si
  venció, dice "Este presupuesto venció, consultá con la agencia" y muestra el botón de
  WhatsApp (sección 10 del documento).
- Agencia en "solo lectura" o cancelada: el panel se pausa (sección 3).
- Tests: no se filtra ningún campo privado, no se ve otra agencia, un token inventado da 404.

### 2. Traslados, cambios de precio y notificaciones

- `MovimientoVehiculo` en cada cambio de sucursal y `CambioPrecio` en cada cambio de precio
  (pendiente anotado en "Vehículos (paso 4)" de `decisiones.md`).
- `Notificacion` al dueño: costo pendiente de cargar y cambio de precio hecho por un
  vendedor. Endpoints para listarlas y marcarlas leídas.
- El borrado real de un vehículo solo si no tiene señas, presupuestos ni ventas (mismo pendiente).

### 3. Señas y presupuestos completos

- `Sena`: monto, moneda, vencimiento en días, estados (vigente, aplicada, devuelta,
  perdida). Registrarla pasa el vehículo a `senado`, y ese vehículo solo se presupuesta al
  cliente que señó, con la seña descontada (sección 9).
- `PagoPresupuesto` (líneas de pago con su moneda) y `Presupuesto.sena_id`.
- Aceptar o rechazar un presupuesto.

### 4. Ventas con pagos mixtos y permutas

- `Venta` y `PagoVenta` (contado, transferencia, financiado, permuta, seña), cada línea con
  su moneda. La suma tiene que igualar el precio final, convirtiendo con la
  `cotizacion_usd` que carga el vendedor (decisión 2).
- La seña se carga sola como línea de pago y queda aplicada. El vehículo pasa a `vendido`.
- Permuta: la venta da de alta el vehículo que entra (en preparación o disponible), con
  costo igual al valor que se le tomó.
- **Todo en una transacción:** o queda la venta completa o no queda nada.
- Herramienta `ver_ventas` para el asistente (seguí `herramienta-nueva.md` de la skill),
  con casos nuevos en `evals/casos_asistente.json`. El vendedor ve solo sus ventas.

### 5. Consignaciones

- `Consignacion` y `CambioConsignacion`: acuerdo por porcentaje, monto fijo o precio
  pactado. Se puede modificar y cada cambio queda registrado.
- En consignación el costo queda vacío y no cuenta como capital invertido.
- Venta de un consignado con permuta: puede quedar para la agencia o para el consignante.
- Liquidación al dueño y retiro sin vender (pasa a `retirado`). Reglas en la sección 9.

### 6. Métricas del dueño

Ganancia por mes (con las reglas de la sección 9 según el origen), vehículos vendidos,
días promedio en stock, ventas por vendedor, deuda con consignantes y capital invertido.
Todo con SQL, sin IA (sección 12: "No usar IA"). Solo el dueño las ve.

### 7. PDF del presupuesto

PDF descargable guardado en R2 (sección 11), con los datos de la agencia, el vehículo y
el cliente. Se comparte junto con el link del paso 1.

### 8. Base del frontend

- Routing, cliente de la API con el token, manejo de errores (401: vuelve al login; 403:
  debe cambiar la contraseña) y CORS en FastAPI (hoy no está configurado).
- Estructura y estilo simples y consistentes. Pensado para usar desde el celular: los
  vendedores cargan autos en la playa.

### 9. Pantallas del panel interno

En orden de uso: login y registro, stock (lista, alta con carga rápida, edición, fotos,
descripción con IA), clientes, presupuestos (con link y PDF), señas y ventas,
consignaciones, textos de la agencia, chat del asistente, equipo, notificaciones,
métricas y uso de IA. El vendedor no ve lo que no le corresponde.

### 10. Panel público

Catálogo con filtros, detalle del vehículo con fotos y botón de WhatsApp, y la página del
presupuesto compartido. Links para compartir.

## Fuera de este bloque (va en la semana 8)

Deploy en Render, cobro de la suscripción con Mercado Pago (prueba de 14 días, gracia y
solo lectura), emails con Resend, cron jobs (vencimientos y estados), monitoreo, bucket de
R2 de producción, panel de costo de IA por agencia, README final y demo.

Quedan también para después del bloque: el acceso de soporte de 48 horas
(`AccesoSoporte`), borrar las conversaciones viejas del asistente y la investigación del
fallo de caché al cambiar de turno (anotada en la semana 5).

## Reglas que no se negocian (resumen)

- La agencia y el usuario salen siempre de la sesión. Toda tabla nueva lleva `agencia_id`,
  RLS forzado con su política, y se suma a `tests/test_rls.py` y a `crear_agencia` en
  `tests/conftest.py`.
- Lo público (panel y link) entra solo por funciones `SECURITY DEFINER` acotadas, nunca
  desactivando RLS.
- El vendedor nunca ve costos ni ganancias.
- Dinero con `Decimal`/`Numeric`, nunca `float`. Cada monto con su moneda.
- Los tests no llaman a la API real de Claude.
