import { useEffect, useState } from 'react'
import { useForm, useWatch, type FieldNamesMarkedBoolean } from 'react-hook-form'
import { useSucursales } from '../../api/agencia'
import type { TipoVehiculo, Vehiculo } from '../../api/tipos'
import { ANIO_MAXIMO, CARROCERIAS, COLORES, COMBUSTIBLES, MARCAS, MONEDAS } from '../../api/vehiculos'
import { useUsuario } from '../../sesion/sesion'
import { Aviso } from '../../ui/Aviso'
import { Bloque } from '../../ui/Bloque'
import { Boton } from '../../ui/Boton'
import { AreaDeTexto, Campo, Casilla, Opciones, Selector } from '../../ui/Campo'
import { etiqueta, leerMonto } from '../../ui/formato'
import { erroresEnCampos } from '../../ui/formulario'
import { entero, esEntero, valoresIniciales, type Datos } from './datosVehiculo'

type Props = {
  vehiculo?: Vehiculo
  /** Valores para arrancar (los de la carga rápida); si no, los del vehículo o vacíos. */
  inicial?: Datos
  /** Campos que la carga rápida no pudo completar: se marcan apenas se muestra. */
  faltantes?: (keyof Datos)[]
  /** Qué decir en un campo faltante. */
  textoFaltante?: string
  /** Una fila de una importación: sin descripción (se escribe después) y con otro botón. */
  deImportacion?: boolean
  guardando: boolean
  onGuardar: (datos: Datos, cambiados: Partial<FieldNamesMarkedBoolean<Datos>>) => Promise<unknown>
}

export function FormVehiculo({ vehiculo, inicial, faltantes = [], textoFaltante = 'Completalo: no estaba en el texto', deImportacion = false, guardando, onGuardar }: Props) {
  const usuario = useUsuario().data
  const sucursales = useSucursales().data ?? []
  const esDueno = usuario?.rol === 'dueno'
  const edicion = vehiculo !== undefined
  const [problema, setProblema] = useState<string | null>(null)
  // Lo que falta después de la carga rápida se marca en rojo desde el principio. Se arma
  // una sola vez: si cambiara en cada render, react-hook-form los volvería a poner y no
  // se irían al completarlos.
  const [marcados] = useState(() =>
    Object.fromEntries(faltantes.map((c) => [c, { type: 'faltante', message: textoFaltante }])),
  )
  const {
    register,
    handleSubmit,
    setError,
    setValue,
    getValues,
    subscribe,
    clearErrors,
    control,
    formState: { errors, dirtyFields, isDirty },
  } = useForm<Datos>({
    defaultValues: inicial ?? valoresIniciales(vehiculo, usuario?.sucursal_id ?? sucursales[0]?.id ?? ''),
    errors: marcados,
  })
  const [tipo, origen] = useWatch({ control, name: ['tipo_vehiculo', 'origen'] })
  // Un campo marcado (le faltaba algo, o la API lo rechazó) deja de estarlo al tocarlo.
  useEffect(() => {
    return subscribe({
      formState: { values: true },
      callback: ({ name }) => {
        if (name) clearErrors(name as keyof Datos)
      },
    })
  }, [subscribe, clearErrors])
  const carrocerias: readonly string[] = CARROCERIAS[tipo]

  return (
    <form
      noValidate
      className="space-y-10"
      onSubmit={handleSubmit(async (datos) => {
        setProblema(null)
        try {
          await onGuardar(datos, dirtyFields)
        } catch (error) {
          setProblema(erroresEnCampos(error, setError, Object.keys(datos) as (keyof Datos)[]))
        }
      })}
    >
      {problema && <Aviso>{problema}</Aviso>}

      <Bloque titulo="El vehículo">
        <Opciones
          etiqueta="Tipo"
          opciones={[
            { valor: 'auto', texto: 'Auto' },
            { valor: 'moto', texto: 'Moto' },
          ]}
          {...register('tipo_vehiculo', {
            onChange: (e) => {
              // Si la carrocería elegida no es de este tipo, hay que elegir otra.
              const nuevas: readonly string[] = CARROCERIAS[e.target.value as TipoVehiculo]
              if (!nuevas.includes(getValues('carroceria'))) setValue('carroceria', '')
            },
          })}
        />
        <div className="grid gap-5 sm:grid-cols-2">
          <Campo
            etiqueta="Marca"
            list="marcas"
            autoComplete="off"
            {...register('marca', { required: 'Poné la marca' })}
            error={errors.marca?.message}
          />
          <datalist id="marcas">
            {MARCAS.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
          <Campo etiqueta="Modelo" autoComplete="off" {...register('modelo', { required: 'Poné el modelo' })} error={errors.modelo?.message} />
        </div>
        <Campo etiqueta="Versión (opcional)" placeholder="Ej.: Highline 1.6 MSI" autoComplete="off" {...register('version')} error={errors.version?.message} />
        <div className="grid grid-cols-2 gap-5">
          <Campo
            etiqueta="Año"
            inputMode="numeric"
            {...register('anio', {
              required: 'Poné el año',
              validate: (a) => (/^\d{4}$/.test(a) && Number(a) >= 1900 && Number(a) <= ANIO_MAXIMO) || `Un año entre 1900 y ${ANIO_MAXIMO}`,
            })}
            error={errors.anio?.message}
          />
          <Campo
            etiqueta="Kilómetros"
            inputMode="numeric"
            {...register('kilometraje', { required: 'Poné los kilómetros', validate: (k) => esEntero(k) || 'Solo números' })}
            error={errors.kilometraje?.message}
          />
        </div>
        <div className="grid grid-cols-2 gap-5">
          <Selector etiqueta="Carrocería" {...register('carroceria', { required: 'Elegí la carrocería' })} error={errors.carroceria?.message}>
            <option value="">Elegí</option>
            {carrocerias.map((c) => (
              <option key={c} value={c}>
                {etiqueta(c)}
              </option>
            ))}
          </Selector>
          <Campo
            etiqueta="Cilindrada (cc)"
            inputMode="numeric"
            ayuda={tipo === 'moto' ? undefined : 'Opcional en autos.'}
            {...register('cilindrada', {
              validate: (c) => {
                if (!c.trim()) return tipo !== 'moto' || 'En las motos es obligatoria'
                return (esEntero(c) && entero(c) > 0 && entero(c) <= 10000) || 'Un número de cc, hasta 10.000'
              },
            })}
            error={errors.cilindrada?.message}
          />
        </div>
        <div className="grid grid-cols-2 gap-5">
          {/* "Elegí" no aparece en la lista: es para cuando el dato falta y no hay que suponerlo. */}
          <Selector etiqueta="Combustible" {...register('combustible', { required: 'Elegí el combustible' })} error={errors.combustible?.message}>
            <option value="" hidden>
              Elegí
            </option>
            {COMBUSTIBLES.map((c) => (
              <option key={c} value={c}>
                {etiqueta(c)}
              </option>
            ))}
          </Selector>
          <Selector etiqueta="Transmisión" {...register('transmision', { required: 'Elegí la transmisión' })} error={errors.transmision?.message}>
            <option value="" hidden>
              Elegí
            </option>
            <option value="manual">Manual</option>
            <option value="automatica">Automática</option>
          </Selector>
        </div>
        <div className="grid grid-cols-2 gap-5">
          <Selector etiqueta="Color" {...register('color', { required: 'Elegí el color' })} error={errors.color?.message}>
            <option value="">Elegí</option>
            {COLORES.map((c) => (
              <option key={c} value={c}>
                {etiqueta(c)}
              </option>
            ))}
          </Selector>
          <Campo etiqueta="Detalle del color" placeholder="Ej.: gris plata" {...register('color_detalle')} error={errors.color_detalle?.message} />
        </div>
        <Campo
          etiqueta="Patente (opcional)"
          autoCapitalize="characters"
          autoComplete="off"
          ayuda="No sale en el catálogo público."
          {...register('patente', { maxLength: { value: 10, message: 'Hasta 10 caracteres' } })}
          error={errors.patente?.message}
        />
      </Bloque>

      <Bloque titulo="Precio">
        <Opciones etiqueta="Moneda" opciones={MONEDAS} {...register('moneda_precio', { required: 'Elegí la moneda' })} error={errors.moneda_precio?.message} />
        <Campo
          etiqueta="Precio de venta"
          inputMode="decimal"
          placeholder="Ej.: 18.500"
          {...register('precio', { required: 'Poné el precio', validate: (p) => leerMonto(p) !== null || 'Ese precio no es un número' })}
          ayuda={edicion && !esDueno ? 'Si lo cambiás, le llega un aviso al dueño.' : undefined}
          error={errors.precio?.message}
        />
        <Casilla etiqueta="Toma permuta" ayuda="Acepta otro vehículo como parte de pago." {...register('recibe_permuta')} />
      </Bloque>

      <Bloque titulo="Origen y ubicación">
        <Selector etiqueta="Origen" {...register('origen')}>
          <option value="compra">Compra</option>
          <option value="permuta">Permuta</option>
          <option value="consignacion">Consignación</option>
        </Selector>
        {!edicion && sucursales.length > 1 && (
          <Selector etiqueta="Sucursal" {...register('sucursal_id', { required: 'Elegí la sucursal' })} error={errors.sucursal_id?.message}>
            {sucursales.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </Selector>
        )}
        {edicion && (
          <Opciones
            etiqueta="Estado"
            opciones={[
              { valor: 'disponible', texto: 'Disponible' },
              { valor: 'en_preparacion', texto: 'En preparación' },
            ]}
            {...register('estado')}
          />
        )}
      </Bloque>

      {esDueno && origen !== 'consignacion' && (
        <Bloque titulo="Costo (solo lo ves vos)">
          <Opciones
            etiqueta="Moneda del costo"
            opciones={MONEDAS}
            {...register('moneda_costo', { validate: (m, d) => Boolean(m) || !d.costo.trim() || 'Elegí la moneda del costo' })}
            error={errors.moneda_costo?.message}
          />
          <Campo
            etiqueta="Costo"
            inputMode="decimal"
            ayuda="Si no lo sabés ahora, te queda un aviso para cargarlo después."
            {...register('costo', { validate: (c) => !c.trim() || leerMonto(c) !== null || 'Ese costo no es un número' })}
            error={errors.costo?.message}
          />
        </Bloque>
      )}

      {!deImportacion && (
        <Bloque titulo="Descripción">
          <AreaDeTexto
            etiqueta="Texto para el catálogo (opcional)"
            ayuda="También la podés escribir con IA desde la ficha."
            {...register('descripcion', { maxLength: { value: 5000, message: 'Hasta 5000 caracteres' } })}
            error={errors.descripcion?.message}
          />
        </Bloque>
      )}

      <Boton type="submit" className="w-full sm:w-auto" disabled={edicion && !isDirty} cargando={guardando}>
        {edicion || deImportacion ? 'Guardar cambios' : 'Cargar vehículo'}
      </Boton>
    </form>
  )
}
