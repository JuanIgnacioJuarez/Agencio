import { useState, type ReactNode } from 'react'
import { Link, useOutletContext, useParams } from 'react-router'
import { ErrorApi } from '../../api/cliente'
import { useVehiculoPublico } from '../../api/publico'
import type { AgenciaPublica, VehiculoPublico } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { Cargando } from '../../ui/Cargando'
import { plata } from '../../ui/formato'
import { enlaceWhatsApp } from '../../ui/whatsapp'
import { Collage } from './Collage'
import { datosDeTabla, mensajeConsulta, nombreVehiculo, resumen, useTituloPestana } from './datosPublico'
import { GaleriaPublica } from './GaleriaPublica'

export function FichaPublica() {
  const agencia = useOutletContext<AgenciaPublica>()
  const { vehiculoId = '' } = useParams()
  const vehiculo = useVehiculoPublico(agencia.slug, vehiculoId)
  useTituloPestana(vehiculo.data && `${nombreVehiculo(vehiculo.data)} · ${agencia.nombre}`)

  if (vehiculo.isPending) return <Cargando />
  if (vehiculo.isError) {
    // 422: el id del link está cortado o mal copiado.
    const noEsta = vehiculo.error instanceof ErrorApi && [404, 422].includes(vehiculo.error.status)
    if (!noEsta) return <Aviso>{vehiculo.error.message}</Aviso>
    return (
      <div className="py-16 text-center">
        <h1 className="titulo mb-3 text-xl">Este vehículo ya no está disponible</h1>
        <p className="mb-6 text-apagado">Puede que se haya vendido. Mirá los otros que tiene {agencia.nombre}.</p>
        <Link to={`/${agencia.slug}`} className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black">
          Ver el catálogo
        </Link>
      </div>
    )
  }
  return <Detalle key={vehiculo.data.id} v={vehiculo.data} slug={agencia.slug} />
}

function Detalle({ v, slug }: { v: VehiculoPublico; slug: string }) {
  const [foto, setFoto] = useState<number | null>(null)
  const nombre = nombreVehiculo(v)
  const whatsapp = enlaceWhatsApp(v.whatsapp, mensajeConsulta(v, `${window.location.origin}/${slug}/${v.id}`))
  const precio = plata(v.precio, v.moneda_precio)

  return (
    <article className={whatsapp ? 'pb-20 lg:pb-0' : ''}>
      <Link to={`/${slug}`} className="titulo mb-4 inline-block py-1 text-xs text-apagado hover:text-tinta">
        ← Catálogo
      </Link>
      <h1 className="titulo text-xl md:text-3xl">{nombre}</h1>
      <p className="mt-1 mb-4 text-apagado">{resumen(v)}</p>

      <Collage fotos={v.fotos} alt={nombre} onAbrir={setFoto} />
      {v.fotos.length > 1 && (
        <button type="button" onClick={() => setFoto(0)} className="mt-2 min-h-11 text-sm underline underline-offset-4">
          Ver las {v.fotos.length} fotos
        </button>
      )}
      {foto !== null && <GaleriaPublica fotos={v.fotos} inicial={foto} nombre={nombre} onCerrar={() => setFoto(null)} />}

      <div className="mt-6 grid gap-10 lg:grid-cols-[1fr_20rem]">
        <div className="min-w-0 space-y-10">
          <dl className="border-t-4 border-tinta md:columns-2 md:gap-10">
            {datosDeTabla(v).map(([dato, valor]) => (
              <div key={dato} className="flex break-inside-avoid gap-4 border-b border-linea py-3">
                <dt className="w-32 shrink-0 font-bold">{dato}</dt>
                <dd className="min-w-0 break-words">{valor}</dd>
              </div>
            ))}
          </dl>
          {v.descripcion && (
            <Seccion titulo="Descripción">
              <p className="max-w-prose leading-relaxed break-words whitespace-pre-line">{v.descripcion}</p>
            </Seccion>
          )}
          <Seccion titulo="Dónde verlo">
            <p className="font-bold">{v.sucursal_nombre}</p>
            <p>{v.sucursal_direccion}</p>
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(v.sucursal_direccion)}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex min-h-11 items-center text-sm underline underline-offset-4"
            >
              Abrir en el mapa
            </a>
          </Seccion>
        </div>

        {/* En el celular, el precio y el botón van en la barra fija de abajo. Sin WhatsApp no hay barra. */}
        <aside className={`order-first self-start border-t-4 border-tinta bg-white p-5 lg:sticky lg:top-6 lg:order-none ${whatsapp ? 'hidden lg:block' : ''}`}>
          <p className="titulo text-[0.65rem] text-apagado">Precio</p>
          <p className="text-3xl font-bold">{precio}</p>
          {whatsapp ? (
            <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo mt-4 flex min-h-12 items-center justify-center bg-tinta px-2 text-center text-xs text-white hover:bg-black">
              Consultar por WhatsApp
            </a>
          ) : (
            v.whatsapp && <p className="mt-3 text-sm">WhatsApp: {v.whatsapp}</p>
          )}
        </aside>
      </div>

      {whatsapp && (
        <div className="fixed inset-x-0 bottom-0 z-10 flex items-center gap-4 border-t-2 border-tinta bg-white px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] lg:hidden">
          <p className="shrink-0 font-bold">{precio}</p>
          <a href={whatsapp} target="_blank" rel="noreferrer" className="titulo flex min-h-12 flex-1 items-center justify-center bg-tinta px-3 text-xs text-white">
            WhatsApp
          </a>
        </div>
      )}
    </article>
  )
}

function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="titulo mb-3 border-b border-tinta pb-1 text-xs">{titulo}</h2>
      {children}
    </section>
  )
}
