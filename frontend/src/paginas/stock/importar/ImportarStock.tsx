import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useSucursales } from '../../../api/agencia'
import { useImportaciones, useSubirExcel } from '../../../api/importaciones'
import { Aviso } from '../../../ui/Aviso'
import { Boton } from '../../../ui/Boton'
import { Selector } from '../../../ui/Campo'
import { Cargando } from '../../../ui/Cargando'
import { fecha } from '../../../ui/formato'
import { Titulo } from '../../../ui/Titulo'

export function ImportarStock() {
  const sucursales = useSucursales()
  const abiertas = useImportaciones()
  const subir = useSubirExcel()
  const navegar = useNavigate()
  const [archivo, setArchivo] = useState<File | null>(null)
  const [elegida, setElegida] = useState('')
  if (sucursales.isPending) return <Cargando />
  const lista = sucursales.data ?? []
  const sucursalId = elegida || lista[0]?.id

  return (
    <>
      <Link to="/panel/stock" className="titulo mb-4 inline-block text-xs text-apagado hover:text-tinta">
        ← Stock
      </Link>
      <Titulo detalle="Subí la planilla que ya usás, con las columnas como las tengas.">Importar Excel</Titulo>

      {Boolean(abiertas.data?.length) && (
        <section className="mb-10">
          <h2 className="titulo mb-3 text-xs">Sin terminar</h2>
          <ul className="space-y-2">
            {abiertas.data!.map((i) => (
              <li key={i.id}>
                <Link to={`/panel/stock/importar/${i.id}`} className="flex items-center justify-between gap-3 border-l-4 border-tinta bg-white p-3 hover:bg-fondo">
                  <span className="min-w-0">
                    <span className="block truncate font-bold">{i.archivo}</span>
                    <span className="text-sm text-apagado">
                      {fecha(i.creado_en)} · {i.pendientes > 0 ? 'quedó a medio leer' : `${i.en_revision} en revisión`}
                    </span>
                  </span>
                  <span className="titulo shrink-0 text-xs">Seguir →</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <form
        className="space-y-6"
        onSubmit={(e) => {
          e.preventDefault()
          if (!archivo || !sucursalId) return
          subir.mutate({ archivo, sucursalId }, { onSuccess: (i) => navegar(`/panel/stock/importar/${i.id}`) })
        }}
      >
        <label className="block cursor-pointer border-2 border-dashed border-tinta bg-white p-6 text-center focus-within:outline-2 focus-within:outline-offset-2">
          <span className="titulo block text-sm">{archivo ? archivo.name : 'Elegir el archivo'}</span>
          <span className="mt-1 block text-sm text-apagado">{archivo ? 'Tocá para elegir otro' : 'Excel (.xlsx) o CSV, hasta 500 vehículos'}</span>
          <input
            type="file"
            accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            aria-label="Archivo de stock"
            className="sr-only"
            onChange={(e) => {
              setArchivo(e.target.files?.[0] ?? null)
              subir.reset()
            }}
          />
        </label>
        {lista.length > 1 && (
          <Selector etiqueta="Sucursal" ayuda="Si la planilla tiene una columna con la sucursal, se usa esa." value={sucursalId} onChange={(e) => setElegida(e.target.value)}>
            {lista.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </Selector>
        )}
        {subir.isError && <Aviso>{subir.error.message}</Aviso>}
        <Boton type="submit" className="w-full sm:w-auto" disabled={!archivo} cargando={subir.isPending}>
          Leer el archivo
        </Boton>
      </form>

      <ol className="mt-10 list-decimal space-y-1 border-t border-linea pt-5 pl-5 text-sm text-apagado">
        <li>La IA reconoce las columnas y arma cada vehículo.</li>
        <li>Vos revisás y completás lo que falte. Nada entra al stock todavía.</li>
        <li>Confirmás y se cargan todos juntos.</li>
      </ol>
      <p className="mt-3 text-sm text-apagado">Las columnas con datos de personas (titular, teléfono, DNI) no se guardan.</p>
    </>
  )
}
