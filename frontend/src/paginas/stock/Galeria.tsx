import { useRef, useState, type ComponentProps } from 'react'
import { ErrorApi } from '../../api/cliente'
import type { Foto } from '../../api/tipos'
import { MAX_FOTOS, useBorrarFoto, useFotos, useOrdenFotos, usePortada, useRecargarFotos, useSubirFoto } from '../../api/vehiculos'
import { achicarFoto } from '../../ui/achicarFoto'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Bandera } from '../../ui/Bandera'
import { FotoVehiculo } from '../../ui/FotoVehiculo'
import { Boton } from '../../ui/Boton'

type Subida = { hechas: number; total: number }

/**
 * Las fotos del vehículo. Se ven en una tira que se desliza con el dedo; si el vehículo
 * se puede editar, se suben (varias a la vez, con la cámara o la galería) y se ordenan.
 */
export function Galeria({ id, editable }: { id: string; editable: boolean }) {
  const fotos = useFotos(id)
  const subir = useSubirFoto(id)
  const recargar = useRecargarFotos(id)
  const avisar = useAvisar()
  const archivo = useRef<HTMLInputElement>(null)
  const [subida, setSubida] = useState<Subida | null>(null)
  const [problemas, setProblemas] = useState<string[]>([])
  const [ordenando, setOrdenando] = useState(false)
  const lista = fotos.data ?? []
  const lugar = MAX_FOTOS - lista.length

  async function subirTodas(elegidas: File[]) {
    const errores: string[] = []
    const aSubir = elegidas.slice(0, lugar)
    if (elegidas.length > lugar) {
      errores.push(`Un vehículo tiene hasta ${MAX_FOTOS} fotos: ${elegidas.length - lugar} no se subieron.`)
    }
    setProblemas([])
    setSubida({ hechas: 0, total: aSubir.length })
    let subidas = 0
    // De a una: en datos móviles, varias en paralelo se pisan y fallan todas juntas.
    for (const [i, original] of aSubir.entries()) {
      try {
        await subir.mutateAsync(await achicarFoto(original))
        subidas += 1
      } catch (error) {
        errores.push(`${original.name}: ${error instanceof ErrorApi ? error.message : 'no se pudo subir'}`)
      }
      setSubida({ hechas: i + 1, total: aSubir.length })
    }
    setSubida(null)
    setProblemas(errores)
    recargar()
    if (subidas > 0) avisar(subidas === 1 ? 'Foto subida' : `${subidas} fotos subidas`)
  }

  return (
    <section aria-label="Fotos" className="mb-6">
      {lista.length === 0 ? (
        <div className="flex aspect-[16/9] max-h-64 w-full items-center justify-center bg-white">
          <div className="text-center text-apagado">
            <Bandera className="mx-auto mb-2 h-6 text-linea" />
            <p className="text-sm">{fotos.isPending ? 'Cargando fotos…' : 'Sin fotos'}</p>
          </div>
        </div>
      ) : ordenando ? (
        <Ordenar id={id} fotos={lista} />
      ) : (
        <div className="-mx-4 flex snap-x snap-mandatory gap-2 overflow-x-auto px-4 md:mx-0 md:px-0">
          {lista.map((f, i) => (
            <FotoVehiculo
              key={f.id}
              url={f.url}
              tamano="tarjeta"
              alt={f.es_portada ? 'Foto de portada' : `Foto ${i + 1}`}
              loading={i === 0 ? 'eager' : 'lazy'}
              className="aspect-[4/3] w-[85%] shrink-0 snap-center bg-white object-cover sm:w-96"
            />
          ))}
        </div>
      )}

      {subida && (
        <div className="mt-3" role="status">
          <p className="mb-1 text-sm">
            Subiendo {Math.min(subida.hechas + 1, subida.total)} de {subida.total}…
          </p>
          <div className="h-2 bg-linea">
            <div className="h-full bg-tinta transition-[width]" style={{ width: `${(subida.hechas / subida.total) * 100}%` }} />
          </div>
        </div>
      )}
      {problemas.length > 0 && (
        <div className="mt-3">
          <Aviso>
            <ul className="space-y-1">
              {problemas.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </Aviso>
        </div>
      )}

      {editable && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <input
            ref={archivo}
            type="file"
            accept="image/*"
            multiple
            className="hidden"
            aria-label="Elegir fotos"
            onChange={(e) => {
              const elegidas = Array.from(e.target.files ?? [])
              e.target.value = ''
              if (elegidas.length) void subirTodas(elegidas)
            }}
          />
          {lugar > 0 && !ordenando && (
            <Boton variante="secundario" cargando={subida !== null} onClick={() => archivo.current?.click()}>
              {lista.length ? 'Agregar fotos' : 'Subir fotos'}
            </Boton>
          )}
          {lista.length > 0 && !subida && (
            <Boton variante="texto" onClick={() => setOrdenando(!ordenando)}>
              {ordenando ? 'Listo' : 'Ordenar o borrar'}
            </Boton>
          )}
          <span className="text-xs text-apagado">
            {lista.length} de {MAX_FOTOS}
          </span>
        </div>
      )}
    </section>
  )
}

/**
 * Ordenar con flechas, no arrastrando: en el celular arrastrar se confunde con deslizar
 * la página, y las flechas también sirven con teclado y lector de pantalla.
 */
function Ordenar({ id, fotos }: { id: string; fotos: Foto[] }) {
  const orden = useOrdenFotos(id)
  const portada = usePortada(id)
  const borrar = useBorrarFoto(id)
  const [aBorrar, setABorrar] = useState<string | null>(null)
  const error = orden.error ?? portada.error ?? borrar.error
  const ocupado = orden.isPending || portada.isPending || borrar.isPending

  function mover(desde: number, hasta: number) {
    const ids = fotos.map((f) => f.id)
    const [movida] = ids.splice(desde, 1)
    ids.splice(hasta, 0, movida)
    orden.mutate(ids)
  }

  return (
    <div className="space-y-3">
      <p className="text-sm text-apagado">La portada es la que se ve en la lista del stock y en el catálogo.</p>
      {error && <Aviso>{error.message}</Aviso>}
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {fotos.map((f, i) => (
          <li key={f.id} className={`bg-white p-2 ${f.es_portada ? 'outline-4 outline-tinta' : ''}`}>
            <FotoVehiculo url={f.url} tamano="tarjeta" alt={`Foto ${i + 1}`} className="aspect-[4/3] w-full object-cover" />
            {f.es_portada && <p className="titulo mt-1 text-[0.6rem]">Portada</p>}
            {aBorrar === f.id ? (
              <div className="mt-2 space-y-2">
                <p className="text-xs">¿Borrar esta foto?</p>
                <div className="flex gap-2">
                  <Boton className="min-h-9 flex-1 px-2 text-xs" onClick={() => borrar.mutate(f.id, { onSettled: () => setABorrar(null) })}>
                    Sí
                  </Boton>
                  <Boton variante="texto" className="min-h-9 px-2 text-xs" onClick={() => setABorrar(null)}>
                    No
                  </Boton>
                </div>
              </div>
            ) : (
              <div className="mt-2 flex flex-wrap gap-1">
                <BotonChico etiqueta={`Mover la foto ${i + 1} antes`} disabled={ocupado || i === 0} onClick={() => mover(i, i - 1)}>
                  ←
                </BotonChico>
                <BotonChico etiqueta={`Mover la foto ${i + 1} después`} disabled={ocupado || i === fotos.length - 1} onClick={() => mover(i, i + 1)}>
                  →
                </BotonChico>
                {!f.es_portada && (
                  <BotonChico etiqueta={`Usar la foto ${i + 1} de portada`} disabled={ocupado} onClick={() => portada.mutate(f.id)}>
                    Portada
                  </BotonChico>
                )}
                <BotonChico etiqueta={`Borrar la foto ${i + 1}`} disabled={ocupado} onClick={() => setABorrar(f.id)}>
                  Borrar
                </BotonChico>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

function BotonChico({
  etiqueta,
  children,
  ...resto
}: { etiqueta: string; children: string } & Omit<ComponentProps<'button'>, 'children'>) {
  return (
    <button
      type="button"
      aria-label={etiqueta}
      title={etiqueta}
      {...resto}
      className="titulo min-h-9 min-w-9 border-2 border-tinta px-2 text-[0.6rem] disabled:border-linea disabled:text-linea"
    >
      {children}
    </button>
  )
}
