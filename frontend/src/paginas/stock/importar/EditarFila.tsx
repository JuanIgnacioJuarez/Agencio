import { Link, useNavigate, useParams } from 'react-router'
import { useSucursales } from '../../../api/agencia'
import { useCambiarFilas, useImportacion } from '../../../api/importaciones'
import { Aviso } from '../../../ui/Aviso'
import { useAvisar } from '../../../ui/avisos'
import { Cargando } from '../../../ui/Cargando'
import { Titulo } from '../../../ui/Titulo'
import { paraCrear, type Datos } from '../datosVehiculo'
import { FormVehiculo } from '../FormVehiculo'
import { nombreFila, paraFormulario } from './datosImportacion'

/** Corregir una fila con el mismo formulario del alta. Lo que falta aparece marcado. */
export function EditarFila() {
  const { id = '', filaId = '' } = useParams()
  const importacion = useImportacion(id)
  const cambiar = useCambiarFilas(id)
  const sucursales = useSucursales()
  const navegar = useNavigate()
  const avisar = useAvisar()

  if (importacion.isPending || sucursales.isPending) return <Cargando />
  if (importacion.isError) return <Aviso>{importacion.error.message}</Aviso>
  const fila = importacion.data.filas.find((f) => f.id === filaId)
  const volver = `/panel/stock/importar/${id}`

  return (
    <>
      <Link to={volver} className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Volver a la revisión
      </Link>
      {!fila?.datos || fila.estado !== 'en_revision' ? (
        <Aviso tipo="info">Esta fila ya no se puede editar.</Aviso>
      ) : (
        <>
          <Titulo detalle={`Fila ${fila.numero} de ${importacion.data.archivo}`}>{nombreFila(fila)}</Titulo>
          <p className="mb-8 border-l-4 border-linea bg-white p-3 text-sm break-words text-apagado">
            En la planilla: {fila.original.map((c) => (c.titulo ? `${c.titulo}: ${c.valor}` : c.valor)).join(' | ')}
          </p>
          <FormVehiculo
            deImportacion
            inicial={paraFormulario(fila.datos, importacion.data.sucursal_id)}
            faltantes={fila.faltan as (keyof Datos)[]}
            textoFaltante="Completalo: no está en la planilla"
            guardando={cambiar.isPending}
            onGuardar={async (datos) => {
              const { descripcion: _, ...cambios } = paraCrear(datos, true)
              await cambiar.mutateAsync({ ids: [fila.id], datos: cambios })
              avisar('Cambios guardados')
              navegar(volver, { replace: true })
            }}
          />
        </>
      )}
    </>
  )
}
