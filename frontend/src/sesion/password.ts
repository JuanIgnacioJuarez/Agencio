/** Una contraseña inicial que se pueda dictar: sin letras que se confunden (l, 1, O, 0). */
export function passwordInicial(): string {
  const letras = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ23456789'
  const azar = crypto.getRandomValues(new Uint32Array(10))
  return Array.from(azar, (n) => letras[n % letras.length]).join('')
}
