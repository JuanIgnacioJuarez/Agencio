import { useState } from 'react'
import { useFieldArray, useForm, useWatch, type Control, type FieldErrors, type UseFormRegister } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useEquipo } from '../../api/agencia'
import { usePresupuesto } from '../../api/presupuestos'
import type { Presupuesto, Sena, Vehiculo } from '../../api/tipos'
import { useCrearVenta, useSenaVigente } from '../../api/ventas'
import { ANIO_MAXIMO, CARROCERIAS, COLORES, COMBUSTIBLES, MARCAS, MONEDAS, PRESUPUESTABLE, useVehiculo } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { Campo, Opciones, Selector } from '../../ui/Campo'
import { etiqueta, leerMonto, montoParaEditar, plata } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { deCentavos, diferencia } from '../presupuestos/datosPresupuesto'
import { ElegirCliente, ElegirVehiculo } from '../presupuestos/Elegir'
import { esEntero } from '../stock/datosVehiculo'
import { hoyIso, lineaVacia, paraCrear, TIPOS_PAGO_VENTA, type DatosVenta } from './datosVenta'

/** Se llega desde el vehículo, la seña o el presupuesto (?vehiculo=…&cliente=…&presupuesto=…). */
export function NuevaVenta() {
  const [params] = useSearchParams()
  const [vehiculoId, setVehiculoId] = useState(params.get('vehiculo'))
  const [clienteId, setClienteId] = useState(params.get('cliente'))
  const presupuestoId = params.get('presupuesto')
  const vehiculo = useVehiculo(vehiculoId ?? '', vehiculoId !== null)
  const presupuesto = usePresupuesto(presupuestoId ?? '', presupuestoId !== null)
  const senado = vehiculo.data?.estado === 'senado'
  const sena = useSenaVigente(vehiculoId ?? '', senado)
  // Un presupuesto de otro vehículo o cliente no se usa (la API también lo rechaza).
  const delPresupuesto =
    presupuesto.data && presupuesto.data.vehiculo_id === vehiculoId && presupuesto.data.cliente_id === clienteId ? presupuesto.data : null
  const listo = vehiculo.data && clienteId && (!presupuestoId || !presupuesto.isPending) && (!senado || !sena.isPending)

  return (
    <>
      <Link to="/panel/ventas" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Ventas
      </Link>
      <Titulo detalle="El vehículo pasa a vendido. Si entra una permuta, se da de alta acá mismo.">Registrar venta</Titulo>
      <div className="space-y-8">
        <Bloque titulo="Vehículo">
          <ElegirVehiculo id={vehiculoId} onElegir={setVehiculoId} estados={PRESUPUESTABLE} />
        </Bloque>
        <Bloque titulo="Cliente">
          <ElegirCliente id={clienteId} onElegir={setClienteId} />
        </Bloque>
        {listo ? (
          <FormVenta
            key={`${vehiculo.data!.id}-${clienteId}`}
            vehiculo={vehiculo.data!}
            clienteId={clienteId!}
            presupuesto={delPresupuesto}
            sena={sena.data ?? null}
          />
        ) : (
          <p className="text-sm text-apagado">Elegí el vehículo y el cliente para seguir.</p>
        )}
      </div>
    </>
  )
}

type PropsForm = { vehiculo: Vehiculo; clienteId: string; presupuesto: Presupuesto | null; sena: Sena | null }

function FormVenta({ vehiculo: v, clienteId, presupuesto, sena }: PropsForm) {
  const crear = useCrearVenta()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const usuario = useUsuario().data
  const esDueno = usuario?.rol === 'dueno'
  const equipo = useEquipo(esDueno)
  const [problema, setProblema] = useState<string | null>(null)
  const consignado = v.origen === 'consignacion'
  const senaDeOtro = v.estado === 'senado' && (sena === null || sena.cliente_id !== clienteId)
  const moneda0 = presupuesto?.moneda ?? v.moneda_precio
  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors },
  } = useForm<DatosVenta>({
    defaultValues: {
      precio_final: montoParaEditar(presupuesto?.precio ?? v.precio),
      moneda: moneda0,
      fecha: hoyIso(),
      usuario_id: usuario?.id ?? '',
      cotizacion_usd: montoParaEditar(presupuesto?.cotizacion_usd),
      pagos: [lineaVacia(moneda0)],
    },
  })
  const pagos = useFieldArray({ control, name: 'pagos' })
  const [precio, moneda, lineas] = useWatch({ control, name: ['precio_final', 'moneda', 'pagos'] })
  const conSena = sena && !senaDeOtro ? [...lineas, { monto: montoParaEditar(sena.monto), moneda: sena.moneda }] : lineas
  const falta = diferencia(precio, moneda, conSena)

  return (
    <form
      noValidate
      className="space-y-8"
      onSubmit={handleSubmit(async (datos) => {
        setProblema(null)
        try {
          const venta = await crear.mutateAsync(
            paraCrear(datos, { vehiculo_id: v.id, cliente_id: clienteId, presupuesto_id: presupuesto?.id ?? null }, esDueno),
          )
          avisar('Venta registrada')
          navegar(`/panel/ventas/${venta.id}`, { replace: true })
        } catch (error) {
          setProblema(erroresEnCampos(error, setError, ['precio_final', 'moneda', 'fecha', 'usuario_id', 'cotizacion_usd']))
        }
      })}
    >
      {problema && <Aviso>{problema}</Aviso>}
      {senaDeOtro && <Aviso>Está señado por otro cliente: solo se le vende a quien señó.</Aviso>}
      {presupuesto && (
        <Aviso tipo="info">
          Con el presupuesto N.º {String(presupuesto.numero).padStart(4, '0')}: queda aceptado, y los demás del vehículo, rechazados.
        </Aviso>
      )}

      <Bloque titulo="Precio final">
        <div className="grid gap-5 sm:grid-cols-2">
          <Campo
            etiqueta="Precio final"
            inputMode="decimal"
            autoComplete="off"
            ayuda={`El de la ficha es ${plata(v.precio, v.moneda_precio)}.`}
            error={errors.precio_final?.message}
            {...register('precio_final', { validate: (t) => leerMonto(t) !== null || 'Poné el precio, solo con números' })}
          />
          <Opciones etiqueta="Moneda" opciones={MONEDAS} {...register('moneda')} />
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <Campo
            etiqueta="Fecha"
            type="date"
            min={hoyIso(-60)}
            max={hoyIso()}
            ayuda="Hasta 60 días atrás, si la cargás después."
            error={errors.fecha?.message}
            {...register('fecha', { required: 'Poné la fecha' })}
          />
          {esDueno && equipo.data && equipo.data.filter((u) => u.activo).length > 1 && (
            <Selector etiqueta="Vendió" ayuda="Cuenta para sus métricas." {...register('usuario_id')}>
              {equipo.data
                .filter((u) => u.activo)
                .map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.nombre}
                    {u.rol === 'dueno' ? ' (dueño)' : ''}
                  </option>
                ))}
            </Selector>
          )}
        </div>
      </Bloque>

      <Bloque titulo="Cómo paga">
        {sena && !senaDeOtro && (
          <p className="border-l-4 border-tinta bg-white p-3 text-sm">
            <strong>Seña aplicada: {plata(sena.monto, sena.moneda)}.</strong> Se suma sola a los pagos de abajo.
          </p>
        )}
        {pagos.fields.map((campo, i) => (
          <LineaDePago
            key={campo.id}
            i={i}
            control={control}
            register={register}
            errors={errors}
            consignado={consignado}
            esDueno={esDueno}
            onQuitar={pagos.fields.length > 1 ? () => pagos.remove(i) : undefined}
          />
        ))}
        {pagos.fields.length < 9 && (
          <Boton variante="secundario" onClick={() => pagos.append(lineaVacia(moneda))}>
            + Otro pago
          </Boton>
        )}
        {falta !== null && falta !== 0n && (
          <p className="text-sm font-bold">
            {falta > 0n ? `Faltan ${plata(deCentavos(falta), moneda)}` : `Sobran ${plata(deCentavos(-falta), moneda)}`} para llegar al precio final.
          </p>
        )}
      </Bloque>

      <Bloque titulo="Cotización del dólar">
        <Campo
          etiqueta="Pesos por dólar"
          inputMode="decimal"
          autoComplete="off"
          ayuda="Solo si mezclás pesos y dólares (en el precio, la seña o los pagos)."
          error={errors.cotizacion_usd?.message}
          {...register('cotizacion_usd', { validate: (t) => !t.trim() || leerMonto(t) !== null || 'Solo con números, ej.: 1180' })}
        />
      </Bloque>

      <Boton type="submit" className="w-full sm:w-auto" cargando={crear.isPending} disabled={senaDeOtro}>
        Registrar venta
      </Boton>
    </form>
  )
}

type PropsLinea = {
  i: number
  control: Control<DatosVenta>
  register: UseFormRegister<DatosVenta>
  errors: FieldErrors<DatosVenta>
  consignado: boolean
  esDueno: boolean
  onQuitar?: () => void
}

function LineaDePago({ i, control, register, errors, consignado, esDueno, onQuitar }: PropsLinea) {
  const [tipo, destino] = useWatch({ control, name: [`pagos.${i}.tipo`, `pagos.${i}.destino`] })
  const esPermuta = tipo === 'permuta'
  const error = errors.pagos?.[i]
  return (
    <fieldset className="space-y-4 border-l-4 border-linea pl-4">
      <legend className="sr-only">Pago {i + 1}</legend>
      <div className="grid gap-4 sm:grid-cols-3">
        <Selector etiqueta="Cómo" {...register(`pagos.${i}.tipo`)}>
          {TIPOS_PAGO_VENTA.map((t) => (
            <option key={t.valor} value={t.valor}>
              {t.texto}
            </option>
          ))}
        </Selector>
        <Campo
          etiqueta={esPermuta ? 'Valor que se le toma' : 'Monto'}
          inputMode="decimal"
          autoComplete="off"
          error={error?.monto?.message}
          {...register(`pagos.${i}.monto`, { validate: (t) => (leerMonto(t) ?? '0') !== '0' || 'Poné el monto' })}
        />
        <Selector etiqueta="Moneda" {...register(`pagos.${i}.moneda`)}>
          <option value="ARS">Pesos</option>
          <option value="USD">Dólares</option>
        </Selector>
      </div>
      <Campo etiqueta="Detalle" maxLength={300} placeholder={esPermuta ? 'Ej.: le falta el service' : 'Ej.: 12 cuotas, banco tal'} {...register(`pagos.${i}.detalle`)} />

      {esPermuta && consignado && esDueno && (
        <Selector etiqueta="La permuta queda para" ayuda="El auto es de un consignante: la permuta puede ser de la agencia o de él." {...register(`pagos.${i}.destino`)}>
          <option value="">Decidirlo después</option>
          <option value="agencia">La agencia (entra al stock)</option>
          <option value="consignante">El consignante (no entra al stock)</option>
        </Selector>
      )}
      {esPermuta && consignado && !esDueno && (
        <p className="text-sm text-apagado">Es la venta de un consignado: para quién queda la permuta lo decide el dueño.</p>
      )}
      {esPermuta && destino !== 'consignante' && <Permuta i={i} control={control} register={register} errors={errors} />}

      {onQuitar && (
        <Boton variante="texto" className="px-0" aria-label={`Quitar el pago ${i + 1}`} onClick={onQuitar}>
          Quitar este pago
        </Boton>
      )}
    </fieldset>
  )
}

/** El vehículo que entra: lo mínimo para darlo de alta. Fotos y descripción, después desde su ficha. */
function Permuta({ i, control, register, errors }: Omit<PropsLinea, 'consignado' | 'esDueno' | 'onQuitar'>) {
  const tipoVehiculo = useWatch({ control, name: `pagos.${i}.vehiculo.tipo_vehiculo` })
  const e = errors.pagos?.[i]?.vehiculo
  return (
    <div className="space-y-5 bg-white p-4">
      <p className="titulo text-xs">El vehículo que entra</p>
      <Opciones
        etiqueta="Tipo"
        opciones={[
          { valor: 'auto', texto: 'Auto' },
          { valor: 'moto', texto: 'Moto' },
        ]}
        {...register(`pagos.${i}.vehiculo.tipo_vehiculo`)}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <Campo
          etiqueta="Marca"
          list="marcas-permuta"
          autoComplete="off"
          error={e?.marca?.message}
          {...register(`pagos.${i}.vehiculo.marca`, { validate: (t) => t.trim() !== '' || 'Poné la marca' })}
        />
        <Campo
          etiqueta="Modelo"
          autoComplete="off"
          error={e?.modelo?.message}
          {...register(`pagos.${i}.vehiculo.modelo`, { validate: (t) => t.trim() !== '' || 'Poné el modelo' })}
        />
      </div>
      <datalist id="marcas-permuta">
        {MARCAS.map((m) => (
          <option key={m} value={m} />
        ))}
      </datalist>
      <Campo etiqueta="Versión" autoComplete="off" ayuda="Opcional." {...register(`pagos.${i}.vehiculo.version`)} />
      <div className="grid grid-cols-2 gap-5">
        <Campo
          etiqueta="Año"
          inputMode="numeric"
          autoComplete="off"
          error={e?.anio?.message}
          {...register(`pagos.${i}.vehiculo.anio`, {
            validate: (t) => (esEntero(t) && Number(t) >= 1900 && Number(t) <= ANIO_MAXIMO) || 'Poné el año',
          })}
        />
        <Campo
          etiqueta="Kilómetros"
          inputMode="numeric"
          autoComplete="off"
          error={e?.kilometraje?.message}
          {...register(`pagos.${i}.vehiculo.kilometraje`, { validate: (t) => esEntero(t) || 'Solo números' })}
        />
      </div>
      <div className="grid grid-cols-2 gap-5">
        <Selector etiqueta="Combustible" {...register(`pagos.${i}.vehiculo.combustible`)}>
          {COMBUSTIBLES.map((c) => (
            <option key={c} value={c}>
              {etiqueta(c)}
            </option>
          ))}
        </Selector>
        <Selector etiqueta="Transmisión" {...register(`pagos.${i}.vehiculo.transmision`)}>
          <option value="manual">Manual</option>
          <option value="automatica">Automática</option>
        </Selector>
      </div>
      <div className="grid grid-cols-2 gap-5">
        <Selector
          etiqueta="Carrocería"
          error={e?.carroceria?.message}
          {...register(`pagos.${i}.vehiculo.carroceria`, { validate: (t) => t !== '' || 'Elegí la carrocería' })}
        >
          <option value="">Elegí…</option>
          {CARROCERIAS[tipoVehiculo].map((c) => (
            <option key={c} value={c}>
              {etiqueta(c)}
            </option>
          ))}
        </Selector>
        <Selector etiqueta="Color" {...register(`pagos.${i}.vehiculo.color`)}>
          {COLORES.map((c) => (
            <option key={c} value={c}>
              {etiqueta(c)}
            </option>
          ))}
        </Selector>
      </div>
      <Campo etiqueta="Patente" autoComplete="off" ayuda="Opcional." {...register(`pagos.${i}.vehiculo.patente`)} />
      <div className="grid gap-5 sm:grid-cols-2">
        <Campo
          etiqueta="Precio de venta"
          inputMode="decimal"
          autoComplete="off"
          ayuda="A cuánto lo vas a publicar. Su costo es el valor que se le tomó."
          error={e?.precio?.message}
          {...register(`pagos.${i}.vehiculo.precio`, { validate: (t) => leerMonto(t) !== null || 'Poné el precio' })}
        />
        <Selector etiqueta="Moneda del precio" {...register(`pagos.${i}.vehiculo.moneda_precio`)}>
          <option value="ARS">Pesos</option>
          <option value="USD">Dólares</option>
        </Selector>
      </div>
      <Opciones
        etiqueta="Entra"
        opciones={[
          { valor: 'en_preparacion', texto: 'En preparación' },
          { valor: 'disponible', texto: 'Disponible' },
        ]}
        {...register(`pagos.${i}.vehiculo.estado`)}
      />
    </div>
  )
}
