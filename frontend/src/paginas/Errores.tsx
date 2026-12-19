import { isRouteErrorResponse, Link, useRouteError } from 'react-router'
import { Titulo } from '../ui/Titulo'
import { PantallaSimple } from './PantallaSimple'

export function NoEncontrada() {
  return (
    <PantallaSimple>
      <Titulo>Página no encontrada</Titulo>
      <p className="mb-6 text-apagado">El link está mal o la página ya no existe.</p>
      <Link to="/panel" className="titulo text-sm underline underline-offset-4">
        Ir al inicio
      </Link>
    </PantallaSimple>
  )
}

/** Un error de programación en una pantalla: en vez de una página en blanco, esto. */
export function PantallaDeError() {
  const error = useRouteError()
  if (isRouteErrorResponse(error) && error.status === 404) return <NoEncontrada />
  console.error(error)
  return (
    <PantallaSimple>
      <Titulo>Algo salió mal</Titulo>
      <p className="mb-6 text-apagado">Recargá la página. Si vuelve a pasar, avisanos.</p>
      <button type="button" onClick={() => window.location.reload()} className="titulo text-sm underline underline-offset-4">
        Recargar
      </button>
    </PantallaSimple>
  )
}
