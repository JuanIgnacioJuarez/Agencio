import { Link, useNavigate, useParams } from 'react-router'
import { EDITABLE, useEditarVehiculo, useVehiculo } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Cargando } from '../../ui/Cargando'
import { etiqueta } from '../../ui/formato'
import { Titulo } from '../../ui/Titulo'
import { paraEditar } from './datosVehiculo'
import { FormVehiculo } from './FormVehiculo'

export function EditarVehiculo() {
  const { id = '' } = useParams()
  const vehiculo = useVehiculo(id)
  const editar = useEditarVehiculo(id)
  const navegar = useNavigate()
  const avisar = useAvisar()
  const esDueno = useUsuario().data?.rol === 'dueno'

  if (vehiculo.isPending) return <Cargando />
  if (vehiculo.isError) return <Aviso>{vehiculo.error.message}</Aviso>
  const v = vehiculo.data

  return (
    <>
      <Link to={`/panel/stock/${id}`} className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Volver a la ficha
      </Link>
      <Titulo detalle={v.version}>
        Editar {v.marca} {v.modelo}
      </Titulo>
      {EDITABLE.includes(v.estado) ? (
        <FormVehiculo
          vehiculo={v}
          guardando={editar.isPending}
          onGuardar={async (datos, cambiados) => {
            await editar.mutateAsync(paraEditar(datos, cambiados, esDueno))
            avisar('Cambios guardados')
            navegar(`/panel/stock/${id}`, { replace: true })
          }}
        />
      ) : (
        <Aviso tipo="info">Un vehículo {etiqueta(v.estado).toLowerCase()} no se edita.</Aviso>
      )}
    </>
  )
}
