import { useEffect } from 'react'
import type { VehiculoEnCatalogo, VehiculoPublico } from '../../api/tipos'
import { etiqueta, km } from '../../ui/formato'

type Vehiculo = VehiculoEnCatalogo | VehiculoPublico

export function nombreVehiculo(v: Vehiculo): string {
  return `${v.marca} ${v.modelo} ${v.anio}`
}

/** El renglón de abajo del nombre: "Highline 1.6 · 98.000 km · Manual · Nafta". */
export function resumen(v: Vehiculo): string {
  return [v.version, km(v.kilometraje), etiqueta(v.transmision), etiqueta(v.combustible)].filter(Boolean).join(' · ')
}

/** La tabla de la ficha. Lo que no está cargado no aparece. */
export function datosDeTabla(v: VehiculoPublico): [string, string][] {
  const filas: [string, string | null][] = [
    ['Marca', v.marca],
    ['Modelo', v.modelo],
    ['Versión', v.version],
    ['Año', String(v.anio)],
    ['Kilometraje', km(v.kilometraje)],
    ['Combustible', etiqueta(v.combustible)],
    ['Transmisión', etiqueta(v.transmision)],
    ['Carrocería', etiqueta(v.carroceria)],
    ['Cilindrada', v.cilindrada ? `${v.cilindrada} cc` : null],
    ['Color', [etiqueta(v.color), v.color_detalle].filter(Boolean).join(' · ')],
  ]
  return filas.filter((f): f is [string, string] => Boolean(f[1]))
}

/** El mensaje con el que se abre WhatsApp: con el link, la agencia sabe de cuál se habla. */
export function mensajeConsulta(v: Vehiculo, link: string): string {
  return `¡Hola! Vi el ${nombreVehiculo(v)} en su página y quiero consultar. ${link}`
}

/** El título de la pestaña mientras se ve la página. */
export function useTituloPestana(titulo: string | undefined) {
  useEffect(() => {
    if (!titulo) return
    const anterior = document.title
    document.title = titulo
    return () => {
      document.title = anterior
    }
  }, [titulo])
}
