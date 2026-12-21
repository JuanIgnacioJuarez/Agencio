import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useCrearConsignacion } from '../../api/consignaciones'
import { useVehiculo } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { Campo } from '../../ui/Campo'
import { etiqueta } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { ElegirCliente, ElegirVehiculo } from '../presupuestos/Elegir'
import { hoyIso } from '../ventas/datosVenta'
import { CamposAcuerdo } from './CamposAcuerdo'
import { paraAcuerdo, type DatosAcuerdo } from './datosConsignacion'

/** Se llega con el vehículo ya elegido (?vehiculo=…) desde su ficha o desde "Falta el acuerdo". */
export function NuevaConsignacion() {
  const [params] = useSearchParams()
  const [vehiculoId, setVehiculoId] = useState(params.get('vehiculo'))
  const [consignanteId, setConsignanteId] = useState<string | null>(null)
  const vehiculo = useVehiculo(vehiculoId ?? '', vehiculoId !== null)
  const crear = useCrearConsignacion()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<DatosAcuerdo>({ defaultValues: { tipo_acuerdo: 'porcentaje', valor_acuerdo: '', moneda: 'USD', fecha_inicio: hoyIso(), motivo: '' } })
  const v = vehiculo.data
  const noEsConsignado = v !== undefined && v.origen !== 'consignacion'

  return (
    <>
      <Link to="/panel/consignaciones" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Consignaciones
      </Link>
      <Titulo detalle="Sin plazo: se puede cambiar mientras el vehículo no se venda, y cada cambio queda registrado.">Acuerdo de consignación</Titulo>
      <form
        noValidate
        className="space-y-8"
        onSubmit={handleSubmit(async (d) => {
          setProblema(null)
          if (!vehiculoId || !consignanteId) return setProblema('Elegí el vehículo y el consignante.')
          try {
            const c = await crear.mutateAsync({ ...paraAcuerdo(d), vehiculo_id: vehiculoId, consignante_id: consignanteId, fecha_inicio: d.fecha_inicio || null })
            avisar('Acuerdo guardado')
            navegar(`/panel/consignaciones/${c.id}`, { replace: true })
          } catch (error) {
            setProblema(erroresEnCampos(error, setError, ['valor_acuerdo', 'moneda', 'fecha_inicio']))
          }
        })}
      >
        {problema && <Aviso>{problema}</Aviso>}
        <Bloque titulo="Vehículo">
          <ElegirVehiculo id={vehiculoId} onElegir={setVehiculoId} estados={['disponible', 'en_preparacion', 'senado']} filtros={{ sin_acuerdo: true }} />
          {noEsConsignado && <Aviso tipo="info">Está cargado como {etiqueta(v.origen).toLowerCase()}: para consignarlo, cambiale el origen en "Editar".</Aviso>}
        </Bloque>
        <Bloque titulo="Consignante">
          <ElegirCliente id={consignanteId} onElegir={setConsignanteId} />
        </Bloque>
        <Bloque titulo="Acuerdo">
          <CamposAcuerdo register={register} control={control} errors={errors} precio={v ? { monto: v.precio, moneda: v.moneda_precio } : undefined} />
          <Campo
            etiqueta="Desde"
            type="date"
            max={hoyIso()}
            ayuda="Cuándo dejó el vehículo. Puede ser antes de hoy."
            error={errors.fecha_inicio?.message}
            {...register('fecha_inicio')}
          />
        </Bloque>
        <Boton type="submit" className="w-full sm:w-auto" cargando={crear.isPending} disabled={noEsConsignado}>
          Guardar acuerdo
        </Boton>
      </form>
    </>
  )
}
