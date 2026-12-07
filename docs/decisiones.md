# Agencio — Decisiones tomadas después del documento de proyecto v1.0

Complementa a `Agencio_documento_de_proyecto_final.pdf` y al modelo de entidades. Si algo choca, manda este archivo.

## Modelo de datos

1. **`agencia_id` en todas las tablas de negocio**, incluidas las hijas: FotoVehículo, MovimientoVehículo, CambioPrecio, PagoPresupuesto, PagoVenta, CambioConsignación y Notificación. Así cada política de Row-Level Security es simplemente `agencia_id = agencia de la sesión`, sin joins.
2. **Pagos en monedas mezcladas:** cada línea de PagoVenta (y PagoPresupuesto) tiene su propia moneda. La suma se valida convirtiendo a la moneda del precio final con `Venta.cotizacion_usd`.
3. **Vehículo 0–1 Venta.** La venta existe solo si el vehículo se vendió.
   - Anular una venta no la borra; Venta tiene `estado` (`confirmada`, `anulada`) y el vehículo vuelve a `disponible`. Un vehículo puede tener como máximo una venta `confirmada`.
4. **`Usuario.sucursal_id` es opcional para el rol dueño** (ve todas las sucursales); obligatorio para vendedores.
5. **DNI único por agencia:** restricción única `(agencia_id, dni)` en Cliente.

5b. **Ids UUID** en todas las tablas: aparecen en links públicos y no tienen que poder adivinarse.
5c. **Email de usuario único en toda la plataforma** (sin distinguir mayúsculas): el login es por email.
5d. **Valores de enums sin tildes ni espacios** en la base (`dueno`, `senado`, `en_preparacion`, `diesel`); el frontend muestra las etiquetas.
5e. **Integridad entre agencias en la base:** las referencias a sucursal usan clave compuesta `(agencia_id, sucursal_id)`, así un vehículo o usuario no puede apuntar a la sucursal de otra agencia.
5f. **Usuario.debe_cambiar_password:** el vendedor recibe una contraseña inicial y la cambia en su primer ingreso.

## Seguridad

6. **Panel público con RLS:** los visitantes no tienen sesión. Se sirve con una vista o consulta dedicada que solo expone vehículos `disponible` y los campos públicos (nunca costo, patente ni datos internos), filtrada por el `slug` de la agencia.

6b. **Dos roles de base:** la API usa `agencio_app` (sin privilegios, sujeto a RLS); las migraciones usan el dueño de las tablas. Las tablas tienen `FORCE ROW LEVEL SECURITY`.
6c. **Sin agencia fijada no se ve nada:** la función `app_agencia_actual()` devuelve NULL si la sesión no fijó `app.agencia_id`, y la base falla cerrada.
6d. **Login y panel público** (que necesitan leer antes de saber la agencia) usan funciones `SECURITY DEFINER` acotadas. El alta de agencia no lo necesita: el backend genera el id y fija la agencia antes de insertar.
6e. **Login:** la función `auth_buscar_usuario(email)` es de un rol aparte, `agencio_auth`, que solo puede leer las columnas de login de `usuario` mediante una política propia. No depende de que el dueño de las tablas sea superusuario, así funciona igual en Render.
6f. **Sesión con JWT** (HS256, 12 h) que solo lleva usuario y agencia. Rol y estado activo se leen de la base en cada request: desactivar un vendedor corta su acceso al instante. Sin refresh tokens por ahora.
6g. **Contraseñas con Argon2id** (pwdlib). El login tarda lo mismo exista o no el email, y responde el mismo error.

## Vehículos (paso 4)

- El vendedor nunca recibe `costo` ni `moneda_costo`; si intenta cargarlos o cambiarlos, 403.
- A mano solo se pone `disponible` o `en_preparacion`. `senado` y `vendido` los ponen las operaciones; `retirado`, el archivado (solo dueño).
- Un vehículo señado, vendido o retirado no se edita.
- La sucursal no se cambia en la edición: se hará con un traslado que queda registrado en MovimientoVehículo.
- Pendiente cuando existan esas tablas: registrar CambioPrecio, notificar al dueño (costo pendiente y cambio de precio de un vendedor) y el borrado real sin señas, presupuestos ni ventas.

## IA (paso 5)

- **Descripciones con Claude Haiku 5.5** (`claude-haiku-5-5`), esfuerzo `low`, `max_tokens` 2000. Devuelven un borrador: no se guardan solas; el usuario lo revisa y lo guarda con `PATCH /vehiculos/{id}`.
- **Registro de uso por llamada** en la tabla `uso_ia` (con RLS): tokens de entrada, salida y caché, costo en USD, latencia, `stop_reason` y `request_id`. Sin contenido.
- **Se registra también lo que no sirve** (rechazo o corte por `max_tokens`): esos tokens se cobran igual.
- **Solo datos públicos al modelo** y escapados dentro de `<vehiculo>`, para que un campo cargado por el usuario no pueda inyectar instrucciones cerrando la etiqueta.
- **El dueño ve el uso de IA** (`GET /uso-ia`); el vendedor no.
- **Pendiente (semana 4):** prompt caching. Hoy el system prompt es más corto que el mínimo cacheable, así que no aplica todavía.

## Carga rápida (paso 6, semana 2)

- **Devuelve un borrador**, igual que las descripciones: `POST /vehiculos/carga-rapida` no guarda nada. El usuario completa lo que falta y guarda con `POST /vehiculos`, así los permisos se aplican en un solo lugar.
- **Un vehículo por texto.** Varios vehículos en un mismo mensaje quedan para más adelante.
- **Salida estructurada + validación en código.** El esquema JSON garantiza tipos y valores de los enums. Los rangos y las reglas entre campos los revisa el backend: un dato imposible se descarta con una advertencia, en vez de rechazar toda la carga.
- **Si el texto no lo dice, queda vacío.** El modelo no completa con lo "típico". La respuesta lista los `faltantes` obligatorios y los `otros_datos` útiles (por ejemplo, "único dueño"), que después sirven para la descripción.
- **Sin costo:** la carga rápida la usan también los vendedores. El dueño lo completa en el formulario.
- **Moneda:** "$" solo se toma como pesos. Si el texto no dice la moneda, queda vacía con una advertencia.
- **Sucursal sugerida:** la del vendedor; para el dueño, la única si la agencia tiene una sola.
- **20 casos de prueba** en `backend/evals/` con su script de tasa de acierto. Los ejemplos del prompt no pueden repetirse en los casos (un test lo verifica).
- **Límite de la API: 16 campos con unión de tipos** (los que admiten null) por esquema. Por eso los campos de texto devuelven `""` en vez de null y `tipo_vehiculo` es obligatorio. Un test controla el límite.
- **Primera medición (5/12/2026, Haiku 5.5, esfuerzo low):** 19/20 casos y 303/304 campos correctos. Unos 3.000 tokens de entrada y 190 de salida por llamada, USD 0,0004 cada una. El único error fue "Tiptronic", que el modelo pasó a transmisión automática en vez de dejarlo en la versión.

## Fotos (paso 7, semana 2)

- **La foto pasa por el backend**, no se sube directo a R2 con una URL firmada. Así se puede validar que sea una imagen de verdad, achicarla y borrarle los metadatos antes de guardarla. Si el tráfico crece, se puede pasar a subida directa más un proceso aparte.
- **Siempre WebP de hasta 1920 px, sin EXIF:** las fotos de celular traen GPS (puede ser la casa de un consignante) y el modelo del teléfono. Se aplica la rotación de la cámara antes de descartar el EXIF.
- **Límites:** 15 MB por archivo, 60 megapíxeles (contra bombas de descompresión), formatos JPG, PNG y WebP, y 20 fotos por vehículo. HEIC (iPhone) no se acepta: Safari lo convierte a JPG al subirlo desde el navegador.
- **Bucket público con rutas imposibles de adivinar**, servido por Cloudflare con caché permanente (cada archivo es inmutable). Las fotos de un vehículo que no está disponible siguen existiendo en el bucket, pero nadie conoce su URL salvo la agencia. Más simple y barato que firmar cada URL.
- **Almacenamiento intercambiable:** `local` en desarrollo (carpeta servida por la API) y `r2` en producción. Fuera de local, la configuración exige R2.
- **Primero el archivo, después la fila** al subir; **primero la fila, después el archivo** al borrar. Lo peor que puede pasar es un archivo huérfano, nunca una foto rota en el catálogo.
- **Una portada por vehículo**, garantizada por un índice único parcial en la base. El índice incluye `agencia_id`, así un insert de otra agencia no choca con él y no se entera de que el vehículo tiene foto.
- **Mismas reglas que la edición:** dueño y vendedor pueden cambiar las fotos mientras el vehículo esté disponible o en preparación.

## Clientes y presupuestos (paso 8, semana 3)

- **Hacían falta para el asistente:** el entregable de la semana 3 es armar un presupuesto real, y un presupuesto necesita un cliente.
- **El vendedor solo ve sus clientes y sus presupuestos**, y solo presupuesta a sus clientes. Un cliente ajeno responde 404, como un vehículo de otra agencia.
- **DNI opcional, único por agencia** y guardado solo con dígitos ("30.123.456" → "30123456"). Si un vendedor carga un DNI que ya existe, el error le pide que el dueño se lo asigne.
- **Búsqueda sin tildes ni mayúsculas** ("perez" encuentra "Pérez") con `translate()`, sin instalar extensiones en la base.
- **El presupuesto toma el precio del vehículo** si no se indica otro. La validez va de 1 a 90 días (7 por defecto). La fecha de vencimiento la calcula la base (columna generada).
- **Fechas en hora argentina** (`app/core/fechas.py`): el servidor puede estar en UTC, y a las 22 h de Mendoza en UTC ya es el día siguiente.
- **Un presupuesto vigente cuya fecha pasó se muestra "vencido"** al leerlo, sin un proceso que lo actualice.
- **Solo se presupuestan vehículos disponibles o en preparación.** Los señados se habilitan con las señas (solo al cliente que señó).
- **Pendiente:** señas, líneas de pago (PagoPresupuesto), aceptar o rechazar un presupuesto y el link público con `token_publico` (necesita una función `SECURITY DEFINER`, como el panel público).

## Asistente interno (paso 8, semana 3)

- **Claude Sonnet 5.5, esfuerzo `medium`**, con un bucle propio (no el tool runner del SDK): el bucle es el tema de la semana. Máximo 8 llamadas por mensaje del usuario.
- **Cuatro herramientas:** `buscar_vehiculos` (con días en stock), `buscar_clientes`, `crear_cliente` y `crear_presupuesto`. `ver_ventas` queda para cuando existan las ventas.
- **Ninguna herramienta recibe la agencia ni el usuario:** salen de la sesión. Si el modelo inventa un parámetro (por ejemplo, `agencia_id`), la validación lo rechaza.
- **Las herramientas que escriben llaman a las funciones de los endpoints:** los permisos por rol están en un solo lugar. Un error vuelve al modelo como `is_error` con el mismo mensaje que daría la API. Un error inesperado vuelve como un aviso genérico, sin detalles internos.
- **Datos mínimos al modelo:** el vendedor nunca recibe costos. De los clientes van el nombre y los últimos 3 dígitos del DNI: ni el DNI completo, ni el teléfono, ni el email.
- **El system prompt y las herramientas son iguales para todos.** Fecha, usuario, rol y sucursal van en un bloque `<contexto>` en cada mensaje. Así el prefijo se puede cachear (semana 4) y no cambia a mitad de una conversación.
- **El historial se guarda tal como lo devolvió la API**, incluidos los bloques de razonamiento con su firma: Sonnet 5.5 rechaza continuar una conversación cuyo historial se editó. Solo la continúa quien la empezó.
- **La conversación no se guarda a medias:** si el bucle falla, el mensaje no queda en el historial. Si ya se había creado algo, el error lo dice.
- **Crear un presupuesto no es enviarlo:** queda vigente y el usuario lo revisa y comparte el link. La confirmación previa la pide el system prompt; no hay un paso de aprobación obligatorio en el código.
- **"Días en stock" se cuenta desde la carga en el sistema.** Si hace falta otra fecha de ingreso, se agrega al vehículo.
- **Límite de 80 mensajes por conversación** (los de herramientas también cuentan). Resumir el historial queda para la semana 4.
- **Pendiente:** borrar las conversaciones viejas (por ejemplo, a los 90 días). Tienen datos de clientes y quedan fuera de `uso_ia`, que no guarda contenido.
- **Primer pedido medido con count_tokens:** unos 2.600 tokens de entrada (system más herramientas), antes de cualquier resultado.
- **Primera prueba real (7/12/2026, `scripts/probar_asistente.py`):** las dos preguntas del entregable salieron bien. Fueron 5 llamadas, con 16.105 tokens de entrada y 649 de salida, por USD 0,039 la conversación. La entrada es el 83 % del costo. Es la línea de base para la semana 4.

## Hoja de ruta

7. **Semana 1 aligerada:** las fotos en Cloudflare R2 pasan a la semana 2 (hechas en el paso 7). La semana 1 queda en: base multi-agencia con RLS, login propio, CRUD de vehículos y endpoint de descripciones con registro de tokens.

## Entorno local

8. Sin Docker. PostgreSQL instalado con Homebrew y Python gestionado con `uv`.
