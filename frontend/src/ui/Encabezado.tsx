import { Bandera } from './Bandera'

/** La banda negra del PDF: bandera a cuadros a la izquierda y el nombre en la banda. */
export function Encabezado({ nombre, logoUrl }: { nombre: string; logoUrl?: string | null }) {
  return (
    <div className="flex h-14 items-stretch bg-white md:h-16">
      <div className="flex shrink-0 items-center pl-4 md:pl-6">
        {logoUrl ? (
          <img src={logoUrl} alt="" className="h-9 max-w-28 object-contain md:h-11" />
        ) : (
          <Bandera className="h-7 text-tinta md:h-8" />
        )}
      </div>
      <div className="ml-3 flex min-w-0 flex-1 items-center justify-end bg-tinta pl-8 pr-4 [clip-path:polygon(1.5rem_0,100%_0,100%_100%,0_100%)] md:pr-6">
        <span className="titulo truncate text-sm text-white md:text-base">{nombre}</span>
      </div>
    </div>
  )
}
