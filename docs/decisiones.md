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
6d. **Login y panel público** (que necesitan leer antes de saber la agencia) usarán funciones `SECURITY DEFINER` acotadas, en los pasos donde se construyan. El alta de agencia no lo necesita: el backend genera el id y fija la agencia antes de insertar.

## Hoja de ruta

7. **Semana 1 aligerada:** las fotos en Cloudflare R2 pasan a la semana 2. La semana 1 queda en: base multi-agencia con RLS, login propio, CRUD de vehículos y endpoint de descripciones con registro de tokens.

## Entorno local

8. Sin Docker. PostgreSQL instalado con Homebrew y Python gestionado con `uv`.
