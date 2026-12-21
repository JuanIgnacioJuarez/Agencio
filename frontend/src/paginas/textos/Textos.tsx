import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useBorrarTexto, useCrearTexto, useEditarTexto, useTextos } from '../../api/textos'
import type { Texto } from '../../api/tipos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Buscador } from '../../ui/Buscador'
import { AreaDeTexto, Campo } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { fecha } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'

/** Los que toda agencia necesita: se ofrecen para empezar cuando no hay ninguno. */
const PARA_EMPEZAR = ['Financiación', 'Garantía', 'Horarios']

/**
 * Lo que se repite todos los días a los clientes (financiación, garantía, horarios),
 * para copiarlo y pegarlo en WhatsApp. El asistente responde con estos mismos textos.
 */
export function Textos() {
  const esDueno = useUsuario().data?.rol === 'dueno'
  const [buscar, setBuscar] = useState('')
  const textos = useTextos(buscar || undefined)
  // null: cerrado; '': uno nuevo sin título; un título: nuevo con ese título.
  const [nuevo, setNuevo] = useState<string | null>(null)
  const lista = textos.data ?? []

  return (
    <>
      <Titulo
        detalle={esDueno ? 'Los ven y los copian todos; solo vos los editás. El asistente responde con ellos.' : 'Para copiar y mandar. Los carga el dueño.'}
        accion={
          esDueno &&
          nuevo === null && (
            <Boton onClick={() => setNuevo('')} className="min-h-11 px-3 text-xs">
              + Texto
            </Boton>
          )
        }
      >
        Textos
      </Titulo>

      {nuevo !== null && <FormTexto titulo={nuevo} onListo={() => setNuevo(null)} />}

      <div className="mb-4">
        <Buscador etiqueta="Buscar en los textos" placeholder="Ej.: cuotas, garantía, sábado" onBuscar={setBuscar} />
      </div>
      {textos.isPending && <Cargando />}
      {textos.isError && <Aviso>{textos.error.message}</Aviso>}
      {textos.isSuccess && lista.length === 0 && (
        <Vacio>
          {buscar ? 'Ningún texto habla de eso.' : esDueno ? 'Todavía no cargaste textos. Empezá por los que más te preguntan:' : 'Todavía no hay textos cargados.'}
          {!buscar && esDueno && nuevo === null && (
            <span className="mt-3 flex flex-wrap justify-center gap-2">
              {PARA_EMPEZAR.map((t) => (
                <Boton key={t} variante="secundario" onClick={() => setNuevo(t)}>
                  {t}
                </Boton>
              ))}
            </span>
          )}
        </Vacio>
      )}
      <ul className="space-y-3">
        {lista.map((t) => (
          <li key={t.id}>
            <Tarjeta texto={t} editable={esDueno} />
          </li>
        ))}
      </ul>
    </>
  )
}

function Tarjeta({ texto: t, editable }: { texto: Texto; editable: boolean }) {
  const [editando, setEditando] = useState(false)
  const borrar = useBorrarTexto(t.id)
  const avisar = useAvisar()
  if (editando) return <FormTexto texto={t} onListo={() => setEditando(false)} />

  return (
    <article className="border-t-4 border-tinta bg-white p-4">
      <h2 className="titulo mb-2 text-sm">{t.titulo}</h2>
      <p className="whitespace-pre-line">{t.contenido}</p>
      <p className="mt-2 text-xs text-apagado">Actualizado el {fecha(t.actualizado_en)}</p>
      {borrar.isError && <Aviso>{borrar.error.message}</Aviso>}
      <div className="mt-3 flex flex-wrap gap-2 border-t border-linea pt-3">
        <Boton
          variante="secundario"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(t.contenido)
              avisar('Texto copiado')
            } catch {
              avisar('No se pudo copiar: mantené apretado el texto para copiarlo')
            }
          }}
        >
          Copiar
        </Boton>
        {editable && (
          <>
            <Boton variante="secundario" onClick={() => setEditando(true)}>
              Editar
            </Boton>
            <Confirmar
              pregunta={`¿Borrar "${t.titulo}"? El asistente deja de usarlo.`}
              cargando={borrar.isPending}
              onConfirmar={() => borrar.mutate(undefined, { onSuccess: () => avisar('Texto borrado') })}
            >
              Borrar
            </Confirmar>
          </>
        )}
      </div>
    </article>
  )
}

type Datos = { titulo: string; contenido: string }

/** Alta (sin `texto`) o edición. */
function FormTexto({ texto, titulo = '', onListo }: { texto?: Texto; titulo?: string; onListo: () => void }) {
  const crear = useCrearTexto()
  const editar = useEditarTexto(texto?.id ?? '')
  const guardar = texto ? editar : crear
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Datos>({ defaultValues: { titulo: texto?.titulo ?? titulo, contenido: texto?.contenido ?? '' } })

  return (
    <form
      noValidate
      className="mb-6 space-y-5 border-l-4 border-tinta bg-white p-4"
      onSubmit={handleSubmit(async (d) => {
        setProblema(null)
        try {
          await guardar.mutateAsync({ titulo: d.titulo.trim(), contenido: d.contenido.trim() })
          avisar(texto ? 'Texto guardado' : 'Texto creado')
          onListo()
        } catch (error) {
          setProblema(erroresEnCampos(error, setError, ['titulo', 'contenido']))
        }
      })}
    >
      {problema && <Aviso>{problema}</Aviso>}
      <Campo
        etiqueta="Título"
        maxLength={80}
        autoFocus={!texto}
        error={errors.titulo?.message}
        {...register('titulo', { validate: (t) => t.trim() !== '' || 'Poné un título' })}
      />
      <AreaDeTexto
        etiqueta="Texto"
        rows={8}
        maxLength={3000}
        ayuda="Como se lo mandarías a un cliente. Corto y claro: el asistente lo usa tal cual."
        error={errors.contenido?.message}
        {...register('contenido', { validate: (t) => t.trim() !== '' || 'Escribí el texto' })}
      />
      <div className="flex gap-3">
        <Boton type="submit" cargando={guardar.isPending}>
          Guardar
        </Boton>
        <Boton variante="texto" onClick={onListo}>
          Cancelar
        </Boton>
      </div>
    </form>
  )
}
