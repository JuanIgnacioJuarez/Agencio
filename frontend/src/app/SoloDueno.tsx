import { Outlet } from 'react-router'
import { useUsuario } from '../sesion/sesion'
import { Titulo } from '../ui/Titulo'

/**
 * Pantallas del dueño. Es solo para no mostrarle al vendedor una pantalla que no puede
 * usar: el que niega los datos es el backend (403).
 */
export function SoloDueno() {
  const usuario = useUsuario()
  if (usuario.data?.rol === 'dueno') return <Outlet />
  return (
    <>
      <Titulo>Solo para el dueño</Titulo>
      <p className="text-apagado">Esta sección la maneja el dueño de la agencia.</p>
    </>
  )
}
