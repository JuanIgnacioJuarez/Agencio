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
export type Sena = Esquemas['SenaSalida']
export type Venta = Esquemas['VentaVendedor']
export type EstadoPresupuesto = Esquemas['EstadoPresupuesto']
export type PresupuestoCrear = Esquemas['PresupuestoCrear']
export type TipoPago = Esquemas['TipoPago']
