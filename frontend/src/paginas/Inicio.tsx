import { Link } from 'react-router'
import { SECCIONES } from '../app/secciones'
import { useAgencia, useCerrarSesion, useUsuario } from '../sesion/sesion'
import { Boton } from '../ui/Boton'
import { Titulo } from '../ui/Titulo'

export function Inicio() {
  const usuario = useUsuario()
  const agencia = useAgencia()
  const salir = useCerrarSesion()
  const rol = usuario.data?.rol === 'dueno' ? 'Dueño' : 'Vendedor'

  return (
    <>
      <Titulo detalle={`${rol} de ${agencia.data?.nombre ?? 'la agencia'}`}>
        Hola, {usuario.data?.nombre}
      </Titulo>
      <ul className="grid gap-3 sm:grid-cols-2">
        {SECCIONES.slice(1).map((s) => (
          <li key={s.ruta}>
            <Link
              to={s.ruta}
              className="titulo flex min-h-16 items-center justify-between border-t-4 border-tinta bg-white px-4 text-sm hover:bg-fondo"
            >
              {s.nombre}
              <span aria-hidden="true">→</span>
            </Link>
          </li>
        ))}
      </ul>
      <Boton variante="secundario" className="mt-10 w-full md:hidden" onClick={salir}>
        Salir
      </Boton>
    </>
  )
}
