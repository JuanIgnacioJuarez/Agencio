/** La bandera a cuadros del PDF: tres filas de casilleros inclinados. */
export function Bandera({ className = '' }: { className?: string }) {
  const casilleros = []
  for (let fila = 0; fila < 3; fila++) {
    for (let columna = 0; columna < 7; columna++) {
      if ((fila + columna) % 2) continue
      // Cada fila se corre un poco a la izquierda: la bandera queda inclinada.
      const x = columna * 10 + (2 - fila) * 2.2
      const y = fila * 10
      casilleros.push(
        <polygon key={`${fila}-${columna}`} points={`${x + 2.2},${y} ${x + 12.2},${y} ${x + 10},${y + 10} ${x},${y + 10}`} />,
      )
    }
  }
  return (
    <svg viewBox="0 0 75 30" className={className} fill="currentColor" aria-hidden="true">
      {casilleros}
    </svg>
  )
}
