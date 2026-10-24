// Calls to the FastAPI backend. Everything lives under /api, which Vite forwards to
// localhost:8000 in development and nginx forwards in the deployed setup.
// Once there are more routes, these types will be generated from FastAPI's OpenAPI schema.

export type Check = 'ok' | 'down'

export interface Health {
  status: 'ok' | 'degraded'
  database: Check
  sandbox: Check
  sandbox_version: string | null
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`)
  if (!response.ok) {
    throw new Error(`GET /api${path} failed with ${response.status}`)
  }
  return response.json() as Promise<T>
}
