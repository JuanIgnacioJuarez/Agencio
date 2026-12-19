import { Titulo } from '../ui/Titulo'

/** Lugar reservado para las pantallas que llegan en los pasos 9 y 10. */
export function Proximamente({ titulo }: { titulo: string }) {
  return (
    <>
      <Titulo>{titulo}</Titulo>
      <p className="text-apagado">Esta pantalla todavía no está hecha.</p>
    </>
  )
}
