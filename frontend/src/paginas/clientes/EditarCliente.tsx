import { Link, useNavigate, useParams } from 'react-router'
import { useEquipo } from '../../api/agencia'
import { useCliente, useEditarCliente } from '../../api/clientes'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Cargando } from '../../ui/Cargando'
import { Titulo } from '../../ui/Titulo'
import { clienteParaEditar, nombreCompleto } from './datosCliente'
import { FormCliente } from './FormCliente'

export function EditarCliente() {
  const { id = '' } = useParams()
  const cliente = useCliente(id)
  const editar = useEditarCliente(id)
  const esDueno = useUsuario().data?.rol === 'dueno'
  const equipo = useEquipo(esDueno)
  const navegar = useNavigate()
  const avisar = useAvisar()

  if (cliente.isError) return <Aviso>{cliente.error.message}</Aviso>
  // El dueño espera al equipo para armar "Quién lo atiende" con su valor ya elegido.
  if (cliente.isPending || (esDueno && equipo.isPending)) return <Cargando />

  return (
    <>
      <Link to={`/panel/clientes/${id}`} className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Volver a la ficha
      </Link>
      <Titulo>Editar {nombreCompleto(cliente.data)}</Titulo>
      <FormCliente
        cliente={cliente.data}
        equipo={esDueno ? equipo.data : undefined}
        guardando={editar.isPending}
        onGuardar={async (datos, cambiados) => {
          await editar.mutateAsync(clienteParaEditar(datos, cambiados, esDueno))
          avisar('Cambios guardados')
          navegar(`/panel/clientes/${id}`, { replace: true })
        }}
      />
    </>
  )
}
