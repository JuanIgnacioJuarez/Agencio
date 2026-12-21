import { useWatch, type Control, type FieldErrors, type UseFormRegister } from 'react-hook-form'
import type { Moneda } from '../../api/tipos'
import { MONEDAS } from '../../api/vehiculos'
import { Campo, Opciones } from '../../ui/Campo'
import { leerMonto, plata } from '../../ui/formato'
import { alConsignante, TIPOS_ACUERDO, type DatosAcuerdo } from './datosConsignacion'

type Props = {
  register: UseFormRegister<DatosAcuerdo>
  control: Control<DatosAcuerdo>
  errors: FieldErrors<DatosAcuerdo>
  /** El precio publicado, para mostrar cuánto le quedaría al consignante. */
  precio?: { monto: string; moneda: Moneda }
}

/** Tipo, valor y moneda del acuerdo, con lo que le queda al consignante al precio publicado. */
export function CamposAcuerdo({ register, control, errors, precio }: Props) {
  const datos = useWatch({ control }) as DatosAcuerdo
  const tipo = TIPOS_ACUERDO.find((t) => t.valor === datos.tipo_acuerdo) ?? TIPOS_ACUERDO[0]
  const esPorcentaje = datos.tipo_acuerdo === 'porcentaje'
  const queda = precio ? alConsignante(datos, precio.monto, precio.moneda) : null

  return (
    <div className="space-y-5">
      <Opciones etiqueta="Tipo de acuerdo" opciones={TIPOS_ACUERDO} {...register('tipo_acuerdo')} />
      <p className="-mt-3 text-sm text-apagado">{tipo.ayuda}</p>
      <div className="grid gap-5 sm:grid-cols-2">
        <Campo
          etiqueta={esPorcentaje ? 'Porcentaje para la agencia' : tipo.valor === 'monto_fijo' ? 'Monto para la agencia' : 'Monto para el consignante'}
          inputMode="decimal"
          autoComplete="off"
          error={errors.valor_acuerdo?.message}
          {...register('valor_acuerdo', {
            validate: (t) => {
              const valor = leerMonto(t)
              if (valor === null || Number(valor) <= 0) return 'Poné el valor, solo con números'
              if (esPorcentaje && Number(valor) >= 100) return 'El porcentaje tiene que ser menor que 100'
              return true
            },
          })}
        />
        {!esPorcentaje && <Opciones etiqueta="Moneda" opciones={MONEDAS} {...register('moneda')} />}
      </div>
      {precio && queda !== null && (
        <p className="border-l-4 border-linea pl-3 text-sm">
          Si se vende a {plata(precio.monto, precio.moneda)}, al consignante le quedan <strong>{plata(queda, precio.moneda)}</strong>.
        </p>
      )}
    </div>
  )
}
