import type { EstadoConsignacion, EstadoPresupuesto, EstadoSena, EstadoVehiculo, EstadoVenta } from '../api/tipos'
import { etiqueta } from './formato'

type Todos = EstadoVehiculo | EstadoPresupuesto | EstadoSena | EstadoVenta | EstadoConsignacion | 'vencida' | 'a_liquidar' | 'liquidada'

const ESTILOS: Record<Todos, string> = {
  disponible: 'bg-tinta text-white',
  senado: 'border-2 border-tinta text-tinta',
  en_preparacion: 'border-2 border-dashed border-apagado text-apagado',
  vendido: 'bg-linea text-tinta',
  retirado: 'bg-fondo text-apagado',
  vigente: 'bg-tinta text-white',
  aceptado: 'border-2 border-tinta text-tinta',
  vencido: 'border-2 border-dashed border-apagado text-apagado',
  rechazado: 'bg-fondo text-apagado',
  aplicada: 'border-2 border-tinta text-tinta',
  devuelta: 'bg-fondo text-apagado',
  perdida: 'bg-fondo text-apagado',
  vencida: 'border-2 border-dashed border-error text-error',
  confirmada: 'bg-tinta text-white',
  anulada: 'bg-fondo text-apagado line-through',
  vendida: 'bg-linea text-tinta',
  retirada: 'bg-fondo text-apagado',
  a_liquidar: 'border-2 border-tinta text-tinta',
  liquidada: 'bg-linea text-tinta',
}

/** El estado de un vehículo o un presupuesto, como una etiqueta que se distingue también sin color. */
export function Estado({ estado }: { estado: Todos }) {
  return <span className={`titulo inline-block px-2 py-0.5 text-[0.6rem] whitespace-nowrap ${ESTILOS[estado]}`}>{etiqueta(estado)}</span>
}
