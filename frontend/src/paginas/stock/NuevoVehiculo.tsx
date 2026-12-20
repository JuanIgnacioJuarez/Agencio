import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useSucursales } from '../../api/agencia'
import type { CargaRapida as Resultado } from '../../api/tipos'
import { useCargaRapida, useCrearVehiculo } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { AreaDeTexto } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Titulo } from '../../ui/Titulo'
import { desdeBorrador, NOMBRES_CAMPOS, paraCrear, valoresIniciales, type Datos } from './datosVehiculo'
import { FormVehiculo } from './FormVehiculo'

export function NuevoVehiculo() {
  const crear = useCrearVehiculo()
  const navegar = useNavigate()
  const avisar = useAvisar()
  const usuario = useUsuario().data
  const esDueno = usuario?.rol === 'dueno'
  const sucursales = useSucursales()
  const [carga, setCarga] = useState<{ resultado: Resultado; datos: Datos; vez: number } | null>(null)
  // La sucursal por defecto sale de esta lista: se espera a tenerla.
  if (sucursales.isPending) return <Cargando />
  const base = valoresIniciales(undefined, usuario?.sucursal_id ?? sucursales.data?.[0]?.id ?? '')

  return (
    <>
      <Link to="/panel/stock" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Stock
      </Link>
      <Titulo detalle="Las fotos se suben desde la ficha, después de cargarlo.">Cargar vehículo</Titulo>
      <CargaRapidaIA
        resultado={carga?.resultado}
        onBorrador={(resultado) =>
          setCarga((anterior) => ({ resultado, datos: desdeBorrador(resultado.vehiculo, base), vez: (anterior?.vez ?? 0) + 1 }))
        }
      />
      <FormVehiculo
        // Cada borrador nuevo vuelve a armar el formulario con sus valores.
        key={carga?.vez ?? 0}
        inicial={carga?.datos}
        faltantes={(carga?.resultado.faltantes ?? []) as (keyof Datos)[]}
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

function CargaRapidaIA({ resultado, onBorrador }: { resultado?: Resultado; onBorrador: (r: Resultado) => void }) {
  const cargaRapida = useCargaRapida()
  const [texto, setTexto] = useState('')
  const faltan = resultado?.faltantes.map((c) => NOMBRES_CAMPOS[c] ?? c) ?? []

  return (
    <section className="mb-10 border-l-4 border-tinta bg-white p-4">
      <h2 className="titulo mb-1 text-xs">Carga rápida con IA</h2>
      <p className="mb-4 text-sm text-apagado">
        Escribilo como te salga, o dictalo con el micrófono del teclado. La IA completa el formulario de abajo y vos lo revisás antes de guardar.
      </p>
      <AreaDeTexto
        etiqueta="El vehículo, en tus palabras"
        rows={3}
        maxLength={1000}
        placeholder="Ej.: Gol Trend 2015 gris, 98 mil km, nafta, manual, 8.500.000 pesos, toma permuta"
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
      />
      {cargaRapida.isError && (
        <div className="mt-3">
          <Aviso>{cargaRapida.error.message}</Aviso>
        </div>
      )}
      <Boton
        variante="secundario"
        className="mt-4 w-full sm:w-auto"
        disabled={texto.trim().length < 3}
        cargando={cargaRapida.isPending}
        onClick={() => cargaRapida.mutate(texto.trim(), { onSuccess: onBorrador })}
      >
        Completar el formulario
      </Boton>
      {resultado && (
        <div className="mt-4 space-y-2 text-sm" role="status">
          <p className="font-bold">
            {faltan.length ? `Listo. Falta completar: ${faltan.join(', ')}.` : 'Listo. Revisá los datos y guardalo.'}
          </p>
          {resultado.advertencias.map((a) => (
            <p key={a} className="text-error">
              {a}
            </p>
          ))}
          {resultado.otros_datos.length > 0 && (
            <p className="text-apagado">
              También dijiste: {resultado.otros_datos.join(' · ')}. Sirve para la descripción.
            </p>
          )}
        </div>
      )}
    </section>
  )
}
