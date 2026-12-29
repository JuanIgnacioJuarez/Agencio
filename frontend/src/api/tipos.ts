/**
 * Los tipos de lo que manda y devuelve la API, con nombres en castellano para usar en el
 * frontend. Salen de esquema.d.ts, que se genera del OpenAPI del backend: no se editan a
 * mano. Si la API cambia: `uv run python -m scripts.exportar_openapi` en backend/ y
 * `npm run tipos` acá.
 */
import type { components } from './esquema'

type Esquemas = components['schemas']

export type Rol = Esquemas['Rol']
export type TokenSesion = Esquemas['TokenSesion']
export type Usuario = Esquemas['UsuarioSalida']
export type Agencia = Esquemas['AgenciaSalida']
export type AgenciaEditar = Esquemas['AgenciaEditar']
export type AltaAgencia = Esquemas['AltaAgencia']
export type Sucursal = Esquemas['SucursalSalida']
export type SucursalCrear = Esquemas['SucursalCrear']
export type SucursalEditar = Esquemas['SucursalEditar']
export type VendedorCrear = Esquemas['VendedorCrear']
export type VendedorEditar = Esquemas['VendedorEditar']

export type Moneda = Esquemas['Moneda']
export type EstadoVehiculo = Esquemas['EstadoVehiculo']
export type TipoVehiculo = Esquemas['TipoVehiculo']
export type Combustible = Esquemas['Combustible']
export type Transmision = Esquemas['Transmision']
export type Carroceria = Esquemas['Carroceria']
export type Color = Esquemas['Color']
export type Origen = Esquemas['Origen']
/** Lo que ve cualquiera; el costo solo llega si el usuario es el dueño. */
export type Vehiculo = Esquemas['VehiculoVendedor'] & Partial<Pick<Esquemas['VehiculoDueno'], 'costo' | 'moneda_costo'>>
export type VehiculoCrear = Esquemas['VehiculoCrear']
export type VehiculoEditar = Esquemas['VehiculoEditar']
export type Foto = Esquemas['FotoSalida']
export type CambioPrecio = Esquemas['CambioPrecioSalida']
export type Traslado = Esquemas['MovimientoSalida']
export type CargaRapida = Esquemas['CargaRapida']
export type BorradorVehiculo = Esquemas['BorradorVehiculo']

export type Cliente = Esquemas['ClienteSalida']
export type ClienteCrear = Esquemas['ClienteCrear']
export type ClienteEditar = Esquemas['ClienteEditar']
export type Presupuesto = Esquemas['PresupuestoSalida']

export type EstadoPresupuesto = Esquemas['EstadoPresupuesto']
export type PresupuestoCrear = Esquemas['PresupuestoCrear']
export type TipoPago = Esquemas['TipoPago']
export type EstadoSena = Esquemas['EstadoSena']
export type EstadoVenta = Esquemas['EstadoVenta']
export type Sena = Esquemas['SenaSalida']
export type SenaCrear = Esquemas['SenaCrear']
/** Lo que ve cualquiera; la ganancia solo llega si el usuario es el dueño. */
export type Venta = Esquemas['VentaVendedor'] & Partial<Pick<Esquemas['VentaDueno'], 'ganancia'>>
export type VentaCrear = Esquemas['VentaCrear']
export type PagoVentaLinea = Esquemas['PagoVentaLinea']
export type PagoVenta = Esquemas['PagoVentaSalida']
export type VehiculoPermuta = Esquemas['VehiculoPermuta']
export type DestinoPermuta = Esquemas['DestinoPermuta']

export type TipoAcuerdo = Esquemas['TipoAcuerdo']
export type EstadoConsignacion = Esquemas['EstadoConsignacion']
export type Consignacion = Esquemas['ConsignacionSalida']
export type ConsignacionCrear = Esquemas['ConsignacionCrear']
export type ConsignacionCambiar = Esquemas['ConsignacionCambiar']
export type CambioConsignacion = Esquemas['CambioConsignacionSalida']

export type TipoNotificacion = Esquemas['TipoNotificacion']
export type Notificacion = Esquemas['NotificacionSalida']
export type ResumenNotificaciones = Esquemas['ResumenNotificaciones']
export type Texto = Esquemas['TextoSalida']
export type TextoCrear = Esquemas['TextoCrear']
export type TextoEditar = Esquemas['TextoEditar']
export type Monto = Esquemas['Monto']
export type Metricas = Esquemas['Metricas']
export type RespuestaAsistente = Esquemas['RespuestaAsistente']
export type AccionAsistente = Esquemas['AccionSalida']

export type Importacion = Esquemas['ImportacionSalida']
export type ImportacionResumen = Esquemas['ImportacionResumen']
export type FilaImportacion = Esquemas['FilaSalida']
export type DatosFila = Esquemas['DatosFila-Output']
export type CambioDatosFila = Esquemas['DatosFila-Input']
export type AvanceImportacion = Esquemas['Avance']
export type ResultadoImportacion = Esquemas['ResultadoImportacion']

export type AgenciaPublica = Esquemas['AgenciaPublica']
export type Catalogo = Esquemas['Catalogo']
export type VehiculoEnCatalogo = Esquemas['VehiculoEnCatalogo']
export type VehiculoPublico = Esquemas['VehiculoPublico']
export type DatosVehiculoPublico = Esquemas['DatosVehiculoPublico']
export type PresupuestoPublico = Esquemas['PresupuestoPublico']
export type DetallePresupuesto = Esquemas['DetallePresupuesto']
export type ContactoAgencia = Esquemas['ContactoAgencia']
export type EstadoLink = Esquemas['EstadoLink']
export type OrdenCatalogo = Esquemas['OrdenCatalogo']
