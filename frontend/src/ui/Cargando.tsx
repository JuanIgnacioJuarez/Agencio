export function Cargando({ texto = 'Cargando…' }: { texto?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-3 py-16 text-apagado">
      <span className="size-4 animate-spin border-2 border-tinta border-t-transparent" aria-hidden="true" />
      <span className="titulo text-xs">{texto}</span>
    </div>
  )
}
