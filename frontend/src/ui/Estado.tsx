import type { EstadoVehiculo } from '../api/tipos'
import { etiqueta } from './formato'

const ESTILOS: Record<EstadoVehiculo, string> = {
  disponible: 'bg-tinta text-white',
  senado: 'border-2 border-tinta text-tinta',
  en_preparacion: 'border-2 border-dashed border-apagado text-apagado',
  vendido: 'bg-linea text-tinta',
  retirado: 'bg-fondo text-apagado',
}

/** El estado del vehículo, como una etiqueta que se distingue también sin color. */
export function Estado({ estado }: { estado: EstadoVehiculo }) {
  return <span className={`titulo inline-block px-2 py-0.5 text-[0.6rem] whitespace-nowrap ${ESTILOS[estado]}`}>{etiqueta(estado)}</span>
}
