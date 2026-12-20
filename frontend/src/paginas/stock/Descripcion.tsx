import { useState } from 'react'
import type { Vehiculo } from '../../api/tipos'
import { useEditarVehiculo, useGenerarDescripcion } from '../../api/vehiculos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { AreaDeTexto } from '../../ui/Campo'
import { vacioANulo } from '../../ui/formulario'

/**
 * El texto de venta del catálogo. La IA escribe un borrador con los datos del vehículo;
 * no se publica solo: se lee, se corrige y recién ahí se guarda.
 */
export function Descripcion({ vehiculo: v, editable }: { vehiculo: Vehiculo; editable: boolean }) {
  const generar = useGenerarDescripcion(v.id)
  const guardar = useEditarVehiculo(v.id)
  const avisar = useAvisar()
  // null: se muestra la guardada. Un texto: se está editando (a mano o el borrador de la IA).
  const [borrador, setBorrador] = useState<string | null>(null)

  if (!editable && !v.descripcion) return null

  function pedirALaIA() {
    generar.mutate(undefined, { onSuccess: (r) => setBorrador(r.descripcion) })
  }

  return (
    <section className="mb-8">
      <h2 className="titulo mb-2 border-b border-tinta pb-1 text-xs">Descripción</h2>
      {generar.isError && <Aviso>{generar.error.message}</Aviso>}
      {guardar.isError && <Aviso>{guardar.error.message}</Aviso>}

      {borrador === null ? (
        <>
          {v.descripcion ? (
            <p className="whitespace-pre-line">{v.descripcion}</p>
          ) : (
            <p className="text-apagado">Sin descripción. Es el texto que acompaña las fotos en el catálogo.</p>
          )}
          {editable && (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <Boton variante="secundario" cargando={generar.isPending} onClick={pedirALaIA}>
                {v.descripcion ? 'Reescribir con IA' : 'Escribir con IA'}
              </Boton>
              {v.descripcion && (
                <Boton variante="texto" onClick={() => setBorrador(v.descripcion ?? '')}>
                  Editar
                </Boton>
              )}
            </div>
          )}
          {generar.isPending && <p className="mt-2 text-sm text-apagado">Escribiendo con los datos del vehículo… tarda unos segundos.</p>}
        </>
      ) : (
        <div className="space-y-3">
          <AreaDeTexto
            etiqueta="Revisalo antes de guardar"
            rows={8}
            maxLength={5000}
            value={borrador}
            onChange={(e) => setBorrador(e.target.value)}
          />
          <div className="flex flex-wrap gap-3">
            <Boton
              cargando={guardar.isPending}
              onClick={() =>
                guardar.mutate(
                  { descripcion: vacioANulo(borrador) },
                  {
                    onSuccess: () => {
                      setBorrador(null)
                      avisar('Descripción guardada')
                    },
                  },
                )
              }
            >
              Guardar
            </Boton>
            <Boton variante="secundario" cargando={generar.isPending} onClick={pedirALaIA}>
              Otra versión
            </Boton>
            <Boton variante="texto" onClick={() => setBorrador(null)}>
              Descartar
            </Boton>
          </div>
        </div>
      )}
    </section>
  )
}
