import { Link } from 'react-router'
import { seccionesPara } from '../app/secciones'
import { useAgencia, useUsuario } from '../sesion/sesion'
import { Titulo } from '../ui/Titulo'

/** Por ahora, accesos a las secciones. El resumen según el rol llega en la parte 9.8. */
export function Inicio() {
  const usuario = useUsuario()
  const agencia = useAgencia()
  const rol = usuario.data?.rol === 'dueno' ? 'Dueño' : 'Vendedor'

  return (
    <>
      <Titulo detalle={`${rol} de ${agencia.data?.nombre ?? 'la agencia'}`}>Hola, {usuario.data?.nombre}</Titulo>
      <ul className="grid gap-3 sm:grid-cols-2">
        {seccionesPara(usuario.data?.rol).map((s) => (
          <li key={s.ruta}>
            <Link to={s.ruta} className="titulo flex min-h-16 items-center justify-between border-t-4 border-tinta bg-white px-4 text-sm hover:bg-fondo">
              {s.nombre}
              <span aria-hidden="true">→</span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  )
}
