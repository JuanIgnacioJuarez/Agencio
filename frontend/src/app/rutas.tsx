import { Navigate, type RouteObject } from 'react-router'
import { DatosAgencia } from '../paginas/agencia/DatosAgencia'
import { Equipo } from '../paginas/agencia/Equipo'
import { Sucursales } from '../paginas/agencia/Sucursales'
import { CambiarPassword } from '../paginas/CambiarPassword'
import { NoEncontrada, PantallaDeError } from '../paginas/Errores'
import { Ingresar } from '../paginas/Ingresar'
import { Inicio } from '../paginas/Inicio'
import { Asistente } from '../paginas/asistente/Asistente'
import { Metricas } from '../paginas/metricas/Metricas'
import { Notificaciones } from '../paginas/notificaciones/Notificaciones'
import { Textos } from '../paginas/textos/Textos'
import { Mas } from '../paginas/Mas'
import { Clientes } from '../paginas/clientes/Clientes'
import { EditarCliente } from '../paginas/clientes/EditarCliente'
import { FichaCliente } from '../paginas/clientes/FichaCliente'
import { NuevoCliente } from '../paginas/clientes/NuevoCliente'
import { Consignaciones } from '../paginas/consignaciones/Consignaciones'
import { FichaConsignacion } from '../paginas/consignaciones/FichaConsignacion'
import { NuevaConsignacion } from '../paginas/consignaciones/NuevaConsignacion'
import { FichaPresupuesto } from '../paginas/presupuestos/FichaPresupuesto'
import { NuevoPresupuesto } from '../paginas/presupuestos/NuevoPresupuesto'
import { Presupuestos } from '../paginas/presupuestos/Presupuestos'
import { FichaVenta } from '../paginas/ventas/FichaVenta'
import { NuevaSena } from '../paginas/ventas/NuevaSena'
import { NuevaVenta } from '../paginas/ventas/NuevaVenta'
import { VentasYSenas } from '../paginas/ventas/VentasYSenas'
import { Catalogo } from '../paginas/publico/Catalogo'
import { FichaPublica } from '../paginas/publico/FichaPublica'
import { EditarFila } from '../paginas/stock/importar/EditarFila'
import { ImportarStock } from '../paginas/stock/importar/ImportarStock'
import { RevisarImportacion } from '../paginas/stock/importar/RevisarImportacion'
import { LayoutPublico } from '../paginas/publico/LayoutPublico'
import { PresupuestoPublico } from '../paginas/publico/PresupuestoPublico'
import { Registro } from '../paginas/Registro'
import { EditarVehiculo } from '../paginas/stock/EditarVehiculo'
import { Ficha } from '../paginas/stock/Ficha'
import { NuevoVehiculo } from '../paginas/stock/NuevoVehiculo'
import { Stock } from '../paginas/stock/Stock'
import { LayoutPanel } from './LayoutPanel'
import { RequiereSesion } from './RequiereSesion'
import { SoloDueno } from './SoloDueno'

/**
 * Las URL públicas son las del documento: agencio.com.ar/<slug> (catálogo),
 * /<slug>/<id> (vehículo) y /p/<token> (presupuesto). Por eso el panel interno vive
 * bajo /panel y las rutas fijas (/ingresar, /registro...) son palabras que el backend no
 * deja usar como slug.
 */
export const rutas: RouteObject[] = [
  {
    errorElement: <PantallaDeError />,
    children: [
      { path: '/', element: <Navigate to="/panel" replace /> },
      { path: '/ingresar', element: <Ingresar /> },
      { path: '/registro', element: <Registro /> },
      { path: '/cambiar-password', element: <CambiarPassword /> },
      {
        path: '/panel',
        element: <RequiereSesion />,
        children: [
          {
            element: <LayoutPanel />,
            children: [
              { index: true, element: <Inicio /> },
              { path: 'mas', element: <Mas /> },
              { path: 'stock', element: <Stock /> },
              { path: 'stock/nuevo', element: <NuevoVehiculo /> },
              { path: 'stock/:id', element: <Ficha /> },
              { path: 'stock/:id/editar', element: <EditarVehiculo /> },
              { path: 'clientes', element: <Clientes /> },
              { path: 'clientes/nuevo', element: <NuevoCliente /> },
              { path: 'clientes/:id', element: <FichaCliente /> },
              { path: 'clientes/:id/editar', element: <EditarCliente /> },
              { path: 'presupuestos', element: <Presupuestos /> },
              { path: 'presupuestos/nuevo', element: <NuevoPresupuesto /> },
              { path: 'presupuestos/:id', element: <FichaPresupuesto /> },
              { path: 'asistente', element: <Asistente /> },
              { path: 'ventas', element: <VentasYSenas /> },
              { path: 'ventas/nueva', element: <NuevaVenta /> },
              { path: 'ventas/senas/nueva', element: <NuevaSena /> },
              { path: 'ventas/:id', element: <FichaVenta /> },
              { path: 'textos', element: <Textos /> },
              { path: 'notificaciones', element: <Notificaciones /> },
              {
                element: <SoloDueno />,
                children: [
                  { path: 'stock/importar', element: <ImportarStock /> },
                  { path: 'stock/importar/:id', element: <RevisarImportacion /> },
                  { path: 'stock/importar/:id/:filaId', element: <EditarFila /> },
                  { path: 'agencia', element: <DatosAgencia /> },
                  { path: 'sucursales', element: <Sucursales /> },
                  { path: 'equipo', element: <Equipo /> },
                  { path: 'consignaciones', element: <Consignaciones /> },
                  { path: 'consignaciones/nueva', element: <NuevaConsignacion /> },
                  { path: 'consignaciones/:id', element: <FichaConsignacion /> },
                  { path: 'metricas', element: <Metricas /> },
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
