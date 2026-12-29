import type { ReactNode } from 'react'
import { Link, Outlet, ScrollRestoration, useParams } from 'react-router'
import { useAgenciaPublica } from '../../api/publico'
import { ErrorApi } from '../../api/cliente'
import type { AgenciaPublica } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { Bandera } from '../../ui/Bandera'
import { Cargando } from '../../ui/Cargando'
import { Encabezado } from '../../ui/Encabezado'
import { Titulo } from '../../ui/Titulo'
import { enlaceWhatsApp } from '../../ui/whatsapp'
import { PantallaSimple } from '../PantallaSimple'

/** Lo común del catálogo y la ficha: la banda con el nombre de la agencia, el pie y los avisos. */
export function LayoutPublico() {
  const { slug = '' } = useParams()
  const agencia = useAgenciaPublica(slug)

  if (agencia.isPending) return <Cargando />
  if (agencia.isError) {
    const noExiste = agencia.error instanceof ErrorApi && agencia.error.status === 404
    return (
      <PantallaSimple>
        <Titulo>{noExiste ? 'No encontramos esta agencia' : 'No pudimos cargar la página'}</Titulo>
        {noExiste ? <p className="text-apagado">Revisá que el link esté bien escrito.</p> : <Aviso>{agencia.error.message}</Aviso>}
      </PantallaSimple>
    )
  }
  const a = agencia.data
  return <MarcoPublico agencia={a}>{a.pausada ? <Pausada agencia={a} /> : <Outlet context={a} />}</MarcoPublico>
}

/** La banda con el nombre de la agencia (lleva al catálogo) y el pie. */
export function MarcoPublico({ agencia: a, children }: { agencia: Pick<AgenciaPublica, 'nombre' | 'slug' | 'logo_url'>; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b-4 border-tinta">
        <Link to={`/${a.slug}`} aria-label={`${a.nombre}: ver el catálogo`}>
          <Encabezado nombre={a.nombre} logoUrl={a.logo_url} />
        </Link>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 md:px-8 md:py-8">{children}</main>
      <footer className="mt-12 border-t border-linea">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-apagado md:px-8">
          <p className="font-bold text-tinta">{a.nombre}</p>
          <p className="flex items-center gap-2">
            <Bandera className="h-3" /> Hecho con Agencio
          </p>
        </div>
      </footer>
      <ScrollRestoration />
    </div>
  )
}

function Pausada({ agencia: a }: { agencia: AgenciaPublica }) {
  const whatsapp = enlaceWhatsApp(a.whatsapp)
  return (
    <div className="py-16 text-center">
      <h1 className="titulo mb-3 text-xl">Catálogo en pausa</h1>
      <p className="mb-6 text-apagado">Por ahora no se puede ver. Consultá directo con la agencia.</p>
      {whatsapp && (
        <a href={whatsapp} className="titulo inline-flex min-h-12 items-center bg-tinta px-5 text-sm text-white hover:bg-black">
          Escribir por WhatsApp
        </a>
      )}
    </div>
  )
}
