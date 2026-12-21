import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useParams } from 'react-router'
import { useCambiarAcuerdo, useCambiosConsignacion, useConsignacion, useLiquidar, useRetirar } from '../../api/consignaciones'
import type { Consignacion } from '../../api/tipos'
import { useVehiculo } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Campo } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { Estado } from '../../ui/Estado'
import { fecha, leerMonto, montoParaEditar, plata } from '../../ui/formato'
import { erroresEnCampos, vacioANulo } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { CamposAcuerdo } from './CamposAcuerdo'
import { estadoConsignacion, paraAcuerdo, textoAcuerdo, type DatosAcuerdo } from './datosConsignacion'

export function FichaConsignacion() {
  const { id = '' } = useParams()
  const consignacion = useConsignacion(id)

  if (consignacion.isPending) return <Cargando />
  if (consignacion.isError) return <Aviso>{consignacion.error.message}</Aviso>
  const c = consignacion.data

  return (
    <>
      <Link to="/panel/consignaciones" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Consignaciones
      </Link>
      <Titulo detalle={`Desde el ${fecha(c.fecha_inicio)}`}>{c.vehiculo_nombre}</Titulo>

      <dl className="mb-8 grid grid-cols-2 gap-x-6 gap-y-4">
        <Dato nombre="Consignante">
          <Link to={`/panel/clientes/${c.consignante_id}`} className="underline underline-offset-4">
            {c.consignante_nombre}
          </Link>
        </Dato>
        <Dato nombre="Vehículo">
          <Link to={`/panel/stock/${c.vehiculo_id}`} className="underline underline-offset-4">
            {c.vehiculo_nombre}
          </Link>
        </Dato>
        <Dato nombre="Acuerdo">{textoAcuerdo(c)}</Dato>
        <Dato nombre="Estado">
          <Estado estado={estadoConsignacion(c)} />
        </Dato>
      </dl>

      {c.estado === 'vendida' && <Liquidacion consignacion={c} />}
      {c.estado === 'vigente' && <Vigente consignacion={c} />}
      {c.estado === 'retirada' && <p className="mb-8 text-sm text-apagado">El consignante se llevó el vehículo sin venderse.</p>}
      <Cambios id={c.id} />
    </>
  )
}

function Dato({ nombre, children }: { nombre: string; children: ReactNode }) {
  return (
    <div>
      <dt className="titulo text-[0.6rem] text-apagado">{nombre}</dt>
      <dd>{children}</dd>
    </div>
  )
}

/** Vendida: lo que le corresponde al consignante lo calcula la API; el dueño confirma que se lo pagó. */
function Liquidacion({ consignacion: c }: { consignacion: Consignacion }) {
  const liquidar = useLiquidar(c.id)
  const avisar = useAvisar()
  const [cotizacion, setCotizacion] = useState('')

  if (c.liquidado && c.monto_liquidado && c.moneda_liquidacion) {
    return (
      <section className="mb-8 border-l-4 border-tinta bg-white p-4">
        <h2 className="titulo mb-1 text-xs">Liquidada</h2>
        <p>
          Le pagaste <strong>{plata(c.monto_liquidado, c.moneda_liquidacion)}</strong>
          {c.fecha_liquidacion && ` el ${fecha(c.fecha_liquidacion)}`}.
        </p>
      </section>
    )
  }

  const cotizacionLeida = leerMonto(cotizacion)
  return (
    <section className="mb-8 space-y-3 border-l-4 border-tinta bg-white p-4">
      <h2 className="titulo text-xs">A liquidar</h2>
      {liquidar.isError && <Aviso>{liquidar.error.message}</Aviso>}
      {c.a_liquidar && c.moneda_a_liquidar ? (
        <>
          <p>
            Le corresponden <strong className="text-2xl">{plata(c.a_liquidar, c.moneda_a_liquidar)}</strong>
          </p>
          <p className="text-sm text-apagado">Lo calcula Agencio con el acuerdo y la venta, descontando la permuta si se la quedó el consignante.</p>
          <Confirmar
            pregunta={`¿Le pagaste ${plata(c.a_liquidar, c.moneda_a_liquidar)} a ${c.consignante_nombre}? Queda registrado y no se puede deshacer.`}
            cargando={liquidar.isPending}
            onConfirmar={() => liquidar.mutate(null, { onSuccess: () => avisar('Consignación liquidada') })}
          >
            Liquidar
          </Confirmar>
        </>
      ) : c.falta_cotizacion ? (
        <>
          <p className="text-sm">El acuerdo y la venta están en monedas distintas y la venta no tiene cotización. Cargala para calcular la liquidación.</p>
          <Campo etiqueta="Pesos por dólar" inputMode="decimal" autoComplete="off" value={cotizacion} onChange={(e) => setCotizacion(e.target.value)} />
          {cotizacionLeida && Number(cotizacionLeida) > 0 && (
            <Confirmar
              pregunta={`¿Liquidar con USD 1 = ${plata(cotizacionLeida, 'ARS')}? Agencio calcula el monto y queda registrado.`}
              cargando={liquidar.isPending}
              onConfirmar={() => liquidar.mutate(cotizacionLeida, { onSuccess: () => avisar('Consignación liquidada') })}
            >
              Liquidar
            </Confirmar>
          )}
        </>
      ) : (
        <p className="text-sm">
          {c.liquidacion_pendiente}.{' '}
          <Link to={`/panel/stock/${c.vehiculo_id}`} className="font-bold underline underline-offset-4">
            Ver el vehículo
          </Link>
        </p>
      )}
    </section>
  )
}

/** Vigente: el acuerdo se puede cambiar (queda en el historial) o el consignante se lleva el vehículo. */
function Vigente({ consignacion: c }: { consignacion: Consignacion }) {
  const [cambiando, setCambiando] = useState(false)
  const retirar = useRetirar(c.id)
  const avisar = useAvisar()

  return (
    <section className="mb-10 space-y-3">
      {retirar.isError && <Aviso>{retirar.error.message}</Aviso>}
      {cambiando ? (
        <CambiarAcuerdo consignacion={c} onListo={() => setCambiando(false)} />
      ) : (
        <div className="flex flex-wrap gap-3">
          <Boton onClick={() => setCambiando(true)}>Cambiar el acuerdo</Boton>
          <Confirmar
            pregunta="¿El consignante se lleva el vehículo sin venderse? Sale del stock y los presupuestos vigentes se cierran. No se puede deshacer."
            cargando={retirar.isPending}
            onConfirmar={() => retirar.mutate(undefined, { onSuccess: () => avisar('Vehículo retirado') })}
          >
            Retirar sin vender
          </Confirmar>
        </div>
      )}
    </section>
  )
}

function CambiarAcuerdo({ consignacion: c, onListo }: { consignacion: Consignacion; onListo: () => void }) {
  const cambiar = useCambiarAcuerdo(c.id)
  const vehiculo = useVehiculo(c.vehiculo_id)
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<DatosAcuerdo>({
    defaultValues: { tipo_acuerdo: c.tipo_acuerdo, valor_acuerdo: montoParaEditar(c.valor_acuerdo), moneda: c.moneda ?? 'USD', fecha_inicio: '', motivo: '' },
  })
  const v = vehiculo.data

  return (
    <form
      noValidate
      className="space-y-5 border-l-4 border-tinta bg-white p-4"
      onSubmit={handleSubmit(async (d) => {
        setProblema(null)
        try {
          await cambiar.mutateAsync({ ...paraAcuerdo(d), motivo: vacioANulo(d.motivo) })
          avisar('Acuerdo cambiado')
          onListo()
        } catch (error) {
          setProblema(erroresEnCampos(error, setError, ['valor_acuerdo', 'moneda', 'motivo']))
        }
      })}
    >
      <h2 className="titulo text-xs">Acuerdo nuevo</h2>
      {problema && <Aviso>{problema}</Aviso>}
      <CamposAcuerdo register={register} control={control} errors={errors} precio={v ? { monto: v.precio, moneda: v.moneda_precio } : undefined} />
      <Campo etiqueta="Motivo (opcional)" placeholder="Ej.: bajó el precio" maxLength={300} error={errors.motivo?.message} {...register('motivo')} />
      <div className="flex gap-3">
        <Boton type="submit" cargando={cambiar.isPending}>
          Guardar
        </Boton>
        <Boton variante="texto" onClick={onListo}>
          Cancelar
        </Boton>
      </div>
    </form>
  )
}

function Cambios({ id }: { id: string }) {
  const cambios = useCambiosConsignacion(id)
  if (!cambios.data?.length) return null
  return (
    <section>
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Cambios del acuerdo</h2>
      <ul className="divide-y divide-linea text-sm">
        {cambios.data.map((x) => (
          <li key={x.id} className="py-2">
            <p>
              {textoAcuerdo({ tipo_acuerdo: x.tipo_acuerdo_anterior, valor_acuerdo: x.valor_anterior, moneda: x.moneda_anterior })} →{' '}
              <strong>{textoAcuerdo({ tipo_acuerdo: x.tipo_acuerdo_nuevo, valor_acuerdo: x.valor_nuevo, moneda: x.moneda_nueva })}</strong>
            </p>
            {x.motivo && <p>{x.motivo}</p>}
            <p className="text-apagado">
              {fecha(x.fecha)} · {x.usuario_nombre}
            </p>
          </li>
        ))}
      </ul>
    </section>
  )
}
