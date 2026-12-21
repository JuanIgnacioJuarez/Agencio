import { useState } from 'react'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useCrearPresupuesto } from '../../api/presupuestos'
import type { Vehiculo } from '../../api/tipos'
import { useVehiculo } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { AreaDeTexto, Campo, Casilla, Opciones, Selector } from '../../ui/Campo'
import { leerMonto, montoParaEditar, plata } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { deCentavos, diferencia, paraCrear, TIPOS_PAGO, type DatosPresupuesto } from './datosPresupuesto'
import { ElegirCliente, ElegirVehiculo } from './Elegir'

const MONEDAS = [
  { valor: 'ARS', texto: 'Pesos' },
  { valor: 'USD', texto: 'Dólares' },
]
const VALIDEZ = [3, 7, 15, 30]

/** Se puede llegar con el vehículo o el cliente ya elegidos (?vehiculo=…&cliente=…). */
export function NuevoPresupuesto() {
  const [params] = useSearchParams()
  const [vehiculoId, setVehiculoId] = useState(params.get('vehiculo'))
  const [clienteId, setClienteId] = useState(params.get('cliente'))
  const vehiculo = useVehiculo(vehiculoId ?? '', vehiculoId !== null)

  return (
    <>
      <Link to="/panel/presupuestos" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Presupuestos
      </Link>
      <Titulo detalle="Se descarga en PDF y se manda por WhatsApp desde su ficha.">Armar presupuesto</Titulo>
      <div className="space-y-8">
        <Bloque titulo="Vehículo">
          <ElegirVehiculo id={vehiculoId} onElegir={setVehiculoId} />
        </Bloque>
        <Bloque titulo="Cliente">
          <ElegirCliente id={clienteId} onElegir={setClienteId} />
        </Bloque>
        {vehiculo.data && clienteId ? (
          // Con otro vehículo, el formulario arranca de nuevo con su precio.
          <FormPresupuesto key={vehiculo.data.id} vehiculo={vehiculo.data} clienteId={clienteId} />
        ) : (
          <p className="text-sm text-apagado">Elegí el vehículo y el cliente para seguir.</p>
        )}
      </div>
    </>
  )
}

function FormPresupuesto({ vehiculo: v, clienteId }: { vehiculo: Vehiculo; clienteId: string }) {
  const crear = useCrearPresupuesto()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors },
  } = useForm<DatosPresupuesto>({
    defaultValues: {
      precio: montoParaEditar(v.precio),
      moneda: v.moneda_precio,
      validez_dias: '7',
      detallarPagos: false,
      pagos: [{ tipo: 'contado', monto: '', moneda: v.moneda_precio, detalle: '' }],
      cotizacion_usd: '',
      observaciones: '',
    },
  })
  const pagos = useFieldArray({ control, name: 'pagos' })
  const [detallar, precio, moneda, lineas] = useWatch({ control, name: ['detallarPagos', 'precio', 'moneda', 'pagos'] })
  const senado = v.estado === 'senado'
  // Con seña, la cuenta la hace la API: la seña puede estar en otra moneda.
  const falta = detallar && !senado ? diferencia(precio, moneda, lineas) : null

  return (
    <form
      noValidate
      className="space-y-8"
      onSubmit={handleSubmit(async (datos) => {
        setProblema(null)
        try {
          const creado = await crear.mutateAsync(paraCrear(datos, v.id, clienteId))
          avisar(`Presupuesto armado`)
          navegar(`/panel/presupuestos/${creado.id}`, { replace: true })
        } catch (error) {
          setProblema(erroresEnCampos(error, setError, ['precio', 'moneda', 'validez_dias', 'cotizacion_usd', 'observaciones']))
        }
      })}
    >
      {problema && <Aviso>{problema}</Aviso>}
      {senado && (
        <Aviso tipo="info">
          Está señado: solo se le presupuesta al cliente que señó, y la seña se descuenta sola del precio.
        </Aviso>
      )}

      <Bloque titulo="Precio">
        <div className="grid gap-5 sm:grid-cols-2">
          <Campo
            etiqueta="Precio"
            inputMode="decimal"
            autoComplete="off"
            ayuda={`El de la ficha es ${plata(v.precio, v.moneda_precio)}.`}
            error={errors.precio?.message}
            {...register('precio', { validate: (t) => leerMonto(t) !== null || 'Poné el precio, solo con números' })}
          />
          <Opciones etiqueta="Moneda" opciones={MONEDAS} {...register('moneda')} />
        </div>
        <Selector etiqueta="Vale por" error={errors.validez_dias?.message} {...register('validez_dias')}>
          {VALIDEZ.map((d) => (
            <option key={d} value={d}>
              {d} días
            </option>
          ))}
        </Selector>
      </Bloque>

      <Bloque titulo="Forma de pago">
        <Casilla etiqueta="Detallar cómo paga" ayuda="Opcional. Si la detallás, tiene que sumar el precio." {...register('detallarPagos')} />
        {detallar && (
          <div className="space-y-4">
            {pagos.fields.map((campo, i) => (
              <fieldset key={campo.id} className="space-y-4 border-l-4 border-linea pl-4">
                <legend className="sr-only">Pago {i + 1}</legend>
                <div className="grid gap-4 sm:grid-cols-3">
                  <Selector etiqueta="Cómo" {...register(`pagos.${i}.tipo`)}>
                    {TIPOS_PAGO.map((t) => (
                      <option key={t.valor} value={t.valor}>
                        {t.texto}
                      </option>
                    ))}
                  </Selector>
                  <Campo
                    etiqueta="Monto"
                    inputMode="decimal"
                    autoComplete="off"
                    error={errors.pagos?.[i]?.monto?.message}
                    {...register(`pagos.${i}.monto`, { validate: (t) => !detallar || leerMonto(t) !== null || 'Poné el monto' })}
                  />
                  <Selector etiqueta="Moneda" {...register(`pagos.${i}.moneda`)}>
                    <option value="ARS">Pesos</option>
                    <option value="USD">Dólares</option>
                  </Selector>
                </div>
                <div className="flex items-end gap-3">
                  <Campo etiqueta="Detalle" className="flex-1" maxLength={300} placeholder="Ej.: 12 cuotas, Gol 2012" {...register(`pagos.${i}.detalle`)} />
                  {pagos.fields.length > 1 && (
                    <Boton variante="texto" className="px-0" aria-label={`Quitar el pago ${i + 1}`} onClick={() => pagos.remove(i)}>
                      Quitar
                    </Boton>
                  )}
                </div>
              </fieldset>
            ))}
            {pagos.fields.length < 9 && (
              <Boton variante="secundario" onClick={() => pagos.append({ tipo: 'contado', monto: '', moneda, detalle: '' })}>
                + Otro pago
              </Boton>
            )}
            {falta !== null && falta !== 0n && (
              <p className="text-sm font-bold" role="status">
                {falta > 0n ? `Faltan ${plata(deCentavos(falta), moneda)}` : `Sobran ${plata(deCentavos(-falta), moneda)}`} para llegar al precio.
              </p>
            )}
            {senado && <p className="text-sm text-apagado">La seña se suma sola a estos pagos.</p>}
          </div>
        )}
      </Bloque>

      <Bloque titulo="Cotización del dólar">
        <Campo
          etiqueta="Pesos por dólar"
          inputMode="decimal"
          autoComplete="off"
          ayuda="Solo si mezclás pesos y dólares (en el precio, la seña o los pagos). Figura en el PDF."
          error={errors.cotizacion_usd?.message}
          {...register('cotizacion_usd', { validate: (t) => !t.trim() || leerMonto(t) !== null || 'Solo con números, ej.: 1180' })}
        />
      </Bloque>

      <Bloque titulo="Observaciones">
        <AreaDeTexto etiqueta="Lo que va en el presupuesto" rows={3} maxLength={1000} placeholder="Ej.: incluye transferencia y service." {...register('observaciones')} />
      </Bloque>

      <Boton type="submit" className="w-full sm:w-auto" cargando={crear.isPending}>
        Armar presupuesto
      </Boton>
    </form>
  )
}
