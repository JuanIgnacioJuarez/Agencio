import { Link } from 'react-router'
import { GRUPOS, seccionesPara } from '../app/secciones'
import { useCerrarSesion, useUsuario } from '../sesion/sesion'
import { Boton } from '../ui/Boton'
import { Titulo } from '../ui/Titulo'

const FILA = 'titulo flex min-h-14 items-center justify-between border-b border-linea px-1 text-sm'

/** En el celular: lo que no entra en la barra de abajo, y la cuenta. */
export function Mas() {
  const usuario = useUsuario()
  const salir = useCerrarSesion()
  const secciones = seccionesPara(usuario.data?.rol)

  return (
    <>
      <Titulo>Más</Titulo>
      {(['operacion', 'agencia'] as const).map((grupo) => {
        const delGrupo = secciones.filter((s) => s.grupo === grupo)
        if (delGrupo.length === 0) return null
        return (
          <section key={grupo} className="mb-8">
            <h2 className="mb-1 text-xs uppercase tracking-widest text-apagado">{GRUPOS[grupo]}</h2>
            <ul>
              {delGrupo.map((s) => (
                <li key={s.ruta}>
                  <Link to={s.ruta} className={FILA}>
                    {s.nombre}
                    <span aria-hidden="true">→</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
      <section>
        <h2 className="mb-1 text-xs uppercase tracking-widest text-apagado">Tu cuenta</h2>
        <p className="py-3 text-sm">
          <span className="font-bold">{usuario.data?.nombre}</span>
          <span className="text-apagado"> · {usuario.data?.email}</span>
        </p>
        <Link to="/cambiar-password" className={FILA}>
          Cambiar contraseña
          <span aria-hidden="true">→</span>
        </Link>
        <Boton variante="secundario" className="mt-6 w-full" onClick={salir}>
          Salir
        </Boton>
      </section>
    </>
  )
}
