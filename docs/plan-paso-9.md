# Paso 9: pantallas del panel interno (plan de acción)

El backend de todas estas pantallas ya existe (paso 1 a 7). El paso 9 se hace en **8 partes**. Cada parte es un commit que Nacho prueba antes, y se puede usar apenas está hecha.

## Cómo se cierra cada parte

1. Pantallas para el celular primero, con la estética del PDF (la del paso 8).
2. Tests con Vitest y Testing Library, con la API simulada. Entre ellos, lo que el vendedor **no** tiene que ver.
3. `npm test`, `npm run lint` y `npm run build` limpios. Si se tocó el backend, `pytest` y `ruff`.
4. Prueba en el navegador contra el backend real, en celular y en escritorio.
5. Decisiones en `docs/decisiones.md` y el README al día.
6. Resumen, cómo probarlo y temas para estudiar. Commit y push solo cuando Nacho lo pide.

Si a una pantalla le falta algo del backend (un filtro, un endpoint), se agrega en la misma parte, con sus tests y con las reglas de siempre.

## Antes de la primera parte: piezas comunes

- **Tipos generados del OpenAPI de FastAPI** (`openapi-typescript`), en vez de escribirlos a mano. Son más de 50 endpoints. Generados, si el backend cambia un campo, el build del frontend falla en vez de romperse en producción.
- **Formularios con `react-hook-form`:** la venta (pagos mixtos y permuta) y el vehículo (muchos campos) se vuelven inmanejables con `useState`. La validación que manda sigue siendo la del backend; sus errores 422 se muestran en cada campo.
- **Piezas de UI nuevas:**
  - lista con búsqueda y filtros;
  - ficha;
  - selector;
  - monto con moneda;
  - estado (disponible, señado…);
  - diálogo de confirmación;
  - aviso flotante de "guardado";
  - estado vacío.
- **Navegación:** en el celular, la barra de abajo con **Stock · Clientes · Presupuestos · Asistente · Más**. "Más" abre el resto: ventas y señas, consignaciones, textos, equipo, métricas y ajustes. Al vendedor no le aparece lo del dueño. En escritorio, todo en la columna de la izquierda.

## Las partes

### 9.1 Registro, agencia y equipo (hecha)
- `/registro`: alta de la agencia con la primera sucursal y el dueño. Ya entra con la sesión.
- **Ajustes** (dueño): datos de la agencia y el logo, con vista previa de cómo sale en la banda y en el PDF.
- **Sucursales** (dueño): lista, alta y edición.
- **Equipo** (dueño): vendedores con su sucursal; alta con contraseña inicial, edición y desactivar.

Va primero porque sin vendedores no se puede probar nada de lo que sigue desde el lado del vendedor.

### 9.2 Stock: lista, ficha, alta y edición (hecha)
- **Lista:**
  - foto de portada, precio, estado y sucursal;
  - búsqueda (marca, modelo, patente) y filtros por estado, sucursal y tipo;
  - pensada para buscar rápido parado en la playa.
- **Ficha:**
  - datos, fotos y precio;
  - historial de precios y de traslados;
  - el costo, solo para el dueño.
- **Alta y edición** del vehículo completo. Si un vendedor cambia el precio, se avisa que le llega una notificación al dueño.
- **Acciones:** traslado a otra sucursal; archivar y borrar definitivo (dueño).

### 9.3 Stock: fotos y carga con IA (hecha)
- **Fotos desde el celular:**
  - varias a la vez, con la cámara o la galería;
  - barra de progreso;
  - portada, orden y borrar.
- **Carga rápida:** el vendedor escribe o dicta ("Gol Trend 2015, 98 mil km, nafta, 8 millones"). La IA arma el borrador, se revisa lo que falta y recién ahí se guarda.
- **Descripción con IA:** un borrador del texto de venta que se edita antes de guardar.

### 9.4 Clientes (hecha)
- Lista con búsqueda (nombre, DNI o teléfono), alta y edición.
- Ficha del cliente con sus presupuestos, señas y compras.
- Botón de WhatsApp con su número.
- El vendedor solo ve los suyos (ya lo hace el backend).

### 9.5 Presupuestos (hecha)
- **Lista:** filtros por estado (vigente, aceptado, rechazado, vencido).
- **Armar uno:**
  - se elige el vehículo y el cliente, o se crea el cliente en el momento;
  - la seña se descuenta;
  - forma de pago opcional;
  - cotización del dólar.
- **Ficha:**
  - aceptar o rechazar;
  - **descargar el PDF**;
  - **compartir el link** por WhatsApp o copiarlo.

### 9.6 Señas y ventas (hecha)
- **Señas:**
  - se registran desde el vehículo o desde el presupuesto;
  - lista;
  - devolver o perder, con confirmación.
- **Ventas:**
  - formulario con pagos mixtos (efectivo, transferencia, financiación…), cada pago con su moneda;
  - la seña aplicada;
  - **permuta**: el vehículo que entra se da de alta ahí mismo.
- **Ficha de la venta:**
  - la ganancia, solo para el dueño;
  - anular (dueño), con confirmación;
  - destino de la permuta en la venta de un consignado (dueño).

### 9.7 Consignaciones (dueño) (hecha)
- Lista con la deuda con cada consignante.
- Alta del acuerdo: porcentaje, monto fijo o precio pactado.
- Ficha con lo que hay que liquidar, calculado por el backend, y el historial de cambios.
- Liquidar y retirar sin vender, con confirmación.

### 9.8 Asistente, textos, notificaciones, métricas e inicio (hecha)
- **Asistente:**
  - chat pensado para el celular;
  - las acciones que hizo (por ejemplo, un presupuesto creado) aparecen como link para abrirlo;
  - mientras espera la respuesta, muestra "pensando…".
- **Textos de la agencia:** financiación, garantía y horarios. Todos los buscan y los copian; solo el dueño los edita.
- **Notificaciones:**
  - contador en la banda de arriba;
  - lista;
  - marcar una o todas como leídas;
  - cada aviso lleva al vehículo.
- **Métricas** (dueño):
  - ganancia por mes, vendidos y días en stock;
  - ventas por vendedor;
  - capital invertido y deuda con consignantes;
  - todo separado por moneda, en tablas y barras simples, sin librería de gráficos.
- ~~**Uso de IA** (dueño)~~: no va. La IA viene incluida en la cuota; el gasto lo ve solo la plataforma (ver `decisiones.md`, parte 9.8).
- **Inicio:**
  - al dueño, un resumen de las métricas;
  - al vendedor, accesos rápidos (cargar un auto, armar un presupuesto) y sus avisos.

## Para decidir antes de empezar

1. **Tipos generados del OpenAPI y `react-hook-form`:** son dos dependencias nuevas. Recomendado.
2. **Navegación del celular:** Stock · Clientes · Presupuestos · Asistente · Más.
3. **El chat del asistente no se guarda entre visitas:** hoy no hay un endpoint para leer una conversación vieja. Al recargar empieza una nueva. Recomendado dejarlo así y agregar el historial más adelante.
4. **Gráficos de métricas con tablas y barras simples** de Tailwind, sin librería. Recomendado.

## Fuera del paso 9

- Animaciones y detalles visuales finos: se ven con todas las pantallas hechas.
- El panel público (paso 10).
- Lo que el documento deja para la semana 8 (cobro, emails, cron, deploy).
