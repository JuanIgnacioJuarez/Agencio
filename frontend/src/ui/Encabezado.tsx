import { Bandera } from './Bandera'

/**
 * La banda negra del PDF: bandera a cuadros a la izquierda y el nombre en la banda.
 * `lugarALaDerecha` deja espacio en la banda para algo que se pone encima (el panel pone
 * ahí el contador de avisos).
 */
export function Encabezado({ nombre, logoUrl, lugarALaDerecha = false }: { nombre: string; logoUrl?: string | null; lugarALaDerecha?: boolean }) {
  return (
    <div className="flex h-14 items-stretch bg-white md:h-16">
      <div className="flex shrink-0 items-center pl-4 md:pl-6">
        {logoUrl ? (
          <img src={logoUrl} alt="" className="h-9 max-w-28 object-contain md:h-11" />
        ) : (
          <Bandera className="h-7 text-tinta md:h-8" />
        )}
      </div>
      <div
        className={`ml-3 flex min-w-0 flex-1 items-center justify-end bg-tinta pl-8 [clip-path:polygon(1.5rem_0,100%_0,100%_100%,0_100%)] ${lugarALaDerecha ? 'pr-20 sm:pr-28 md:pr-32' : 'pr-4 md:pr-6'}`}
      >
        <span className="titulo truncate text-sm text-white md:text-base">{nombre}</span>
      </div>
    </div>
  )
}
