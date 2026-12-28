import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(() => {
  cleanup()
  localStorage.clear()
})

// jsdom no desplaza la página: sin esto, cada cambio de pantalla ensucia la salida.
window.scrollTo = () => {}
