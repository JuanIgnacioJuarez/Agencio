/** Lo que devuelve la API. A mano y solo lo que usa el frontend: ver decisiones, paso 8. */

export type Rol = 'dueno' | 'vendedor'

export type TokenSesion = {
  access_token: string
  token_type: 'bearer'
  debe_cambiar_password: boolean
}

export type Usuario = {
  id: string
  agencia_id: string
  sucursal_id: string | null
  nombre: string
  email: string
  rol: Rol
  activo: boolean
  debe_cambiar_password: boolean
}

export type Agencia = {
  nombre: string
  slug: string
  email: string
  telefono: string | null
  whatsapp: string | null
  logo_url: string | null
}
