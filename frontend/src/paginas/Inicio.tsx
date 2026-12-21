import { Link } from 'react-router'
import { useMetricas } from '../api/metricas'
import { useAvisos } from '../api/notificaciones'
import { useAgencia, useUsuario } from '../sesion/sesion'
import { Aviso } from '../ui/Aviso'
import { Titulo } from '../ui/Titulo'
import { Cifra } from './metricas/Metricas'
import { montos, PERIODOS } from './metricas/datosMetricas'
import { FilaAviso } from './notificaciones/Notificaciones'

const MOSTRAR_AVISOS = 3
const ESTE_MES = PERIODOS.find((p) => p.valor === 'mes')!

/** Al dueño, cómo va el mes; al vendedor, lo que hace todos los días. A los dos, sus avisos. */
export function Inicio() {
  const usuario = useUsuario()
  const agencia = useAgencia()
  const esDueno = usuario.data?.rol === 'dueno'

  return (
    <>
      <Titulo detalle={`${esDueno ? 'Dueño' : 'Vendedor'} de ${agencia.data?.nombre ?? 'la agencia'}`}>Hola, {usuario.data?.nombre}</Titulo>
      {esDueno && <ResumenDelMes />}
      <Accesos esDueno={esDueno} />
      <UltimosAvisos />
    </>
  )
}

function ResumenDelMes() {
  const metricas = useMetricas(ESTE_MES.fechas())
  if (metricas.isError) return <Aviso>{metricas.error.message}</Aviso>
  const m = metricas.data
  return (
    <section className="mb-8">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="titulo text-xs">Este mes</h2>
        <Link to="/panel/metricas" className="titulo text-xs underline underline-offset-4">
          Ver métricas →
        </Link>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Cifra nombre="Vendidos">{m ? m.vendidos : '…'}</Cifra>
        <Cifra nombre="Ganancia">{m ? montos(m.ganancia) : '…'}</Cifra>
        <Cifra nombre="En stock">{m ? m.stock.vehiculos : '…'}</Cifra>
        <Cifra nombre="Deuda con consignantes">{m ? montos(m.deuda_consignantes.total) : '…'}</Cifra>
      </div>
    </section>
  )
}

const ACCESO = 'titulo flex min-h-16 items-center justify-between border-t-4 border-tinta bg-white px-4 text-sm hover:bg-fondo'

function Accesos({ esDueno }: { esDueno: boolean }) {
  const accesos = [
    { ruta: '/panel/stock/nuevo', texto: 'Cargar un vehículo' },
    { ruta: '/panel/presupuestos/nuevo', texto: 'Armar un presupuesto' },
    { ruta: '/panel/asistente', texto: 'Preguntarle al asistente' },
    esDueno ? { ruta: '/panel/consignaciones', texto: 'Consignaciones' } : { ruta: '/panel/textos', texto: 'Textos para copiar' },
  ]
  return (
    <ul className="mb-8 grid gap-3 sm:grid-cols-2">
      {accesos.map((a) => (
        <li key={a.ruta}>
          <Link to={a.ruta} className={ACCESO}>
            {a.texto}
            <span aria-hidden="true">→</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

function UltimosAvisos() {
  const avisos = useAvisos(true)
  const lista = (avisos.data?.pages[0] ?? []).slice(0, MOSTRAR_AVISOS)
  if (lista.length === 0) return null
  return (
    <section>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="titulo text-xs">Avisos sin leer</h2>
        <Link to="/panel/notificaciones" className="titulo text-xs underline underline-offset-4">
          Ver todos →
        </Link>
      </div>
      <ul className="space-y-2">
        {lista.map((n) => (
          <li key={n.id}>
            <FilaAviso aviso={n} />
          </li>
        ))}
      </ul>
    </section>
  )
}
