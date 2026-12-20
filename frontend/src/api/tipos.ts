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
