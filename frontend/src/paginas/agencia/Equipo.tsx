import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useCrearVendedor, useEditarVendedor, useEquipo, useSucursales } from '../../api/agencia'
import type { Sucursal, Usuario } from '../../api/tipos'
import { Aviso } from '../../ui/Aviso'
import { useAvisar } from '../../ui/avisos'
import { Boton } from '../../ui/Boton'
import { Campo, Selector } from '../../ui/Campo'
import { Cargando } from '../../ui/Cargando'
import { Confirmar } from '../../ui/Confirmar'
import { EMAIL, erroresEnCampos } from '../../ui/formulario'
import { passwordInicial } from '../../sesion/password'
import { Titulo } from '../../ui/Titulo'
import { Vacio } from '../../ui/Vacio'

export function Equipo() {
  const equipo = useEquipo()
  const sucursales = useSucursales()
  const [abierto, setAbierto] = useState<string | null>(null)

  if (equipo.isError) return <Aviso>{equipo.error.message}</Aviso>
  if (sucursales.isError) return <Aviso>{sucursales.error.message}</Aviso>
  if (!equipo.data || !sucursales.data) return <Cargando />

  const nombreSucursal = new Map(sucursales.data.map((s) => [s.id, s.nombre]))
  const vendedores = equipo.data.filter((u) => u.rol === 'vendedor')
  // Activos primero; dentro de cada grupo, por nombre.
  vendedores.sort((a, b) => Number(b.activo) - Number(a.activo) || a.nombre.localeCompare(b.nombre))

  return (
    <>
      <Titulo detalle="Los vendedores ven el stock y sus clientes, pero nunca costos ni ganancias.">Equipo</Titulo>
      {vendedores.length === 0 && abierto !== 'nuevo' && <Vacio>Todavía no sumaste vendedores.</Vacio>}
      <ul className="space-y-3">
        {vendedores.map((v) => (
          <li key={v.id} className={`border-t-4 bg-white p-4 ${v.activo ? 'border-tinta' : 'border-linea text-apagado'}`}>
            {abierto === v.id ? (
              <EditarVendedor vendedor={v} sucursales={sucursales.data} onListo={() => setAbierto(null)} />
            ) : (
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <p className="titulo text-sm">{v.nombre}</p>
                  <p className="truncate text-sm">{v.email}</p>
                  <p className="text-sm text-apagado">
                    {(v.sucursal_id && nombreSucursal.get(v.sucursal_id)) ?? 'Sin sucursal'}
                    {!v.activo && ' · Desactivado'}
                    {v.activo && v.debe_cambiar_password && ' · Todavía no entró'}
                  </p>
                </div>
                <Boton variante="texto" className="min-h-0 px-0" onClick={() => setAbierto(v.id)} aria-label={`Editar ${v.nombre}`}>
                  Editar
                </Boton>
              </div>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-6">
        {abierto === 'nuevo' ? (
          <div className="border-t-4 border-tinta bg-white p-4">
            <NuevoVendedor sucursales={sucursales.data} onListo={() => setAbierto(null)} />
          </div>
        ) : (
          <Boton variante="secundario" className="w-full sm:w-auto" onClick={() => setAbierto('nuevo')}>
            Sumar vendedor
          </Boton>
        )}
      </div>
    </>
  )
}

type DatosNuevo = { nombre: string; email: string; sucursal_id: string; password_inicial: string }
const CAMPOS_NUEVO = ['nombre', 'email', 'sucursal_id', 'password_inicial'] as const

function NuevoVendedor({ sucursales, onListo }: { sucursales: Sucursal[]; onListo: () => void }) {
  const crear = useCrearVendedor()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  // Después de crearlo se muestra la contraseña una vez, para pasársela al vendedor.
  const [creado, setCreado] = useState<{ nombre: string; email: string; password: string } | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    setValue,
    formState: { errors },
  } = useForm<DatosNuevo>({
    defaultValues: { sucursal_id: sucursales.length === 1 ? sucursales[0].id : '', password_inicial: passwordInicial() },
  })

  if (creado) {
    return (
      <div className="space-y-4">
        <p className="titulo text-xs">Listo: {creado.nombre} ya está en el equipo</p>
        <p className="text-sm">
          Pasale estos datos. La primera vez que entre va a tener que elegir su propia contraseña.
        </p>
        <dl className="space-y-2 bg-fondo p-3 text-sm">
          <div>
            <dt className="text-apagado">Email</dt>
            <dd className="font-bold">{creado.email}</dd>
          </div>
          <div>
            <dt className="text-apagado">Contraseña inicial</dt>
            <dd className="font-mono text-base font-bold">{creado.password}</dd>
          </div>
        </dl>
        <Boton onClick={onListo}>Listo</Boton>
      </div>
    )
  }

  return (
    <form
      noValidate
      className="space-y-5"
      onSubmit={handleSubmit((datos) => {
        setProblema(null)
        const cuerpo = { ...datos, nombre: datos.nombre.trim(), email: datos.email.trim() }
        crear.mutate(cuerpo, {
          onSuccess: (vendedor) => {
            avisar('Vendedor creado')
            setCreado({ nombre: vendedor.nombre, email: vendedor.email, password: cuerpo.password_inicial })
          },
          onError: (error) => setProblema(erroresEnCampos(error, setError, CAMPOS_NUEVO)),
        })
      })}
    >
      <p className="titulo text-xs">Sumar vendedor</p>
      {problema && <Aviso>{problema}</Aviso>}
      <Campo
        etiqueta="Nombre"
        autoComplete="off"
        {...register('nombre', { required: 'Poné el nombre', minLength: { value: 2, message: 'Al menos 2 letras' } })}
        error={errors.nombre?.message}
      />
      <Campo
        etiqueta="Email"
        type="email"
        inputMode="email"
        autoComplete="off"
        ayuda="Con este email entra a Agencio."
        {...register('email', { required: 'Poné el email', pattern: { value: EMAIL, message: 'Ese email no parece válido' } })}
        error={errors.email?.message}
      />
      <Selector etiqueta="Sucursal" {...register('sucursal_id', { required: 'Elegí la sucursal' })} error={errors.sucursal_id?.message}>
        <option value="">Elegí una</option>
        {sucursales.map((s) => (
          <option key={s.id} value={s.id}>
            {s.nombre}
          </option>
        ))}
      </Selector>
      <div className="flex items-end gap-3">
        <Campo
          className="flex-1"
          etiqueta="Contraseña inicial"
          autoComplete="off"
          spellCheck={false}
          {...register('password_inicial', {
            required: 'Poné una contraseña inicial',
            minLength: { value: 8, message: 'Al menos 8 caracteres' },
          })}
          error={errors.password_inicial?.message}
        />
        <Boton variante="texto" className="px-0" onClick={() => setValue('password_inicial', passwordInicial())}>
          Otra
        </Boton>
      </div>
      <div className="flex gap-3">
        <Boton type="submit" cargando={crear.isPending}>
          Sumar
        </Boton>
        <Boton variante="texto" onClick={onListo}>
          Cancelar
        </Boton>
      </div>
    </form>
  )
}

type DatosEdicion = { nombre: string; sucursal_id: string }

function EditarVendedor({ vendedor, sucursales, onListo }: { vendedor: Usuario; sucursales: Sucursal[]; onListo: () => void }) {
  const editar = useEditarVendedor()
  const avisar = useAvisar()
  const [problema, setProblema] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<DatosEdicion>({ defaultValues: { nombre: vendedor.nombre, sucursal_id: vendedor.sucursal_id ?? '' } })

  function cambiarActivo(activo: boolean) {
    setProblema(null)
    editar.mutate(
      { id: vendedor.id, datos: { activo } },
      {
        onSuccess: () => {
          avisar(activo ? 'Vendedor reactivado' : 'Vendedor desactivado')
          onListo()
        },
        onError: (error) => setProblema(error.message),
      },
    )
  }

  return (
    <div className="space-y-6">
      <form
        noValidate
        className="space-y-5"
        onSubmit={handleSubmit((datos) => {
          setProblema(null)
          editar.mutate(
            { id: vendedor.id, datos: { nombre: datos.nombre.trim(), sucursal_id: datos.sucursal_id } },
            {
              onSuccess: () => {
                avisar('Vendedor guardado')
                onListo()
              },
              onError: (error) => setProblema(erroresEnCampos(error, setError, ['nombre', 'sucursal_id'])),
            },
          )
        })}
      >
        <p className="titulo text-xs">Editar a {vendedor.nombre}</p>
        {problema && <Aviso>{problema}</Aviso>}
        <Campo
          etiqueta="Nombre"
          {...register('nombre', { required: 'Poné el nombre', minLength: { value: 2, message: 'Al menos 2 letras' } })}
          error={errors.nombre?.message}
        />
        <Selector etiqueta="Sucursal" {...register('sucursal_id', { required: 'Elegí la sucursal' })} error={errors.sucursal_id?.message}>
          <option value="">Elegí una</option>
          {sucursales.map((s) => (
            <option key={s.id} value={s.id}>
              {s.nombre}
            </option>
          ))}
        </Selector>
        <div className="flex gap-3">
          <Boton type="submit" cargando={editar.isPending}>
            Guardar
          </Boton>
          <Boton variante="texto" onClick={onListo}>
            Cancelar
          </Boton>
        </div>
      </form>
      <div className="border-t border-linea pt-4">
        {vendedor.activo ? (
          <Confirmar
            pregunta={`${vendedor.nombre} no va a poder entrar más. Sus clientes, presupuestos y ventas quedan.`}
            onConfirmar={() => cambiarActivo(false)}
          >
            Desactivar
          </Confirmar>
        ) : (
          <Boton variante="secundario" onClick={() => cambiarActivo(true)}>
            Reactivar
          </Boton>
        )}
      </div>
    </div>
  )
}
