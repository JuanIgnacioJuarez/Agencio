import { Link, useNavigate } from 'react-router'
import { useCrearCliente } from '../../api/clientes'
import { useAvisar } from '../../ui/avisos'
import { Titulo } from '../../ui/Titulo'
import { clienteParaCrear } from './datosCliente'
import { FormCliente } from './FormCliente'

export function NuevoCliente() {
  const crear = useCrearCliente()
  const navegar = useNavigate()
  const avisar = useAvisar()
  return (
    <>
      <Link to="/panel/clientes" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Clientes
      </Link>
      <Titulo detalle="Con nombre y apellido alcanza; lo demás se completa después.">Nuevo cliente</Titulo>
      <FormCliente
        guardando={crear.isPending}
        onGuardar={async (datos) => {
          const creado = await crear.mutateAsync(clienteParaCrear(datos))
          avisar('Cliente guardado')
          navegar(`/panel/clientes/${creado.id}`, { replace: true })
        }}
      />
    </>
  )
}
