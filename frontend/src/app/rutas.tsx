import { Navigate, type RouteObject } from 'react-router'
import { Cargando } from '../ui/Cargando'
import { NoEncontrada, PantallaDeError } from '../paginas/Errores'
import { Catalogo } from '../paginas/publico/Catalogo'
import { FichaPublica } from '../paginas/publico/FichaPublica'
import { LayoutPublico } from '../paginas/publico/LayoutPublico'
import { PresupuestoPublico } from '../paginas/publico/PresupuestoPublico'

/** Una pantalla del panel: su código se baja (todo junto, una sola vez) al entrar. */
function panel(nombre: keyof typeof import('./paginasPanel')): Pick<RouteObject, 'lazy'> {
  return { lazy: async () => ({ Component: (await import('./paginasPanel'))[nombre] }) }
}

/**
 * Las URL públicas son las del documento: agencio.com.ar/<slug> (catálogo),
 * /<slug>/<id> (vehículo) y /p/<token> (presupuesto). Por eso el panel interno vive
 * bajo /panel y las rutas fijas (/ingresar, /registro...) son palabras que el backend no
 * deja usar como slug.
 */
export const rutas: RouteObject[] = [
  {
    errorElement: <PantallaDeError />,
    // Mientras baja el panel al abrir la app.
    hydrateFallbackElement: <Cargando />,
    children: [
      { path: '/', element: <Navigate to="/panel" replace /> },
      { path: '/ingresar', ...panel('Ingresar') },
      { path: '/registro', ...panel('Registro') },
      { path: '/cambiar-password', ...panel('CambiarPassword') },
      {
        path: '/panel',
        ...panel('RequiereSesion'),
        children: [
          {
            ...panel('LayoutPanel'),
            children: [
              { index: true, ...panel('Inicio') },
              { path: 'mas', ...panel('Mas') },
              { path: 'stock', ...panel('Stock') },
              { path: 'stock/nuevo', ...panel('NuevoVehiculo') },
              { path: 'stock/:id', ...panel('Ficha') },
              { path: 'stock/:id/editar', ...panel('EditarVehiculo') },
              { path: 'clientes', ...panel('Clientes') },
              { path: 'clientes/nuevo', ...panel('NuevoCliente') },
              { path: 'clientes/:id', ...panel('FichaCliente') },
              { path: 'clientes/:id/editar', ...panel('EditarCliente') },
              { path: 'presupuestos', ...panel('Presupuestos') },
              { path: 'presupuestos/nuevo', ...panel('NuevoPresupuesto') },
              { path: 'presupuestos/:id', ...panel('FichaPresupuesto') },
              { path: 'asistente', ...panel('Asistente') },
              { path: 'ventas', ...panel('VentasYSenas') },
              { path: 'ventas/nueva', ...panel('NuevaVenta') },
              { path: 'ventas/senas/nueva', ...panel('NuevaSena') },
              { path: 'ventas/:id', ...panel('FichaVenta') },
              { path: 'textos', ...panel('Textos') },
              { path: 'notificaciones', ...panel('Notificaciones') },
              {
                ...panel('SoloDueno'),
                children: [
                  { path: 'stock/importar', ...panel('ImportarStock') },
                  { path: 'stock/importar/:id', ...panel('RevisarImportacion') },
                  { path: 'stock/importar/:id/:filaId', ...panel('EditarFila') },
                  { path: 'agencia', ...panel('DatosAgencia') },
                  { path: 'sucursales', ...panel('Sucursales') },
                  { path: 'equipo', ...panel('Equipo') },
                  { path: 'consignaciones', ...panel('Consignaciones') },
                  { path: 'consignaciones/nueva', ...panel('NuevaConsignacion') },
                  { path: 'consignaciones/:id', ...panel('FichaConsignacion') },
                  { path: 'metricas', ...panel('Metricas') },
                ],
              },
              { path: '*', element: <NoEncontrada /> },
            ],
          },
        ],
      },
      // Panel público (paso 10).
      { path: '/p/:token', element: <PresupuestoPublico /> },
      {
        path: '/:slug',
        element: <LayoutPublico />,
        children: [
          { index: true, element: <Catalogo /> },
          { path: ':vehiculoId', element: <FichaPublica /> },
        ],
      },
      { path: '*', element: <NoEncontrada /> },
    ],
  },
]
