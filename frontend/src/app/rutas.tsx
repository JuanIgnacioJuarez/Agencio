import { Navigate, type RouteObject } from 'react-router'
import { CambiarPassword } from '../paginas/CambiarPassword'
import { NoEncontrada, PantallaDeError } from '../paginas/Errores'
import { Ingresar } from '../paginas/Ingresar'
import { Inicio } from '../paginas/Inicio'
import { Proximamente } from '../paginas/Proximamente'
import { LayoutPanel } from './LayoutPanel'
import { RequiereSesion } from './RequiereSesion'

/**
 * Las URL públicas son las del documento: agencio.com.ar/<slug> (catálogo),
 * /<slug>/<id> (vehículo) y /p/<token> (presupuesto). Por eso el panel interno vive
 * bajo /panel y las rutas fijas (/ingresar, /panel...) son palabras que el backend no
 * deja usar como slug.
 */
export const rutas: RouteObject[] = [
  {
    errorElement: <PantallaDeError />,
    children: [
      { path: '/', element: <Navigate to="/panel" replace /> },
      { path: '/ingresar', element: <Ingresar /> },
      { path: '/cambiar-password', element: <CambiarPassword /> },
      {
        path: '/panel',
        element: <RequiereSesion />,
        children: [
          {
            element: <LayoutPanel />,
            children: [
              { index: true, element: <Inicio /> },
              { path: 'stock', element: <Proximamente titulo="Stock" /> },
              { path: 'clientes', element: <Proximamente titulo="Clientes" /> },
              { path: 'presupuestos', element: <Proximamente titulo="Presupuestos" /> },
              { path: 'ventas', element: <Proximamente titulo="Ventas" /> },
              { path: '*', element: <NoEncontrada /> },
            ],
          },
        ],
      },
      // Panel público (paso 10).
      { path: '/p/:token', element: <Proximamente titulo="Presupuesto" /> },
      { path: '/:slug', element: <Proximamente titulo="Catálogo" /> },
      { path: '/:slug/:vehiculoId', element: <Proximamente titulo="Vehículo" /> },
      { path: '*', element: <NoEncontrada /> },
    ],
  },
]
