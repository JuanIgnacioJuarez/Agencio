/**
 * A dónde volver después del login. Solo rutas internas: un link armado por otro
 * (?volver=https://sitio-falso.com o //sitio-falso.com) no puede mandar afuera.
 */
export function destinoSeguro(volver: string | null): string {
  return volver && volver.startsWith('/') && !volver.startsWith('//') && !volver.startsWith('/\\')
    ? volver
    : '/panel'
}
