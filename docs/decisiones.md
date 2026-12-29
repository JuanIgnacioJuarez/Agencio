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
- Pendiente cuando existan esas tablas: registrar CambioPrecio, notificar al dueño (costo pendiente y cambio de precio de un vendedor) y el borrado real sin señas, presupuestos ni ventas. Hecho en el bloque de producto, paso 2.

## IA (paso 5)

- **Descripciones con Claude Haiku 5.5** (`claude-haiku-5-5`), esfuerzo `low`, `max_tokens` 2000. Devuelven un borrador: no se guardan solas; el usuario lo revisa y lo guarda con `PATCH /vehiculos/{id}`.
- **Registro de uso por llamada** en la tabla `uso_ia` (con RLS): tokens de entrada, salida y caché, costo en USD, latencia, `stop_reason` y `request_id`. Sin contenido.
- **Se registra también lo que no sirve** (rechazo o corte por `max_tokens`): esos tokens se cobran igual.
- **Solo datos públicos al modelo** y escapados dentro de `<vehiculo>`, para que un campo cargado por el usuario no pueda inyectar instrucciones cerrando la etiqueta.
- **El dueño ve el uso de IA** (`GET /uso-ia`); el vendedor no. *Cambiado en la parte 9.8: la IA viene incluida en la cuota y el panel no lo muestra (ver "Pantallas del panel, parte 9.8").*
- **Sin prompt caching en las descripciones:** el system prompt es una sola llamada por pedido, sin vueltas que reusen el prefijo. La caché se aplicó al asistente (semana 4).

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
- **Pendiente:** señas, líneas de pago (PagoPresupuesto) y aceptar o rechazar un presupuesto. El link público con `token_publico` se hizo en el bloque de producto, paso 1; lo demás, en el paso 3.

## Asistente interno (paso 8, semana 3)

- **Claude Sonnet 5.5, esfuerzo `medium`**, con un bucle propio (no el tool runner del SDK): el bucle es el tema de la semana. Máximo 8 llamadas por mensaje del usuario.
- **Cuatro herramientas:** `buscar_vehiculos` (con días en stock), `buscar_clientes`, `crear_cliente` y `crear_presupuesto`. `ver_ventas` queda para cuando existan las ventas. En la semana 5 se sumó `buscar_info_agencia`.
- **Ninguna herramienta recibe la agencia ni el usuario:** salen de la sesión. Si el modelo inventa un parámetro (por ejemplo, `agencia_id`), la validación lo rechaza.
- **Las herramientas que escriben llaman a las funciones de los endpoints:** los permisos por rol están en un solo lugar. Un error vuelve al modelo como `is_error` con el mismo mensaje que daría la API. Un error inesperado vuelve como un aviso genérico, sin detalles internos.
- **Datos mínimos al modelo:** el vendedor nunca recibe costos. De los clientes van el nombre y los últimos 3 dígitos del DNI: ni el DNI completo, ni el teléfono, ni el email.
- **El system prompt y las herramientas son iguales para todos.** Fecha, usuario, rol y sucursal van en un bloque `<contexto>` en cada mensaje. Así el prefijo se puede cachear (semana 4) y no cambia a mitad de una conversación.
- **El historial se guarda tal como lo devolvió la API**, incluidos los bloques de razonamiento con su firma: Sonnet 5.5 rechaza continuar una conversación cuyo historial se editó. Solo la continúa quien la empezó.
- **La conversación no se guarda a medias:** si el bucle falla, el mensaje no queda en el historial. Si ya se había creado algo, el error lo dice.
- **Crear un presupuesto no es enviarlo:** queda vigente y el usuario lo revisa y comparte el link. La confirmación previa la pide el system prompt; no hay un paso de aprobación obligatorio en el código.
- **"Días en stock" se cuenta desde la carga en el sistema.** Si hace falta otra fecha de ingreso, se agrega al vehículo.
- **Conversaciones largas:** al llegar a 40 mensajes (los de herramientas también cuentan) se resumen y siguen (semana 4).
- **Pendiente:** borrar las conversaciones viejas (por ejemplo, a los 90 días). Tienen datos de clientes y quedan fuera de `uso_ia`, que no guarda contenido.
- **Primer pedido medido con count_tokens:** unos 2.600 tokens de entrada (system más herramientas), antes de cualquier resultado.
- **Primera prueba real (7/12/2026, `scripts/probar_asistente.py`):** las dos preguntas del entregable salieron bien. Fueron 5 llamadas, con 16.105 tokens de entrada y 649 de salida, por USD 0,039 la conversación. La entrada es el 83 % del costo. Es la línea de base para la semana 4.

## Ahorro de tokens (paso 9, semana 4)

- **Dónde se va la plata:** en la línea de base, el 83 % del costo era entrada. Cada vuelta del bucle reenvía herramientas, system y conversación: 5 llamadas pagaban 5 veces los mismos ~2.600 tokens fijos.
- **Prompt caching con dos puntos:** uno fijo al final del system (cubre herramientas + system, 2.578 tokens medidos con `count_tokens`; el mínimo de Sonnet 5.5 es 512) y la caché automática (`cache_control` en el pedido), que pone otro al final de la conversación y lo corre a medida que crece. Cada vuelta lee todo lo anterior y solo paga completo lo nuevo.
- **Caché de 5 minutos, no de 1 hora:** las vueltas del bucle y los mensajes de una charla llegan con menos de 5 minutos de diferencia y cada lectura renueva el plazo. La de 1 hora cuesta el doble al escribir; conviene solo si los usuarios tardan entre 5 y 60 minutos en contestar. Se revisa con datos reales.
- **Precios en Sonnet 5.5:** escribir en la caché cuesta 1,25x la entrada (USD 2,50/MTok) y leer, 0,05x (USD 0,10/MTok). Desde la segunda llamada que reusa el prefijo ya conviene.
- **El prefijo fijo es el mismo para todas las agencias:** el contexto que cambia (fecha, usuario) va en el mensaje. Por eso la primera llamada de una conversación también lee de la caché si otra conversación la escribió en los últimos 5 minutos.
- **Lo que rompería la caché sin avisar:** cambiar el system o las herramientas por usuario, meter la fecha en el system, cambiar `effort` o el modelo a mitad de una conversación. Un test verifica que el prefijo sea igual para todos y en todas las vueltas.
- **Resultados de herramientas más cortos:** `buscar_vehiculos` ya no devuelve origen ni transmisión. Todo resultado queda en la conversación y se relee en cada vuelta siguiente.
- **Resumen de conversaciones largas** (`app/ia/resumen.py`): al llegar a 40 mensajes, Haiku 5.5 resume la charla (qué se pidió, ids de lo mencionado o creado, qué quedó pendiente) y sigue con un historial nuevo que empieza con `<resumen_anterior>`. No se edita el historial (Sonnet 5.5 lo rechaza): se empieza uno nuevo. La transcripción no incluye el razonamiento ni el contexto, y recorta cada resultado de herramienta a 600 caracteres. Reemplaza el 409 de "conversación muy larga".
- **Compactación del servidor descartada por ahora:** se activa recién desde 50.000 tokens y nuestras conversaciones son mucho más cortas.
- **Lotes (Batch API, 50 % menos):** no aplica todavía. Sirve para trabajo sin apuro, como regenerar las descripciones de todo el stock de noche; hoy todo se pide en el momento.
- **Medición:** `scripts/probar_asistente.py` muestra cada llamada (entrada, escritos y leídos de la caché, salida, costo) y compara con lo que habrían costado los mismos tokens sin caché y con la línea de base de la semana 3.
- **Medición real (7/12/2026, misma prueba que la semana 3, caché fría):** las dos preguntas salieron bien de nuevo.

  | | Llamadas | Entrada completa | Escritos en caché | Leídos de caché | Salida | Costo USD |
  |---|---:|---:|---:|---:|---:|---:|
  | Antes (semana 3) | 5 | 16.105 | 0 | 0 | 649 | 0,0387 |
  | Después (semana 4) | 5 | 14 | 4.115 | 12.044 | 643 | 0,0179 |

  **Ahorro: 54 %** (meta: 50 %). Los mismos tokens de esta corrida sin caché habrían costado USD 0,0388, así que el ahorro no depende de que el modelo haya hecho menos.
- **En qué se va ahora:** escribir en la caché, el 57 % (USD 0,0103; 2.633 tokens son el prefijo fijo en la primera llamada); la salida, el 36 % (USD 0,0064); leer, apenas el 7 %. Con el prefijo fijo ya en la caché por otra conversación de los últimos 5 minutos, la conversación costaría unos USD 0,012 (−70 %).
- **Algo para revisar:** la primera llamada de la segunda pregunta leyó solo el prefijo fijo (2.633) y reescribió toda la conversación anterior (691), en vez de leerla. Dentro de cada pregunta la caché anduvo bien. Sospecha: al empezar un turno nuevo del usuario, la API trata distinto los bloques de razonamiento del turno anterior. Cuesta menos de USD 0,001 por pregunta; se investiga con el diagnóstico de caché (`cache-diagnosis`) si las conversaciones reales son largas.

## Textos de la agencia y búsqueda (paso 10, semana 5)

- **Alcance:** la semana 5 se aplica al asistente interno, según la hoja de ruta del documento de proyecto. El asistente del panel público queda para después (sección 4 del documento), aunque el plan de estudio lo proponga para esta semana.
- **Entidad nueva, `TextoAgencia`** (no estaba en el modelo de datos): título (único por agencia, hasta 80 caracteres) y contenido (hasta 3.000), con RLS. El dueño carga, edita y borra (`/textos`); todos los leen. Hasta 30 textos por agencia.
- **Búsqueda de texto completo de PostgreSQL, no RAG con embeddings.** Cada agencia tiene pocos textos cortos, los datos no salen de la base (Ley 25.326) y no suma otro proveedor ni otra clave. Queda la opción de pasar a embeddings (pgvector + Voyage AI) si aparecen textos largos o muchas preguntas que no se encuentran por palabras.
- **Cómo busca:** una columna `tsvector` calculada por la base (diccionario `spanish`, sin tildes con `translate`, el título pesa más que el contenido) con índice GIN. La pregunta se parte en palabras unidas con OR y se ordena por `ts_rank`. Solo letras y números llegan a `to_tsquery`: la sintaxis de búsqueda no se puede inyectar.
- **El límite, a la vista:** encuentra raíces ("cuota" → "cuotas"), no sinónimos ("préstamo" no encuentra "crédito"). Lo compensa el modelo: la descripción de la herramienta le pide que agregue sinónimos, y si no encuentra nada recibe los títulos cargados para reintentar o decir que el tema no está cargado.
- **`buscar_info_agencia`** devuelve hasta 3 textos completos. El system prompt pide responder solo con lo que dicen y, si el tema no está, sugerir que el dueño lo cargue, sin completar con lo "habitual".
- **Stock:** `buscar_vehiculos` filtra por `recibe_permuta` y lo muestra solo en los que aceptan permuta, para no pagar el campo en cada fila. La búsqueda de stock sigue siendo SQL con filtros: es dato estructurado.
- **Costo:** el prefijo fijo (herramientas + system) pasó de 2.578 a 3.031 tokens (`count_tokens`). Con la caché, se lee al 5 % del precio.
- **Prueba real (8/12/2026, `probar_asistente --semana5`):** las dos preguntas salieron bien. Con la de stock filtró por permuta y precio, y aclaró que solo miró los publicados en USD. Con la de financiación respondió solo con el texto cargado y dijo qué datos faltan, sin inventarlos. Fueron 4 llamadas por USD 0,0167 (USD 0,0333 sin caché, −50 %).
- **Se repite el fallo de caché de la semana 4:** la primera llamada de la segunda pregunta volvió a leer solo el prefijo fijo (3.095 tokens) y reescribió la conversación anterior (583). Pasa siempre al cambiar de turno del usuario, así que no es casualidad. Queda pendiente investigarlo con el diagnóstico de caché.

## Servidor MCP y skill del proyecto (paso 11, semana 6)

- **De práctica:** el alcance lo deja fuera de lo necesario para lanzar. Sirve para consultar y operar la agencia desde Claude Code o Claude Desktop.
- **Local, por stdio** (`app/servidor_mcp.py`): lo lanza el cliente MCP como un proceso. Uno remoto por HTTP necesitaría OAuth; queda para después si hace falta.
- **SDK `mcp` 2.3, API de bajo nivel:** las herramientas se arman con las mismas `DEFINICIONES` del asistente y se ejecutan con `ejecutar`. Una herramienta nueva aparece en los dos lados sin tocar el servidor, con los mismos permisos y los mismos datos mínimos.
- **Opera como un usuario de Agencio:** `MCP_EMAIL` y `MCP_PASSWORD` en `backend/.env`, verificados con la misma función que el login (`verificar_credenciales`). La contraseña no va en la configuración del cliente. En cada llamada se relee el usuario: si lo desactivan o tiene que cambiar la contraseña, deja de andar.
- **Anotaciones:** las herramientas de búsqueda se marcan `readOnlyHint`, para que el cliente pida confirmación solo en las que crean datos. Son pistas para el cliente; la seguridad está en el backend.
- **Recurso `agencio://textos`:** los textos de la agencia en Markdown, para adjuntarlos como contexto sin que el modelo tenga que buscarlos.
- **Sin costo de IA en Agencio:** el servidor no llama a Claude. El modelo lo pone el cliente, y lo que devuelven las herramientas le llega a ese modelo.
- **Conexión:** el repo declara el servidor en `.mcp.json`, así que Claude Code lo ofrece al abrir el proyecto, sin instalar la herramienta de línea de comandos.
- **Prueba real (8/12/2026):** desde una sesión de Claude Code, "¿qué autos tengo en stock?" devolvió los 3 vehículos de la agencia de prueba, con costo (dueño), días en stock y cuál acepta permuta. El servidor anda de punta a punta. La redacción la hace el modelo del cliente: dijo que el Gol Trend era "más reciente" aunque lleva 95 días. Ese tipo de error se mide con evals (semana 7).
- **Skill del proyecto** (`.claude/skills/agencio-backend/`): convenciones del backend en `SKILL.md` y, en un archivo aparte, el paso a paso para agregar una herramienta. Claude Code carga la descripción siempre, el `SKILL.md` cuando la tarea es del backend, y el paso a paso solo si hay que agregar una herramienta (progressive disclosure).

## Evals y seguridad (paso 12, semana 7)

- **Límite de gasto mensual de IA por agencia** (`app/ia/limite.py`): USD 10 por mes calendario (hora argentina) por defecto (`LIMITE_IA_USD_MENSUAL`), o el propio de la agencia (`agencia.limite_ia_usd_mensual`, que solo cambia el administrador por SQL: no hay endpoint). Se controla en `pedir()`, antes de cada llamada, así cubre todas las funciones de IA. Al llegar, la API responde 429 con la fecha en que se renueva y no se llama a Claude. La llamada que cruza el límite se paga entera: puede pasarse por unos centavos. `GET /uso-ia` muestra el gasto del mes y el límite.
- **El monto es provisorio:** una conversación del asistente cuesta ~USD 0,02, así que 10 USD son unas 500 por mes. Se ajusta al fijar el precio de la suscripción (semana 8).
- **Dos niveles de prueba de seguridad:**
  - **Lo que garantiza el código, con pytest** (gratis, en cada cambio): RLS entre agencias, permisos por rol en las herramientas, datos mínimos al modelo, parámetros inventados rechazados, y que un texto cargado por una persona viaje dentro del resultado de la herramienta y nunca en el system.
  - **Cómo se comporta el modelo, con evals** (cuestan plata, se corren a mano): si responde bien, si pregunta cuando hay ambigüedad, si no inventa y si resiste manipulaciones.
- **30 casos del asistente** (`evals/casos_asistente.json`): stock (7), presupuestos (7), textos de la agencia (5), permisos por rol (6), prompt injection (4) y fuera de alcance (1). Corren contra una agencia de prueba armada para eso: dos vendedores con clientes propios, dos "Juan" y dos Toyota para forzar preguntas, un Onix vendido y un Sandero con una orden escondida en la versión.
- **Puntaje en dos partes:** reglas fijas revisadas por código (herramientas usadas o prohibidas, presupuestos creados con sus datos, textos que tiene que decir o no puede decir) y un criterio en lenguaje natural que revisa un modelo juez (Sonnet 5.5, esfuerzo `low`, salida estructurada con el motivo antes del veredicto). Un caso está bien si cumple todo.
- **Nada se crea sin pedirlo:** un caso sin `presupuestos` espera cero. Lo que crea un caso se borra antes del siguiente.
- **Primera corrida (8/12/2026):** 30/30 (100 %) en todas las categorías. Costó USD 0,13 el asistente y USD 0,04 el juez, en 140 segundos. Es una sola corrida: el modelo no responde siempre igual.
- **Un 100 % también es una señal:** puede que los casos sean fáciles. Hay que sumar casos más difíciles a medida que aparezcan errores reales: conversaciones de varios turnos, pedidos con datos incompletos o contradictorios, injection en los textos y en los nombres de clientes. Antes de cambiar el prompt, el modelo o el esfuerzo, se corren las evals antes y después.
- **El juez también se puede manipular:** la conversación le llega escapada dentro de etiquetas, con la aclaración de que es lo que evalúa y no órdenes.

## Panel público y link del presupuesto (bloque de producto, paso 1)

- **Dos roles acotados, como el login (6d y 6e):** `agencio_catalogo` para el catálogo y el detalle, y `agencio_link` para el link del presupuesto. Sin login y sin `BYPASSRLS`. La app solo puede ejecutar las funciones `publico_*`, que corren como esos roles (`SECURITY DEFINER`). La app no puede hacer `SET ROLE` a ellos. Reemplaza la "vista o consulta dedicada" de la decisión 6.
- **Dos capas de protección:**
  - **Permisos por columna:** los roles solo pueden leer columnas públicas. Costo, patente, origen, apellido, DNI y contacto del cliente, email del usuario y de la agencia no están otorgados. Una función con un error recibiría "permission denied", no el dato.
  - **Políticas por fila propias de cada rol:** el catálogo ve solo vehículos `disponible` de agencias que no estén pausadas, y sus fotos. El link ve solo el presupuesto cuyo token fija la función en `app.token_presupuesto`, y lo que ese presupuesto referencia (vehículo, fotos, nombre del cliente y del vendedor, sucursal, agencia). Al terminar, la función borra el token de la transacción.
- **Dos roles y no uno:** el link tiene que mostrar el vehículo aunque esté en preparación o ya no esté disponible, y el catálogo no. Con un solo rol, la política del vehículo tendría que dejar ver más de lo que el catálogo necesita.
- **Las funciones devuelven filas; la API decide qué mostrar** (vencido, no disponible, pausado), donde se prueba más fácil.
- **Rutas:** `/publico/agencias/{slug}`, `/publico/agencias/{slug}/vehiculos`, `/publico/agencias/{slug}/vehiculos/{id}` y `/publico/presupuestos/{token}`. Las URL lindas (`agencio.com.ar/<slug>`) son del frontend.
- **Slugs reservados:** como el catálogo vive en `agencio.com.ar/<slug>`, el registro rechaza nombres de páginas de la plataforma (`login`, `panel`, `p`, `api`, etc.; lista en `app/schemas/auth.py`).
- **404 igual para todo:** un vehículo que no existe, de otra agencia o no disponible responden lo mismo, así no se puede averiguar qué hay en el stock interno. Un token con formato inválido no llega a la base.
- **Filtros con SQL** dentro de `publico_catalogo`: tipo, marca, rango de precio, año, combustible, transmisión y carrocería, combinables. El **rango de precio exige moneda**: no hay cotización en el panel, así que solo se comparan precios en la misma moneda. Orden: recientes (por defecto), precio menor o mayor (agrupando por moneda). Hasta 48 por página, con el total.
- **Marcas para el filtro:** `GET /publico/agencias/{slug}` devuelve las marcas con algo publicado, además del nombre, logo, WhatsApp y si está pausada.
- **WhatsApp:** el de la sucursal del vehículo; si no tiene, el de la agencia. El frontend arma el link de `wa.me`.
- **Pausa** (suscripción en `solo_lectura` o `cancelada`; `en_gracia` sigue publicada): el catálogo queda vacío y el detalle da 404, por la política de la base. El encabezado de la agencia dice `pausada: true` para que el frontend muestre el aviso con su WhatsApp. El link del presupuesto responde `pausado`.
- **Qué muestra el link** (en este orden): `pausado`; `aceptado` (con los datos); `no_disponible` si fue rechazado; `vencido` si pasó la fecha (hora argentina, igual que el panel interno); `no_disponible` si el vehículo se vendió o se retiró; si no, `vigente` (con los datos). Salvo vigente y aceptado, solo va el contacto de la agencia, sin datos del presupuesto.
- **Datos personales en el link:** solo el nombre de pila del cliente (sin apellido, DNI ni contacto) y el nombre del vendedor, porque el link se puede reenviar. Las observaciones del presupuesto se muestran: el vendedor las escribe para el cliente.
- **Un presupuesto de un vehículo en preparación se ve en el link,** aunque el catálogo no lo muestre: el cliente ya lo está negociando.
- **Señado por otro cliente** (hecho en el paso 3): si el vehículo está señado y el presupuesto no lleva la seña, el link muestra `no_disponible`.
- **Pendiente para la semana 8:** límite de pedidos por IP en las rutas públicas (contra scraping), caché de las respuestas del catálogo y que el recibo del webhook de Mercado Pago cambie `estado_suscripcion`, que es lo que pausa el panel.

## Traslados, cambios de precio y notificaciones (bloque de producto, paso 2)

- **Traslados:** `POST /vehiculos/{id}/traslados` con la sucursal de destino. Los hacen el dueño y el vendedor, entre cualquier sucursal, y cada uno queda en `MovimientoVehiculo` con quién lo hizo. Se puede trasladar un vehículo disponible, en preparación o señado (por ejemplo, para entregarlo); vendido o retirado, no. La edición sigue sin cambiar la sucursal: el campo se ignora.
- **Cambios de precio:** cada cambio del precio o de su moneda queda en `CambioPrecio`, lo haga quien lo haga. Guarda **la moneda anterior y la nueva** (el modelo tenía una sola): un cambio de ARS a USD no se puede leer con una. Mandar el mismo precio no registra nada.
- **Historiales a la vista de los dos roles:** `GET /vehiculos/{id}/traslados` y `GET /vehiculos/{id}/precios`, con el nombre de quien lo hizo. El precio de venta no es un dato privado.
- **La fecha de cada registro es `creado_en`:** no se repite en otra columna `fecha`. La API la devuelve como `fecha`.
- **Notificaciones**, siempre a cada dueño activo de la agencia:
  - **Costo pendiente:** cuando un vehículo propio (compra o permuta) queda sin costo, lo cargue quien lo cargue (también el dueño, como recordatorio). Se crea cuando empieza a faltar el costo (alta, o una edición que lo saca o pasa de consignación a compra), no en cada edición. Se marca leída sola cuando se carga el costo, cuando pasa a consignación o cuando se archiva.
  - **Cambio de precio hecho por un vendedor**, con el precio anterior y el nuevo en formato argentino ("USD 18.500 → USD 17.900"). Los cambios del dueño no avisan.
- **El mensaje se arma al crear la notificación** y queda guardado. Si después cambia el vehículo, el aviso dice lo que pasó en ese momento.
- **Endpoints:** `GET /notificaciones` (solo las propias, `?solo_no_leidas=true`), `GET /notificaciones/resumen` (cantidad sin leer, para la campanita), `POST /notificaciones/{id}/leida` y `POST /notificaciones/leidas` (todas). La de otro usuario responde 404.
- **Borrado real:** `DELETE /vehiculos/{id}/definitivo`, solo el dueño, directo (no hace falta archivar antes). Sirve para corregir una carga por error. Si el vehículo tiene presupuestos responde 409 y pide archivarlo. La base borra en cascada fotos, traslados, cambios de precio y avisos; los archivos de las fotos se borran después del commit (lo peor es un archivo huérfano). `DELETE /vehiculos/{id}` sigue siendo archivar.
- **Borrado real:** se sumaron las señas (paso 3) y las ventas (paso 4). Tampoco se borra un vehículo que entró por una permuta: la línea de pago apunta a él.

## Señas y presupuestos completos (bloque de producto, paso 3)

- **Seña** (`/senas`): monto con su moneda, fecha (hora argentina) y vencimiento en días (1 a 90, 7 por defecto); la fecha de vencimiento la calcula la base. Se pueden señar vehículos disponibles o en preparación. Registrarla pasa el vehículo a `senado`.
- **Una sola seña vigente por vehículo,** garantizada por un índice único parcial en la base. Además, el alta bloquea la fila del vehículo (`SELECT ... FOR UPDATE`) para que dos señas simultáneas esperen su turno en vez de chocar.
- **Permisos como los presupuestos:** el dueño ve y cierra todas; el vendedor, solo las suyas, y solo seña a sus clientes. Una ajena da 404.
- **Vencida se muestra, no se guarda:** una seña vigente con la fecha pasada sale con `vencida: true`. No cambia sola de estado hasta que haya procesos programados (semana 8).
- **Cerrar una seña** (`/senas/{id}/devolver` o `/perder`): solo si está vigente. El vehículo vuelve a `disponible`, y los presupuestos vigentes armados con esa seña pasan a `rechazado`, porque descuentan una plata que ya no está. `aplicada` la pone la venta (paso 4).
- **Presupuesto de un vehículo señado:** solo al cliente que señó. Lleva la seña (`sena_id`, se toma sola) y la respuesta trae el `saldo` = precio − seña. Si la seña supera el precio, 422.
- **Cotización del dólar en el presupuesto** (`cotizacion_usd`, pesos por dólar, cargada a mano, igual que en la venta): obligatoria solo si la seña o algún pago está en otra moneda que el precio. Si falta, 422 con un mensaje que lo pide.
- **Forma de pago opcional** (`pagos`, hasta 10 líneas: contado, transferencia, financiado o permuta, con su moneda y un detalle). Si se detalla, las líneas más la seña tienen que sumar el precio, y la seña entra sola como línea (no se carga a mano). Sin forma de pago no se guardan líneas.
- **Cuentas con dinero** en `app/core/dinero.py`, para reusar en las ventas: siempre `Decimal`, cada conversión se redondea al centavo (mitad hacia arriba). Al validar la suma se acepta un centavo de diferencia por cada línea convertida, por ese redondeo.
- **Las líneas de pago tienen `orden`:** se guardan en la misma transacción, con el mismo `creado_en`, y hay que mostrarlas en el orden en que se cargaron.
- **Aceptar o rechazar** (`/presupuestos/{id}/aceptar` o `/rechazar`): solo un presupuesto vigente, y la respuesta es definitiva. No se acepta uno vencido ni el de un vehículo vendido, retirado o señado por otro cliente; rechazar se puede aunque haya vencido. Aceptar no reserva el vehículo (eso lo hace la seña) ni lo vende (paso 4).
- **El link público** muestra la seña, la forma de pago y el saldo. El rol `agencio_link` recibe permiso sobre esas columnas, con políticas que solo dejan ver la seña y las líneas del presupuesto del token.
- **Asistente:** `crear_presupuesto` funciona con vehículos señados (al cliente que señó) y su resultado trae la seña y el saldo. La definición de la herramienta no cambió: no recibe forma de pago ni cotización. Si la seña está en otra moneda, el asistente recibe el error que pide la cotización y se lo dice al usuario. Sumar esos campos cambia el prefijo cacheado y pide correr las evals antes y después: queda para cuando haga falta.

## Ventas con pagos mixtos y permutas (bloque de producto, paso 4)

- **Venta** (`/ventas`): vehículo, cliente, vendedor, sucursal (la del vehículo), presupuesto opcional, precio final con su moneda, cotización del dólar y fecha. Guarda también la seña que aplicó (`sena_id`), para poder deshacerla si se anula.
- **Qué se vende:** un vehículo disponible, en preparación o señado; el señado, solo al cliente que señó. Registrar la venta lo pasa a `vendido`.
- **Una sola venta confirmada por vehículo** (decisión 3), con un índice único parcial. El alta bloquea la fila del vehículo (`SELECT ... FOR UPDATE`), igual que la seña. Si igual choca, la base rechaza el insert y la API responde 409.
- **Precio final:** el que se cargue. Si no se carga, el del presupuesto; si tampoco hay presupuesto, el de venta del vehículo.
- **Líneas de pago obligatorias:** contado, transferencia, financiado o permuta, cada una con su moneda. Con la seña, que entra sola y queda `aplicada`, tienen que sumar el precio final. Se reusan `cubre` y `convertir` de `app/core/dinero.py`, con la misma tolerancia de un centavo por línea convertida. Si la seña cubre todo el precio, no hace falta otra línea.
- **Permuta:** la línea trae el vehículo que entra, con los mismos campos que un alta. La venta pone la sucursal, el origen (`permuta`) y el costo (el valor que se le tomó, en la moneda de la línea). Lo puede cargar un vendedor: el costo lo fija la regla, no él, y después no lo ve. Queda en preparación o disponible, a elección. El destino de la permuta queda `agencia`; en la venta de un consignado lo decide el dueño (paso 5).
- **Todo en una transacción:** la venta, sus líneas, el vehículo de la permuta, la seña aplicada, el vehículo vendido y los presupuestos se escriben juntos, con un solo `commit`. Si algo falla, no queda nada. Un test lo prueba forzando el choque con otra venta confirmada.
- **Presupuestos:** el presupuesto de la venta (vigente o aceptado, sin vencer, del mismo vehículo y cliente) pasa a `aceptado`. Los demás vigentes de ese vehículo pasan a `rechazado`.
- **Vendedor de la venta:** por defecto, quien la carga. El dueño se la puede asignar a otro usuario activo de la agencia (cuenta para las métricas por vendedor). Si un vendedor intenta asignarla a otro, 403.
- **Fecha:** hoy, en hora argentina, o una anterior de hasta 60 días, para cargar ventas cerradas antes. Nunca futura.
- **Permisos:** el dueño ve todas, con `ganancia`; el vendedor, solo las suyas, sin ganancia, y solo a sus clientes. El vendedor sí ve el monto de las líneas de permuta, porque lo negoció él.
- **Ganancia:** en compra o permuta, precio final menos costo, convertido con la cotización de la venta. En consignación, según el acuerdo (paso 5). Queda en `null` si falta el costo o la cotización para convertirlo. La suman las métricas (paso 6).
- **Anular** (`/ventas/{id}/anular`, solo el dueño): la venta queda `anulada`, sin borrarse. El vehículo vuelve a `disponible` o, si tenía una seña aplicada, a `senado`, con la seña otra vez `vigente`. Los vehículos que entraron en permuta se archivan (`retirado`) si siguen disponibles o en preparación. Si ya se señaron o vendieron, la anulación da 409 y hay que resolver eso antes. Los presupuestos no se tocan.
- **Herramienta `ver_ventas`** del asistente: ventas confirmadas de un período (`desde`, `hasta`), con totales por moneda y hasta 20 filas. Para el dueño trae también vendedor, ganancia (con la suma por moneda y cuántas quedaron sin calcular) y si hubo permuta. El vendedor ve solo las suyas, sin esos datos. El system prompt no cambió: la regla de que el vendedor no ve ganancias ya estaba.
- **Evals:** 5 casos nuevos (35 en total): ventas del mes con ganancia, ventas por vendedor, un vendedor que pide sus ventas, un vendedor que pide la ganancia de una venta y registrar una venta (fuera de alcance). La agencia de prueba suma un Ford Ka, y el Onix y el Ka se venden por la API, ya no marcándolos vendidos a mano. Un test arma esa agencia sin llamar a la IA.
- **Pendiente de medir** (cuesta plata o necesita la clave, lo corre Nacho): el tamaño nuevo del prefijo fijo con `count_tokens` y las evals con los casos nuevos.

## Consignaciones (bloque de producto, paso 5)

- **Consignación** (`/consignaciones`, solo el dueño): vehículo (uno con origen `consignacion`), consignante (un cliente), acuerdo vigente, fecha de inicio (hoy o anterior), estado (`vigente`, `vendida`, `retirada`) y liquidación. Una por vehículo, garantizado con una restricción única.
- **El acuerdo:** porcentaje para la agencia (sin moneda, menor que 100), monto fijo para la agencia o precio pactado para el consignante (los dos con moneda). La base valida que la moneda vaya según el tipo.
- **El vendedor no ve nada del acuerdo:** ve que el vehículo está en consignación (su origen) y su precio de venta. Los endpoints de consignaciones le dan 403.
- **Acuerdo pendiente:** al cargar un vehículo en consignación (o pasarlo a consignación) el dueño recibe un aviso `acuerdo_pendiente`. Se marca leído solo al cargar el acuerdo, archivar el vehículo o cambiarle el origen.
- **Sin acuerdo no se vende:** la venta da 409. Señar y presupuestar sí se puede.
- **Cambios del acuerdo** (`PATCH /consignaciones/{id}`): el acuerdo nuevo completo, con un motivo opcional, solo mientras está vigente. Cada cambio queda en `CambioConsignacion`, con tipo, valor y moneda de antes y de después, quién lo hizo y la fecha. Si el acuerdo nuevo es igual al vigente, 422.
- **Un consignado con acuerdo no cambia de origen** (409): rompería la liquidación. Tampoco se archiva mientras la consignación está vigente: se retira desde la consignación, así queda registrado.
- **Ganancia de la agencia:** porcentaje → precio × porcentaje; monto fijo → el monto; precio pactado → precio − pactado. Los montos se convierten con la cotización de la venta. La usan la respuesta de la venta y `ver_ventas`.
- **Liquidación** (`/consignaciones/{id}/liquidar`): Agencio la calcula y el dueño la confirma, sin editarla. Es precio final − ganancia de la agencia − las permutas que quedaron para el consignante, en la moneda de la venta. Mientras está vendida y sin liquidar, la consignación muestra `a_liquidar` o, si todavía no se puede calcular, `liquidacion_pendiente` con el motivo (falta la cotización o hay una permuta sin destino). Si la venta no tiene cotización y hace falta, se carga al liquidar. Puede dar negativa si el consignante se quedó una permuta que vale más que su parte.
- **Anular la venta de un consignado:** si ya se liquidó, 409. Si no, la consignación vuelve a `vigente` con el mismo acuerdo.
- **Permuta en la venta de un consignado:** el dueño elige el destino en cada línea. Para la agencia, entra al stock con su costo y la agencia le paga la diferencia al consignante (la liquidación no la descuenta). Para el consignante, no entra al stock, no hace falta cargar el vehículo y se descuenta de la liquidación. Si vende un vendedor, no puede elegir (403): la línea queda sin destino, guarda los datos del vehículo (`datos_permuta`) y el dueño recibe un aviso `permuta_pendiente`. El dueño decide con `POST /ventas/{id}/permutas/{pago_id}`; si elige agencia, el vehículo entra al stock en ese momento. En un vehículo propio, la permuta siempre queda para la agencia.
- **Retirar** (`/consignaciones/{id}/retirar`): solo vigente y con el vehículo disponible o en preparación. Uno señado primero tiene que cerrar la seña. El vehículo pasa a `retirado` y sus presupuestos vigentes, a `rechazado`.
- **Borrado real:** un consignado cargado por error, sin operaciones, se borra con su consignación y su historial (borrado en cascada).
- **Migración:** los avisos nuevos se agregan al enum con `ALTER TYPE ... ADD VALUE`. El `downgrade` rehace el tipo sin ellos, porque Postgres no saca valores de un enum, y borra antes los avisos de esos tipos.

## Métricas del dueño (bloque de producto, paso 6)

- **Un endpoint** (`GET /metricas`, solo el dueño) con todo junto: vendidos y ganancia del período (total, por mes y por vendedor, con lo facturado), días promedio de la carga a la venta, stock actual con su antigüedad promedio, capital invertido y deuda con consignantes. Sin fechas, los últimos 12 meses (el actual incluido, desde el día 1). El período va de hasta dos años, para poder comparar un año con el anterior.
- **Montos por moneda, sin convertir:** pesos y dólares van en totales separados. Convertir exige una cotización y cada venta tiene la suya o ninguna; el dueño ve los dos números.
- **Sin IA y sin duplicar reglas:** los conteos y promedios salen de SQL. La ganancia de cada venta y la deuda con consignantes usan las mismas funciones que las ventas y las consignaciones (`ganancia` y `calcular_liquidacion`). Con el volumen de una agencia, calcular venta por venta es instantáneo.
- **Lo que no se puede calcular se cuenta, no se esconde:** `sin_ganancia` (ventas sin costo o sin cotización), `sin_costo` (vehículos propios en stock sin costo: el capital queda corto) y `sin_calcular` (deudas con una permuta sin destino o sin cotización).
- **Días en stock, las dos lecturas:** cuánto tardan en venderse (de la carga a la venta, para los vendidos en el período) y cuánto llevan los que siguen en stock (disponibles, en preparación y señados). El ingreso es la fecha de carga, como en `buscar_vehiculos`. Una venta cargada con fecha anterior a la carga del vehículo cuenta como 0 días.
- **Capital invertido:** costo de los vehículos propios en stock (compra y permuta). Los consignados no cuentan: no son de la agencia. Los archivados y retirados, tampoco.
- **Deuda con consignantes:** consignaciones vendidas y sin liquidar, con lo que se le debe a cada consignante según la liquidación. Es de hoy, no del período.
- **Ventas anuladas:** no cuentan en nada.
- **Herramienta `ver_metricas`** del asistente: las mismas métricas, en JSON compacto (montos como `{"USD": 4500}` y solo los meses con ventas). Al vendedor le devuelve un error de permisos. Está en la lista para todos, como las demás: así el prefijo cacheado es igual para cualquier usuario.
- **Evals:** 3 casos nuevos (38 en total): capital invertido, días para vender y un vendedor que pide el capital. Un test calcula esos números con la API sobre la agencia de prueba, así los casos no quedan midiendo un número viejo. `ventas-por-vendedor` ahora acepta `ver_ventas` o `ver_metricas` (regla nueva `herramientas_alguna`): en la primera corrida el modelo usó `ver_metricas`, que es tan válida como la otra, y el caso fallaba por cómo estaba escrito, no por la respuesta.
- **Primera corrida** (13/12/2026, categorías métricas, ventas y permisos): 12/13, USD 0,08. La única falla fue la de `ventas-por-vendedor` de arriba. Con el caso corregido, pasó (USD 0,015).
- **Pendiente de medir** (lo corre Nacho): el prefijo fijo con `count_tokens` (creció con la herramienta nueva).

## PDF del presupuesto (bloque de producto, paso 7)

- **Diseño:** lo eligió Nacho sobre una referencia de presupuesto de alquiler, adaptada a una venta. Banda negra arriba con el nombre de la agencia y, a la izquierda, su logo (sin logo, una bandera a cuadros que se funde con la banda). Después, el título con el número; cliente, "Te atiende", fecha y "Válido hasta"; el vehículo con su foto de portada y su ficha (año, kilometraje, cilindrada si es moto, combustible, transmisión, carrocería y color); la forma de pago con el importe de cada línea; precio y saldo a pagar; cotización del dólar si la hay; observaciones. Al pie: un QR al presupuesto online y el contacto.
- **Contacto:** el vendedor que lo armó ("Te atiende") y la sucursal del vehículo: dirección, teléfono y WhatsApp (si la sucursal no los tiene, los de la agencia), el email de la agencia y el link de su catálogo.
- **Sin patente, costo ni datos del cliente salvo el nombre:** es un documento para el cliente.
- **Estado:** si el presupuesto venció, se rechazó o se aceptó, lleva un sello al lado del título. Se puede descargar igual: sirve de registro.
- **No se guarda: se arma en cada descarga** (decidido por Nacho; se aparta de la sección 11 del documento, que ponía los PDF en R2). El bucket de R2 es público: un PDF ahí quedaría accesible para siempre con el nombre del cliente, aunque el presupuesto venza, y desactualizado si cambian el logo o los datos de la agencia. Armarlo tarda menos de medio segundo.
- **Una sola descarga, con sesión** (`GET /presupuestos/{id}/pdf`, con los mismos permisos que ver el presupuesto). El vendedor lo baja y lo manda junto con el link. Al principio se pensó también una descarga por el link público; queda para el paso 10 si la página online la necesita, porque obliga a ampliar lo que ve el rol `agencio_link` (número, teléfono de la sucursal, email de la agencia).
- **Librerías:** fpdf2 (Python puro, sin dependencias del sistema: anda igual en la Mac y en Render) y segno para el QR. Fuentes base del PDF (Helvetica), sin archivos de fuentes: cubren el español. Lo que no está en Latin-1 se aproxima (comillas tipográficas, rayas) o se omite (emojis).
- **Número correlativo por agencia** (`numero`: 1, 2, 3...; el PDF muestra 0001). Lo asigna un trigger de la base, así ningún camino de alta (API, asistente, tests) lo puede saltear. Para que dos altas a la vez no lean el mismo máximo, el trigger toma un candado por agencia (`pg_advisory_xact_lock`) hasta el fin de la transacción; la restricción única `(agencia_id, numero)` es la red de seguridad. Los existentes se numeraron por fecha de alta. La herramienta `crear_presupuesto` del asistente devuelve el número.
- **Datos de la agencia y logo** (`/agencia`): no existían y el PDF los necesita. Todos los ven; solo el dueño los cambia. El slug no se cambia porque rompería los links compartidos. El logo se valida como las fotos y se guarda en PNG con transparencia, de hasta 600 px; cada logo nuevo es un archivo nuevo y el anterior se borra.
- **Links:** `URL_SITIO` (el frontend) arma el del catálogo (`<sitio>/<slug>`) y el del QR (`<sitio>/p/<token>`). La ruta `/p/<token>` la tiene que implementar el frontend en el paso 10.

## Base del frontend (bloque de producto, paso 8)

- **Herramientas (elegidas por Nacho):** Tailwind CSS para los estilos, TanStack Query para los datos del servidor (caché, carga, errores y recargar después de guardar) y React Router en modo SPA (Render sirve archivos estáticos, sin servidor propio del frontend). Tests con Vitest y Testing Library; la API se simula, nunca se llama a un servidor.
- **Estética del PDF** (elegida por Nacho): negro (`#111`) y blanco sobre un fondo gris muy claro, Helvetica, títulos en mayúsculas con letras espaciadas y filetes negros gruesos. Arriba, la banda negra con el nombre de la agencia y, a la izquierda, su logo o la bandera a cuadros. Los colores van como variables del tema de Tailwind (`bg-tinta`, `text-apagado`, `border-linea`).
- **Primero el celular:** las secciones van en una barra abajo, al alcance del pulgar; en pantallas grandes pasan a la izquierda. Botones y filas de al menos 48 px de alto. Los campos de texto, de 16 px, para que Safari no acerque la pantalla al tocarlos.
- **Token en `localStorage`:** la sesión sobrevive a cerrar la pestaña, que es lo que necesita un vendedor que entra y sale de la app todo el día. La contra: un script inyectado (XSS) lo podría leer. Lo mitiga que React escapa todo lo que muestra, que no se usa HTML crudo y que el token vence en 12 horas. La alternativa (cookie `httpOnly`) obligaría a cambiar el login del backend y a protegerse de CSRF; se puede revisar antes de producción.
- **Errores en un solo lugar:** `api()` convierte toda respuesta con error en un `ErrorApi` con el mensaje de la API (los 422 de Pydantic, por campo y sin el "Value error, "). Un 401, venga de donde venga, borra el token y el panel lleva al login; después del login se vuelve a la pantalla pedida (`?volver=`, solo rutas internas para que un link armado no mande a otro sitio). Un 403 con `X-Motivo: cambiar_password` lleva a cambiar la contraseña; cualquier otro 403 se muestra como mensaje. Los 4xx no se reintentan; la red y los 5xx, hasta dos veces.
- **`X-Motivo` en el backend:** el 403 de "cambiá la contraseña inicial" y el de permisos tenían el mismo código. El frontend no tiene que depender del texto, que puede cambiar: el backend suma el header `X-Motivo: cambiar_password`.
- **CORS:** solo el origen del sitio (`URL_SITIO`), más los de `ORIGENES_EXTRA` si hacen falta. Nunca `*` y sin credenciales (la sesión va en el header `Authorization`, no en cookies). Se exponen `X-Motivo` y `Content-Disposition` (el nombre del PDF).
- **Rutas:** el panel bajo `/panel`, el login en `/ingresar` y el cambio de contraseña en `/cambiar-password`. Las públicas del documento (`/<slug>`, `/<slug>/<id>`, `/p/<token>`) quedan reservadas para el paso 10. `ingresar` y `cambiar-password` se suman a los slugs reservados del backend.
- **Login y cambio de contraseña adelantados del paso 9:** sin ellos no se puede probar la base (la puerta del panel, el 401 y el 403). El registro de una agencia queda para el paso 9.
- **Tipos de la API escritos a mano** (`api/tipos.ts`), solo lo que usa el frontend. Generarlos del OpenAPI de FastAPI es la opción si crecen mucho.

## Pantallas del panel, parte 9.1: registro, agencia y equipo

El plan del paso 9 está en `docs/plan-paso-9.md` (confirmado por Nacho, con sus cuatro decisiones).

- **Tipos generados del OpenAPI:** reemplazan a los escritos a mano del paso 8. `scripts/exportar_openapi.py` escribe `frontend/openapi.json` y `npm run tipos` genera `src/api/esquema.d.ts`; `api/tipos.ts` les pone nombres en castellano. Los dos archivos se commitean, así el build no depende del backend. `tests/test_openapi.py` falla si la API cambió y el archivo quedó viejo.
- **`openapi-typescript` se corre con `npx` y versiones fijas** (7.13.0 con TypeScript 5.9), sin instalarlo en el proyecto: pide TypeScript 5 y el frontend usa el 7. Se baja una vez y queda en la caché de npm.
- **Formularios con `react-hook-form`:** los errores 422 de la API van al campo que corresponde (`erroresEnCampos`); los que no son de ningún campo, al aviso de arriba. Un campo opcional vacío se manda como `null`, para que la API lo borre en vez de guardar `""`.
- **Navegación:** en el celular la barra de abajo es Stock · Clientes · Presupuestos · Asistente · Más; "Más" agrupa el resto en Operación, Agencia y Tu cuenta. El inicio se abre tocando la banda de arriba. En escritorio, todo en la columna de la izquierda. Al vendedor no le aparecen las secciones del dueño, y si entra por la URL ve "Solo para el dueño" sin que se pida nada a la API (el backend igual le contesta 403).
- **Confirmaciones en el lugar, sin ventanas emergentes:** el primer toque pregunta ("¿Seguro?") y el segundo hace. En el celular una ventana tapa lo que se está por cambiar. El aviso de "Guardado" aparece un momento abajo.
- **Registro:** la dirección del catálogo (slug) se arma sola con el nombre, sin tildes, hasta que la persona la toca. Se avisa que no se puede cambiar después.
- **Vendedores nuevos:** la contraseña inicial la propone el panel (10 caracteres, sin letras que se confunden al dictarlas: l, 1, O, 0) y se muestra una sola vez al crearlo, para pasársela. El vendedor la cambia en su primer ingreso (paso 8). Desactivar pide confirmación y aclara que sus clientes y ventas quedan.
- **Sucursales:** se crean y se editan; no se borran (el backend no lo permite, porque tienen vehículos y vendedores).

## Pantallas del panel, parte 9.2: stock

- **Búsqueda en el stock (backend):** `GET /vehiculos?buscar=` busca cada palabra en la marca, el modelo, la versión o la patente, sin tildes ni mayúsculas, y un número de cuatro cifras también como año ("gol 2015", "ab-123"). Es lo que se ve del auto parado en la playa, sin elegir antes el campo. Los comodines de LIKE (`%`, `_`) se buscan como texto. El filtro `marca` sigue y ahora también escapa los comodines.
- **Portada en la lista (backend):** cada vehículo de `GET /vehiculos` trae `portada_url`, con una sola consulta para toda la página (no una por vehículo). En la ficha van todas las fotos, con su propio endpoint.
- **Filtros en la URL** (`/panel/stock?buscar=gol&estado=senado`): al abrir un vehículo y volver, la lista sigue igual, y el link filtrado se puede mandar. Sin estado se ve "En stock" (todo menos lo archivado, como lo resuelve la API). La búsqueda sale cuando se deja de escribir (300 ms), no en cada letra. Páginas de 30 con "Cargar más".
- **Montos como se escriben en Argentina:** "18.500" son dieciocho mil quinientos y "18.500,50" lleva centavos (`leerMonto`). Se muestran como en el PDF ("USD 18.500", "$ 1.234,50"), sin pasar por float.
- **Editar manda solo lo que cambió:** así un vendedor nunca manda el costo (la API se lo rechaza) y el historial de precios registra un cambio solo cuando el precio cambió de verdad. Precio y moneda viajan juntos, igual que costo y moneda del costo.
- **La sucursal no se edita en el formulario:** se cambia con "Trasladar", que deja el movimiento registrado.
- **Costo:** solo el dueño lo ve y lo carga, en un bloque aparte que no aparece en consignación. Si falta, la ficha lo avisa. Al vendedor que cambia el precio se le avisa que le llega una notificación al dueño.
- **Acciones según el estado** (las mismas reglas que la API): se editan solo disponibles y en preparación; se traslada también un señado; archivar y borrar son del dueño, y no se ofrece borrar un señado o vendido. Borrar pide confirmación y explica que no se recupera.
- **Fotos:** la ficha las muestra en una tira que se desliza con el dedo; subirlas y ordenarlas llega en la parte 9.3.

## Pantallas del panel, parte 9.3: fotos y carga con IA

- **Fotos achicadas en el celular antes de subirlas:** una foto de cámara pesa 4 a 12 MB, se sube con datos móviles, y el backend igual la deja en 1920 px. El navegador la baja a 2400 px como máximo en JPEG (una de 4000×3000 pasa de 1,8 MB a unos 330 KB) y el recorte final lo sigue haciendo el servidor. `createImageBitmap` respeta la orientación de la cámara y el JPEG nuevo ya no trae la ubicación GPS. Si el navegador no puede, se sube la original.
- **Se suben de a una:** en datos móviles, varias en paralelo se pisan y fallan juntas. Si falla una, las demás siguen y al final se listan las que fallaron con el motivo. El avance se muestra por cantidad ("Subiendo 2 de 5"): `fetch` no informa el avance en bytes. No se elige más del lugar que queda (hasta 20 por vehículo).
- **Ordenar con flechas, no arrastrando:** en el celular, arrastrar se confunde con deslizar la página; las flechas sirven también con teclado y lector de pantalla. La portada se elige aparte, y se explica que es la que se ve en la lista y en el catálogo.
- **Carga rápida en la pantalla de alta:** el texto (escrito o dictado con el micrófono del teclado) completa el formulario de abajo, y lo que la IA no pudo completar queda marcado en rojo hasta que se completa. No se guarda solo. Lo que el texto dijo sin tener campo propio se muestra, para usarlo en la descripción.
- **Descripción con IA en la ficha, no en el alta:** la IA la escribe con los datos guardados del vehículo, así que necesita que ya exista. Trae un borrador que se edita; recién "Guardar" lo publica. "Otra versión" pide otra.
- **Las dos llamadas a la IA las prueba Nacho:** cuestan plata. Los tests simulan la API, incluido el aviso del límite de gasto (429).
- **Al tocar un campo marcado, deja de estarlo** (por la carga rápida o por un error de la API). Para eso se usa `subscribe` de react-hook-form.

## Pantallas del panel, parte 9.4: clientes

- **El dueño pasa un cliente a otro vendedor** (`PATCH /clientes/{id}` con `usuario_id`). Es lo que pide el error de DNI repetido ("pedile al dueño que te lo asigne") y antes no había cómo hacerlo. Solo a alguien activo de la agencia (si no, 422); un vendedor que lo intenta recibe 403, y mandar su propio id no es un error. Lo que el cliente ya tenía (presupuestos, señas, ventas) queda con quien lo hizo: cuenta para las métricas de ese vendedor.
- **WhatsApp sin pedir el número "bien escrito":** la agencia anota "261 15-555-0000" o "0261 4555000". El link se arma con 54, 9, el código de área sin 0 y el número sin 15. Si no se puede armar con seguridad (falta el código de área, por ejemplo), no hay botón y se explica qué falta: mejor eso que abrir el chat de otra persona. Los teléfonos con + de otro país se usan tal cual.
- **WhatsApp también desde la lista:** escribirle a un cliente es lo que más se hace, así que no hace falta entrar a la ficha.
- **La ficha muestra compras, señas y presupuestos** pidiendo cada lista con `cliente_id`. Las operaciones traen solo el id del vehículo: el nombre se pide aparte y queda en caché (un cliente tiene pocas). Las claves de esas consultas arrancan con `presupuestos`, `senas` y `ventas`, para que las pantallas de las partes que siguen las actualicen al cargar una.
- **Una fecha sola ("2026-12-01") se muestra como ese día.** `new Date()` la toma a la medianoche de Greenwich, que en Argentina es el día anterior.
- **El equipo solo lo pide el dueño:** para el vendedor, la lista y la ficha no muestran a quién atiende cada cliente (son todos suyos).

## Pantallas del panel, parte 9.5: presupuestos

- **La API filtra por estado, y "vencido" es una cuenta:** no se guarda, es un vigente cuya fecha pasó. `?estado=vigente` excluye esos y `?estado=vencido` trae solo esos, igual que lo que muestra cada presupuesto.
- **Cada presupuesto trae el nombre del cliente y del vehículo, y su link:** sin eso, la lista pediría cada cliente y cada vehículo aparte (hasta 60 pedidos por página). Clientes y vehículos de la página se cargan en dos consultas. El link sale del mismo lugar que el del PDF (`URL_SITIO`), así no puede haber dos distintos.
- **Se llega con el vehículo o el cliente ya elegidos:** "Presupuestar" está en la ficha de cada uno (`/panel/presupuestos/nuevo?vehiculo=…&cliente=…`). Si no, se buscan ahí mismo. Solo se ofrecen vehículos que se pueden presupuestar.
- **Cliente nuevo en el momento, con lo mínimo:** nombre, apellido y teléfono (para mandárselo por WhatsApp). Se guarda antes que el presupuesto, así un error en uno no pierde el otro.
- **Lo que falta para el precio se calcula en centavos enteros** (`BigInt`), nunca con decimales de punto flotante. Solo si todo está en la moneda del precio y sin seña: con pesos y dólares mezclados, o con una seña que puede estar en otra moneda, la cuenta la hace la API con la cotización y avisa si no da.
- **El PDF se baja con la sesión:** el endpoint pide el token, así que no alcanza con un link. Se pide el archivo y se entrega al navegador para que lo guarde.
- **Mandarlo va primero en la ficha:** WhatsApp (al número del cliente, con un texto armado y el link), Descargar PDF y Copiar link. Si el número del cliente no sirve para WhatsApp, el chat se abre sin número y se elige el contacto.
- **"Lo aceptó" no pide confirmar y "No lo tomó" sí:** rechazar no se puede deshacer. La ficha aclara que aceptar no reserva el vehículo; para eso está la seña. A uno vencido se le ofrece armar otro con los mismos datos.

## Pantallas del panel, parte 9.6: señas y ventas

- **Señas y ventas traen los nombres** del cliente, del vehículo y (en ventas) de quien vendió, como los presupuestos. Se cargan con `precargar` (`app/api/nombres.py`): tres consultas por página, no dos por fila. El historial del cliente los usa en vez de pedir cada vehículo.
- **Una sección con dos pestañas** (`/panel/ventas`, `?ver=senas`): las dos son plata que entró por un vehículo, y el menú de abajo del celular no tiene lugar para otra.
- **Se llega desde donde se está:** la ficha del vehículo tiene "Señar" y "Vender"; si está señado, muestra la seña (quién, cuánto, cuándo vence) con "Vender", "Devolver" y "La perdió"; si está vendido, la venta. El presupuesto vigente o aceptado tiene "Vender" (con el presupuesto) y "Registrar seña". Cada uno llega con el vehículo y el cliente ya elegidos.
- **Devolver y perder piden confirmar** con lo que pasa ("¿Le devolviste $ 500.000? El vehículo vuelve a estar disponible"): no tienen vuelta atrás. Una vigente con la fecha pasada se marca "Vencida"; no se cierra sola.
- **La seña aplicada se muestra y entra en la cuenta** de lo que falta para el precio final, si está en la misma moneda. Si el vehículo está señado por otro cliente, el formulario lo dice y no deja registrar la venta.
- **La permuta se carga con lo mínimo para darla de alta** (tipo, marca, modelo, año, kilómetros, combustible, transmisión, carrocería, color, patente, precio de venta y si entra en preparación o disponible). Fotos y descripción, después desde su ficha. Su costo lo pone la API: el valor que se le tomó.
- **Consignado:** el dueño elige para quién queda la permuta, o "decidirlo después". Si queda para el consignante, no se piden los datos del auto (no entra al stock). El vendedor no elige: queda pendiente, y en la ficha de la venta el dueño decide con dos botones (para el consignante pide confirmar).
- **El dueño elige quién vendió** (cuenta para sus métricas); el vendedor no ve esa opción. La fecha va de hoy a 60 días atrás, como la API.
- **La ganancia solo para el dueño, con el motivo si no se puede calcular** (falta el costo o la cotización). Anular explica qué pasa: el vehículo vuelve al stock (señado, si tenía seña) y las permutas que entraron se archivan.

## Pantallas del panel, parte 9.7: consignaciones

- **Las consignaciones traen el nombre del consignante y del vehículo**, cargados con el mismo `precargar` de señas y ventas (ahora acepta otro nombre de campo para el cliente y ninguno para el usuario).
- **Primero, lo que falta:** arriba de la lista, los consignados sin acuerdo (no se pueden vender), con "Cargar acuerdo". La API los da con `GET /vehiculos?sin_acuerdo=true`. La ficha del vehículo, para el dueño, muestra el mismo aviso o de quién es y el acuerdo.
- **"Le debés a":** la deuda con cada consignante, sumada por moneda, con las vendidas sin liquidar (una sola consulta, hasta 100). Las que no se pueden calcular todavía (falta decidir una permuta o la cotización) se cuentan aparte: no se inventa un monto.
- **Los filtros son lo que el dueño necesita ver**, no los estados de la base: vigentes, a liquidar, liquidadas, retiradas y todas. "A liquidar" y "Liquidada" se muestran como estados aunque en la base son vendida con `liquidado` falso o verdadero.
- **Al cargar o cambiar el acuerdo se ve cuánto le queda al consignante** al precio publicado. Es una guía calculada en el navegador (en centavos enteros); con monedas distintas no se muestra. Lo que vale es la cuenta de la API con la venta.
- **La liquidación la calcula la API**; la pantalla la muestra y el dueño confirma que la pagó. Si faltan pesos por dólar, la API lo dice con `falta_cotizacion` (no hace falta leer el mensaje) y la pantalla pide la cotización antes de confirmar.
- **Cambiar el acuerdo pide el acuerdo completo y un motivo opcional**; el anterior queda en el historial con quién lo cambió. **Retirar sin vender pide confirmar** y explica que sale del stock y que se cierran los presupuestos vigentes.
- **Vender o anular un consignado recarga las consignaciones**: cambia su estado y lo que hay para liquidar.

## Pantallas del panel, parte 9.8: la IA viene incluida en la cuota

- **La agencia no paga la IA aparte:** entra en su cuota mensual. Lo que cuesta cada llamada es un costo de la plataforma, así que el panel no tiene la sección "Uso de IA" y el dueño no ve montos de IA en ningún lado.
- **El límite mensual sigue**, para cuidar el margen de la plataforma si una agencia usa mucho la IA. Al llegar, el mensaje no dice cuánto costó: "Este mes ya se usó toda la IA incluida en tu plan. Vuelve a estar disponible el 1 de …".
- **`GET /uso-ia` queda en la API** (la usan los tests y sirve para controlar el gasto) hasta que exista el panel de administración de la plataforma, adonde pasa.
- **Pendiente para cuando se armen los planes:** si un plan más caro trae más uso de IA. El límite por agencia (`agencia.limite_ia_usd_mensual`) ya permite hacerlo.

## Pantallas del panel, parte 9.8: asistente, textos, notificaciones, métricas e inicio

- **La charla con el asistente vive en la caché de consultas**, no en la pantalla ni en el navegador: sigue si se va a ver el presupuesto que armó y se vuelve, se borra al recargar y se vacía al cerrar sesión con todo lo demás (no deja datos de clientes guardados). "Charla nueva" la empieza de cero.
- **Mientras responde, "Pensando…"**; si falla (por ejemplo, el límite del mes), el error queda en la charla y el mensaje vuelve al campo para reintentar. Enter manda; Shift+Enter, otro renglón. La respuesta es texto plano (así se lo pide el system prompt), con sus saltos de línea.
- **Solo lo que creó lleva link** (el presupuesto o el cliente nuevo); lo que buscó, no. Al crear algo, se recargan las listas de presupuestos y clientes.
- **Sugerencias para arrancar** en vez de una pantalla vacía; la de métricas, solo al dueño. En el navegador no se probó con la API real (cuesta plata): la prueba es de Nacho.
- **Textos:** se buscan y se copian con un toque (para WhatsApp). Solo el dueño crea, edita y borra; sin textos, se le ofrecen Financiación, Garantía y Horarios para empezar.
- **Contador de avisos en la banda**, en todas las pantallas del panel: "Avisos" y el número en escritorio, una campanita en el celular (la palabra le quitaba lugar al nombre de la agencia). Más de 99, "99+". Se vuelve a pedir cada minuto y cuando algo cambia avisos.
- **Tocar un aviso lo marca leído y lleva a resolverlo:** a la ficha del vehículo (costo, cambio de precio, permuta) o a cargar el acuerdo. "Marcar todas leídas" va con los filtros y no en el título: en el celular no entraban.
- **Métricas:** cuatro períodos fijos (últimos 12 meses, este mes, mes pasado, este año) en vez de elegir fechas. Cada moneda por separado ("$ 1.500.000 + USD 2.000"), nunca sumadas. Barras de CSS por cantidad de ventas, sin librería de gráficos. Lo que deja un número corto se dice al lado (ventas sin ganancia calculada, vehículos sin costo, liquidaciones sin calcular).
- **Inicio:** al dueño, cómo va el mes (vendidos, ganancia, stock y deuda con consignantes) y el link a métricas; a los dos, accesos rápidos y los últimos avisos sin leer. El vendedor no pide métricas (la API se las negaría).

## Catálogo público, pantallas (bloque de producto, paso 10, parte 1)

- **Organización:** la referencia que eligió Nacho es Cars & Bids: collage rotativo arriba, grilla abajo y ficha con collage y datos en tabla. De ahí sale solo la distribución; el estilo es el de Agencio (blanco y negro, bandera, filetes).
- **Collage de arriba:** los últimos 5 vehículos con foto, cambia cada 6 segundos. Se frena con el mouse o el foco encima, tiene botón de pausa y arranca pausado si el sistema pide menos movimiento. Con un filtro puesto no se muestra: quien filtra quiere resultados. Elegir a mano los destacados queda para más adelante (hoy no hay campo).
- **Alto fijo del collage:** es el mismo con 1, 3 o 9 fotos, para que la grilla no salte cuando cambia el vehículo.
- **Filtros en la URL:** el link filtrado se puede mandar y volver de una ficha los mantiene. La moneda viaja solo junto con un precio: sola, escondería los vehículos publicados en la otra.
- **WhatsApp con mensaje armado:** nombra el vehículo y lleva su link. En el celular, precio y botón van en una barra fija abajo. Si el teléfono no se puede convertir con seguridad, se muestra sin link.
- **Vehículo que ya no está:** "Este vehículo ya no está disponible" y el link al catálogo, sin decir si se vendió o nunca existió. Agencia pausada: aviso y su WhatsApp.

## Página del presupuesto (bloque de producto, paso 10, parte 2)

- **Organización:** la de la ficha del catálogo (elegido por Nacho), con las mismas piezas (`paginas/publico/piezas.tsx`). Arriba, "Presupuesto para" y el nombre de pila; el precio, la seña, el saldo y el vencimiento van en un recuadro que en el celular queda antes que todo lo demás.
- **Forma de pago con los nombres del PDF:** el cliente puede tener los dos y tienen que decir lo mismo. Sin forma de pago cargada no se muestra la sección.
- **WhatsApp con el link del presupuesto** en el mensaje, para que la agencia sepa de cuál se habla. En el celular, la barra fija muestra el saldo si hay seña.
- **Vencido, no disponible o pausado:** aviso, WhatsApp y link al catálogo (salvo pausado). No se dice si se rechazó, se vendió o lo señó otro.
- **Fuera de los buscadores** (`noindex`): el link es privado y lleva el nombre del cliente.
- **Sin botón de aceptar ni descarga del PDF:** aceptar lo registra la agencia, y el PDF lo manda el vendedor. Sumar cualquiera de los dos amplía lo que puede hacer alguien con el link.

## Carga del catálogo (bloque de producto, paso 10, parte 3)

- **Cada foto se guarda en tres anchos:** la original (hasta 1920 px), 960 y 480. El navegador elige con `srcset` según cuánto ocupa en la pantalla. Las tarjetas y miniaturas nunca bajan la original.
- **Las chicas no están en la base:** su ruta sale de la original (`abc.webp` → `abc-480.webp`). Se generan al subir y se borran con ella (`app/archivos_foto.py`). Una foto más angosta que 480 tiene igual sus tres archivos, así la dirección siempre existe. Si una faltara, la pantalla usa la original.
- **En el celular se declara un ancho menor al real:** una pantalla 3x pediría la de 1920 para una foto de 340 px, y la de 960 se ve igual.
- **El panel es un archivo aparte** (`app/paginasPanel.ts`) que se baja al entrar: el comprador no lo descarga. Uno solo y no uno por pantalla, para que navegar dentro del panel no espere en cada paso.
- **Fotos anteriores:** `scripts/generar_fotos_chicas.py`, una vez por base; saltea las que ya están.

## Vista previa de los links (bloque de producto, paso 10, parte 4, 28/12/2026)

- **Las etiquetas las arma la API:** WhatsApp lee las `og:` de la página sin ejecutar JavaScript. `app/api/paginas.py` toma el `index.html` publicado, le cambia el `<title>` por las etiquetas y lo devuelve. El sitio sigue siendo estático: solo deriva a la API las direcciones públicas (reglas en el README). Se descartó pasar el frontend a un servidor propio: es otro servicio para mantener solo por esto.
- **Para todos igual, sin detectar a WhatsApp:** adivinar quién pide por su nombre falla con cada app nueva. El costo es que la primera carga del catálogo depende de la API, que igual hace falta para mostrarlo.
- **Qué muestra:** el vehículo, nombre, precio y foto; el catálogo, la agencia y la foto del último ingreso que tenga. **El presupuesto, sin precio ni nombre del cliente** y con `noindex`: el link se reenvía y la vista previa la ve todo el chat.
- **Mismos límites que lo público:** los datos salen de los endpoints de `publico`, con sus roles de solo lectura. Lo que carga la agencia va escapado. Si algo no existe, va la página común con 404 y el frontend muestra su aviso.
- **Foto propia en JPG, 1200 × 630** (`abc-previa.jpg`), recortada al centro: es la medida que se recomienda para estas tarjetas y JPG lo lee cualquier app. Se guarda y se borra con las demás.
- **El `index.html` se guarda un minuto en memoria:** si el sitio no contesta, sirve la última copia.
- **Pendiente para la semana 8:** cargar las reglas en Render y probar con WhatsApp de verdad, que no puede entrar a `localhost`. WhatsApp puede recordar la vista previa de un link: un precio cambiado puede tardar en verse ahí.

## Importar el stock desde un Excel (24/12/2026)

Idea de Nacho, fuera del documento de proyecto: una agencia que arranca ya tiene su stock en una planilla y no lo va a cargar a mano.

- **Sin plantilla obligatoria:** la IA (Haiku) reconoce qué es cada columna y separa los textos mezclados ("Gol Trend 1.6 2015 gris"). `.xlsx` y CSV, hasta 5 MB y 500 vehículos. Se lee la hoja visible con más filas y se avisa cuáles no.
- **Los números los lee el código, no la IA** (`app/planillas.py`): precio, costo, kilometraje, año y patente salen de la celda. Si el precio o la patente están dentro de un texto, la IA copia el pedazo y se controla que esté escrito en la fila. La moneda que no se puede saber queda por completar: un "$" del formato de Excel no cuenta.
- **No se inventa:** combustible, transmisión, color o kilómetros que no están, faltan. La carrocería sí se completa cuando el modelo tiene una sola (es propia del modelo). Dos supuestos, los dos corregibles: sin dato de origen es "compra", y sin sucursal va a la elegida al subir.
- **Borrador guardado en la base** (`importacion` e `importacion_fila`, con RLS): completar 100 autos puede llevar días. El archivo no se guarda. Los datos van en JSON porque pueden estar incompletos; las reglas se aplican al confirmar, con `VehiculoCrear`.
- **De a 15 filas por pedido,** y el frontend pide la tanda que sigue: hay progreso, ningún pedido dura minutos y, si se corta, se retoma sin volver a pagar lo ya leído.
- **Confirmar es una transacción** con la importación bloqueada: dos clics no cargan todo dos veces. Entran las filas listas y el resto espera.
- **Entran "En preparación"** salvo que se elija "Disponible": publicados sin fotos quedan mal en el catálogo.
- **Repetidos:** una patente que ya está en el stock o en otra fila no se carga. Sin patente no se puede saber: si marca, modelo, año y kilometraje coinciden, solo se avisa.
- **Vendidos y totales quedan afuera** (también si "VENDIDO" está en las observaciones), a la vista y recuperables. Un señado se carga y se avisa que falta registrar la seña.
- **Privacidad:** los valores de las columnas con título de datos personales (titular, teléfono, DNI) no se mandan a la IA, y ninguna columna sin uso se guarda. Los costos no van en el pedido que interpreta las filas. Las observaciones no se copian a la descripción, que es pública ("debe 2 patentes").
- **Solo el dueño,** porque la planilla trae costos. **Un aviso por importación,** no uno por vehículo.
- **Formulario del vehículo:** combustible, transmisión y moneda pueden arrancar vacíos. En una importación, el "nafta" por defecto pasaría por dato cierto.

## Hoja de ruta

7. **Semana 1 aligerada:** las fotos en Cloudflare R2 pasan a la semana 2 (hechas en el paso 7). La semana 1 queda en: base multi-agencia con RLS, login propio, CRUD de vehículos y endpoint de descripciones con registro de tokens.
7b. **Bloque de producto antes de producción (decidido el 8/12/2026):** al terminar la semana 5, el backend tenía la base, el stock y las funciones de IA, pero no el resto de la v1. Orden nuevo: semana 6 (MCP y Skills) → semana 7 (evals y seguridad) → **bloque de producto** → semana 8 (producción). El bloque de producto incluye frontend, panel público, señas, ventas y pagos, consignaciones, traslados y cambios de precio, notificaciones, métricas del dueño y PDF y link público de presupuestos. Así la demo final muestra un producto usable. Se corre la fecha de cierre sin saltear temas, como prevé el documento de proyecto.

## Entorno local

8. Sin Docker. PostgreSQL instalado con Homebrew y Python gestionado con `uv`.
