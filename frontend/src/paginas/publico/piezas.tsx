/** Lo que comparten la ficha del catálogo y la página del presupuesto. */
import { useState, type ReactNode } from 'react'
import { Collage } from './Collage'
import { datosDeTabla, type DatosVehiculo } from './datosPublico'
import { GaleriaPublica } from './GaleriaPublica'

export function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="titulo mb-3 border-b border-tinta pb-1 text-xs">{titulo}</h2>
      {children}
    </section>
  )
}

/** El collage y, al tocar una foto, la galería en pantalla completa. */
export function Fotos({ fotos, nombre }: { fotos: string[]; nombre: string }) {
  const [foto, setFoto] = useState<number | null>(null)
  return (
    <>
      <Collage fotos={fotos} alt={nombre} onAbrir={setFoto} />
      {fotos.length > 1 && (
        <button type="button" onClick={() => setFoto(0)} className="mt-2 min-h-11 text-sm underline underline-offset-4">
          Ver las {fotos.length} fotos
        </button>
      )}
      {foto !== null && <GaleriaPublica fotos={fotos} inicial={foto} nombre={nombre} onCerrar={() => setFoto(null)} />}
    </>
  )
}

export function TablaVehiculo({ v }: { v: DatosVehiculo }) {
  return (
    <dl className="border-t-4 border-tinta md:columns-2 md:gap-10">
      {datosDeTabla(v).map(([dato, valor]) => (
        <div key={dato} className="flex break-inside-avoid gap-4 border-b border-linea py-3">
          <dt className="w-32 shrink-0 font-bold">{dato}</dt>
          <dd className="min-w-0 break-words">{valor}</dd>
        </div>
      ))}
    </dl>
  )
}

export function DondeVerlo({ nombre, direccion }: { nombre: string; direccion: string }) {
  return (
    <Seccion titulo="Dónde verlo">
      <p className="font-bold">{nombre}</p>
      <p>{direccion}</p>
      <a
        href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(direccion)}`}
        target="_blank"
        rel="noreferrer"
        className="inline-flex min-h-11 items-center text-sm underline underline-offset-4"
      >
        Abrir en el mapa
      </a>
    </Seccion>
  )
}

/** En el celular, el precio y el botón quedan siempre a mano. */
export function BarraWhatsApp({ precio, enlace }: { precio: string; enlace: string }) {
  return (
    <div className="fixed inset-x-0 bottom-0 z-10 flex items-center gap-4 border-t-2 border-tinta bg-white px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] lg:hidden">
      <p className="shrink-0 font-bold">{precio}</p>
      <a href={enlace} target="_blank" rel="noreferrer" className="titulo flex min-h-12 flex-1 items-center justify-center bg-tinta px-3 text-xs text-white">
        WhatsApp
      </a>
    </div>
  )
}
