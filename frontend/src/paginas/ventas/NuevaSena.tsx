import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router'
import type { Moneda } from '../../api/tipos'
import { useCrearSena } from '../../api/ventas'
import { MONEDAS, SENABLE, useVehiculo } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { Campo, Opciones, Selector } from '../../ui/Campo'
import { leerMonto } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { ElegirCliente, ElegirVehiculo } from '../presupuestos/Elegir'

type Datos = { monto: string; moneda: Moneda; vencimiento_dias: string }
const VENCE = [3, 7, 15, 30]

/** Se llega con el vehículo o el cliente ya elegidos (?vehiculo=…&cliente=…), o se buscan. */
export function NuevaSena() {
  const [params] = useSearchParams()
  const [vehiculoId, setVehiculoId] = useState(params.get('vehiculo'))
  const [clienteId, setClienteId] = useState(params.get('cliente'))
  const vehiculo = useVehiculo(vehiculoId ?? '', vehiculoId !== null)
  const crear = useCrearSena()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Datos>({ defaultValues: { monto: '', moneda: 'ARS', vencimiento_dias: '7' } })

  return (
    <>
      <Link to="/panel/ventas?ver=senas" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Señas
      </Link>
      <Titulo detalle="Reserva el vehículo: no se le vende ni se le presupuesta a otro mientras esté vigente.">Registrar seña</Titulo>
      <form
        noValidate
        className="space-y-8"
        onSubmit={handleSubmit(async (d) => {
          setProblema(null)
          if (!vehiculoId || !clienteId) return setProblema('Elegí el vehículo y el cliente.')
          try {
            await crear.mutateAsync({
              vehiculo_id: vehiculoId,
              cliente_id: clienteId,
              monto: leerMonto(d.monto) ?? '',
              moneda: d.moneda,
              vencimiento_dias: Number(d.vencimiento_dias),
            })
            avisar('Seña registrada')
            navegar(`/panel/stock/${vehiculoId}`, { replace: true })
          } catch (error) {
            setProblema(erroresEnCampos(error, setError, ['monto', 'moneda', 'vencimiento_dias']))
          }
        })}
      >
        {problema && <Aviso>{problema}</Aviso>}
        <Bloque titulo="Vehículo">
          <ElegirVehiculo id={vehiculoId} onElegir={setVehiculoId} estados={SENABLE} />
          {vehiculo.data?.estado === 'senado' && <Aviso tipo="info">Ya está señado: cerrá esa seña antes de registrar otra.</Aviso>}
        </Bloque>
        <Bloque titulo="Cliente">
          <ElegirCliente id={clienteId} onElegir={setClienteId} />
        </Bloque>
        <Bloque titulo="Seña">
          <div className="grid gap-5 sm:grid-cols-2">
            <Campo
              etiqueta="Monto"
              inputMode="decimal"
              autoComplete="off"
              error={errors.monto?.message}
              {...register('monto', { validate: (t) => (leerMonto(t) ?? '0') !== '0' || 'Poné el monto, solo con números' })}
            />
            <Opciones etiqueta="Moneda" opciones={MONEDAS} {...register('moneda')} />
          </div>
          <Selector etiqueta="Vence en" ayuda="Pasado ese plazo, la lista la marca vencida: decidí si se devuelve o se pierde." {...register('vencimiento_dias')}>
            {VENCE.map((d) => (
              <option key={d} value={d}>
                {d} días
              </option>
            ))}
          </Selector>
        </Bloque>
        <Boton type="submit" className="w-full sm:w-auto" cargando={crear.isPending}>
          Registrar seña
        </Boton>
      </form>
    </>
  )
}
