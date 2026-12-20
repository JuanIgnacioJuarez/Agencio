import { Link, useNavigate } from 'react-router'
import { useSucursales } from '../../api/agencia'
import { useCrearVehiculo } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { useAvisar } from '../../ui/avisos'
import { Cargando } from '../../ui/Cargando'
import { Titulo } from '../../ui/Titulo'
import { paraCrear } from './datosVehiculo'
import { FormVehiculo } from './FormVehiculo'

export function NuevoVehiculo() {
  const crear = useCrearVehiculo()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const esDueno = useUsuario().data?.rol === 'dueno'
  const sucursales = useSucursales()
  // La sucursal por defecto sale de esta lista: se espera a tenerla.
  if (sucursales.isPending) return <Cargando />

  return (
    <>
      <Link to="/panel/stock" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Stock
      </Link>
      <Titulo detalle="Las fotos se suben desde la ficha, después de cargarlo.">Cargar vehículo</Titulo>
      <FormVehiculo
        guardando={crear.isPending}
        onGuardar={async (datos) => {
          const creado = await crear.mutateAsync(paraCrear(datos, esDueno))
          avisar('Vehículo cargado')
          navegar(`/panel/stock/${creado.id}`, { replace: true })
        }}
      />
    </>
  )
}
