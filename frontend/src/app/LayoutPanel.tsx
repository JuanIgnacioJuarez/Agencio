import { Link, NavLink, Outlet, useLocation, ScrollRestoration } from 'react-router'
import { useAgencia, useCerrarSesion, useUsuario } from '../sesion/sesion'
import { useResumenAvisos } from '../api/notificaciones'
import { contador } from '../paginas/notificaciones/datosNotificaciones'
import { Encabezado } from '../ui/Encabezado'
import { GRUPOS, RUTA_MAS, SECCIONES, seccionesPara } from './secciones'

const ENLACE = 'flex items-center font-bold uppercase'

function color(activa: boolean) {
  return activa ? 'text-tinta' : 'text-apagado hover:text-tinta'
}

/**
 * Pensado primero para el celular (los vendedores cargan autos en la playa): las
 * secciones principales van abajo, al alcance del pulgar, y el resto en "Más". En
 * pantallas grandes van todas a la izquierda.
 */
export function LayoutPanel() {
  const agencia = useAgencia()
  const usuario = useUsuario()
  const salir = useCerrarSesion()
  const { pathname } = useLocation()
  const rol = usuario.data?.rol
  const secciones = seccionesPara(rol)
  const principales = SECCIONES.filter((s) => s.grupo === 'principal')
  // "Más" queda marcado mientras se está en una de las secciones que agrupa.
  const enMas =
    pathname === RUTA_MAS || secciones.some((s) => s.grupo !== 'principal' && pathname.startsWith(s.ruta))

  return (
    <div className="min-h-dvh pb-20 md:pb-0">
      <header className="sticky top-0 z-10 border-b-4 border-tinta">
        <Link to="/panel" aria-label="Inicio">
          <Encabezado nombre={agencia.data?.nombre ?? 'Agencio'} logoUrl={agencia.data?.logo_url} lugarALaDerecha />
        </Link>
        <ContadorAvisos />
      </header>

      <div className="md:flex">
        {/* Celular: barra de abajo. */}
        <nav aria-label="Secciones" className="fixed inset-x-0 bottom-0 z-10 border-t-2 border-tinta bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
          <ul className="grid grid-cols-5">
            {principales.map((s) => (
              <li key={s.ruta}>
                <NavLink to={s.ruta} className={({ isActive }) => `${ENLACE} min-h-14 justify-center text-[0.62rem] ${color(isActive)}`}>
                  {s.nombre}
                </NavLink>
              </li>
            ))}
            <li>
              <Link to={RUTA_MAS} aria-current={enMas ? 'page' : undefined} className={`${ENLACE} min-h-14 justify-center text-[0.62rem] ${color(enMas)}`}>
                Más
              </Link>
            </li>
          </ul>
        </nav>

        {/* Escritorio: columna de la izquierda con todo. */}
        <nav aria-label="Secciones del panel" className="sticky top-20 hidden w-60 shrink-0 self-start p-6 md:block">
          <NavLink to="/panel" end className={({ isActive }) => `${ENLACE} titulo min-h-9 text-xs ${color(isActive)}`}>
            Inicio
          </NavLink>
          {(['principal', 'operacion', 'agencia'] as const).map((grupo) => {
            const delGrupo = secciones.filter((s) => s.grupo === grupo)
            if (delGrupo.length === 0) return null
            return (
              <div key={grupo} className={grupo === 'principal' ? '' : 'mt-5'}>
                {grupo !== 'principal' && <p className="mb-1 text-[0.65rem] uppercase tracking-widest text-apagado">{GRUPOS[grupo]}</p>}
                <ul>
                  {delGrupo.map((s) => (
                    <li key={s.ruta}>
                      <NavLink to={s.ruta} className={({ isActive }) => `${ENLACE} titulo min-h-9 text-xs ${color(isActive)}`}>
                        {s.nombre}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            )
          })}
          <div className="mt-8 border-t border-linea pt-4 text-sm">
            <p className="font-bold">{usuario.data?.nombre}</p>
            <p className="text-apagado">{rol === 'dueno' ? 'Dueño' : 'Vendedor'}</p>
            <div className="mt-3 flex gap-4">
              <Link to="/cambiar-password" className="titulo text-xs text-apagado hover:text-tinta">
                Contraseña
              </Link>
              <button type="button" onClick={salir} className="titulo text-xs text-apagado hover:text-tinta">
                Salir
              </button>
            </div>
          </div>
        </nav>

        <main className="min-w-0 flex-1 px-4 py-6 md:max-w-4xl md:px-10 md:py-8">
          <Outlet />
          {/* Cada pantalla abre arriba y "atrás" vuelve a donde estaba. La revisión de un
              Excel recuerda el lugar siempre: se entra y se sale de ella fila por fila. */}
          <ScrollRestoration getKey={(l) => (l.pathname.startsWith('/panel/stock/importar/') ? l.pathname : l.key)} />
        </main>
      </div>
    </div>
  )
}

/** En la banda, siempre a mano: cuántos avisos sin leer hay, y el camino a la lista. */
function ContadorAvisos() {
  const resumen = useResumenAvisos()
  const n = resumen.data?.no_leidas ?? 0
  return (
    <Link
      to="/panel/notificaciones"
      aria-label={n > 0 ? `Notificaciones: ${n} sin leer` : 'Notificaciones'}
      className="titulo absolute inset-y-0 right-0 flex items-center gap-2 pr-4 text-[0.65rem] text-white md:pr-6"
    >
      {/* En el celular, una campanita: la palabra le quita lugar al nombre de la agencia. */}
      <svg viewBox="0 0 24 24" aria-hidden="true" className={`h-5 w-5 sm:hidden ${n > 0 ? '' : 'opacity-60'}`} fill="none" stroke="currentColor" strokeWidth="2">
        <path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4l2-2ZM10 20a2 2 0 0 0 4 0" strokeLinejoin="round" />
      </svg>
      <span className={`hidden sm:inline ${n > 0 ? '' : 'opacity-60'}`}>Avisos</span>
      {n > 0 && <span className="min-w-6 bg-white px-1.5 py-0.5 text-center text-tinta">{contador(n)}</span>}
    </Link>
  )
}
