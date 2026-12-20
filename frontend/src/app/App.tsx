import { QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import { RouterProvider, type createBrowserRouter } from 'react-router'
import { ProveedorDeAvisos } from '../ui/ProveedorDeAvisos'
import { crearQueryClient } from './queryClient'

type Router = ReturnType<typeof createBrowserRouter>

/** Recibe el router para que los tests usen uno en memoria. */
export function App({ router }: { router: Router }) {
  const [queryClient] = useState(crearQueryClient)
  return (
    <QueryClientProvider client={queryClient}>
      <ProveedorDeAvisos>
        <RouterProvider router={router} />
      </ProveedorDeAvisos>
    </QueryClientProvider>
  )
}
