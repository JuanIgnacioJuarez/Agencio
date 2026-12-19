import { Navigate, Outlet, useLocation } from 'react-router'
import { useToken, useUsuario } from '../sesion/sesion'
import { Aviso } from '../ui/Aviso'
import { Boton } from '../ui/Boton'
import { Cargando } from '../ui/Cargando'

/**
 * Puerta de las pantallas del panel: sin sesión, al login (y después se vuelve acá);
 * con la contraseña inicial sin cambiar, a cambiarla.
 */
export function RequiereSesion() {
  const token = useToken()
  const ubicacion = useLocation()
  const usuario = useUsuario()

  if (!token) {
    const volver = ubicacion.pathname + ubicacion.search
    return <Navigate to={`/ingresar?volver=${encodeURIComponent(volver)}`} replace />
  }
  if (usuario.isPending) return <Cargando />
  if (usuario.isError) {
    return (
      <div className="mx-auto max-w-md space-y-4 p-6">
        <Aviso>{usuario.error.message}</Aviso>
        <Boton variante="secundario" onClick={() => usuario.refetch()}>
          Reintentar
        </Boton>
      </div>
    )
  }
  if (usuario.data.debe_cambiar_password) return <Navigate to="/cambiar-password" replace />
  return <Outlet />
}
