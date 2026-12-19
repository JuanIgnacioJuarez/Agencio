import { NavLink, Outlet } from 'react-router'
import { useAgencia, useCerrarSesion, useUsuario } from '../sesion/sesion'
import { Encabezado } from '../ui/Encabezado'
import { SECCIONES } from './secciones'

function clase({ isActive }: { isActive: boolean }) {
  return isActive ? 'text-tinta' : 'text-apagado hover:text-tinta'
}

/**
 * Pensado primero para el celular (los vendedores cargan autos en la playa): las
 * secciones van abajo, al alcance del pulgar. En pantallas grandes pasan a la izquierda.
 */
export function LayoutPanel() {
  const agencia = useAgencia()
  const usuario = useUsuario()
  const salir = useCerrarSesion()

  return (
    <div className="min-h-dvh pb-20 md:pb-0">
      <header className="sticky top-0 z-10 border-b-4 border-tinta">
        <Encabezado nombre={agencia.data?.nombre ?? 'Agencio'} logoUrl={agencia.data?.logo_url} />
      </header>

      <div className="md:flex">
        <nav aria-label="Secciones" className="fixed inset-x-0 bottom-0 z-10 border-t-2 border-tinta bg-white pb-[env(safe-area-inset-bottom)] md:sticky md:top-20 md:w-56 md:self-start md:border-0 md:bg-transparent md:p-6">
          <ul className="grid grid-cols-5 md:block md:space-y-1">
            {SECCIONES.map((s) => (
              <li key={s.ruta}>
                <NavLink
                  to={s.ruta}
                  end={s.fin}
                  className={(estado) =>
                    // En el celular, cinco secciones en 375 px: sin el espaciado de los títulos.
                    `flex min-h-14 items-center justify-center text-[0.62rem] font-bold uppercase md:titulo md:min-h-10 md:justify-start md:text-xs ${clase(estado)}`
                  }
                >
                  {s.nombre}
                </NavLink>
              </li>
            ))}
          </ul>
          <div className="mt-8 hidden border-t border-linea pt-4 text-sm md:block">
            <p className="font-bold">{usuario.data?.nombre}</p>
            <p className="text-apagado">{usuario.data?.rol === 'dueno' ? 'Dueño' : 'Vendedor'}</p>
            <button type="button" onClick={salir} className="titulo mt-3 text-xs text-apagado hover:text-tinta">
              Salir
            </button>
          </div>
        </nav>

        <main className="min-w-0 flex-1 px-4 py-6 md:px-10 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
