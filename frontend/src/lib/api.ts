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

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    const detail = await response.json().then((data) => data.detail, () => null)
    throw new ApiError(
      response.status,
      typeof detail === 'string' ? detail : `${method} /api${path} failed with ${response.status}`,
    )
  }
  return response.status === 204 ? (undefined as T) : ((await response.json()) as T)
}

export const apiGet = <T>(path: string) => request<T>('GET', path)
export const apiPost = <T>(path: string, body?: unknown) => request<T>('POST', path, body)
export const apiPatch = <T>(path: string, body: unknown) => request<T>('PATCH', path, body)
export const apiDelete = <T>(path: string) => request<T>('DELETE', path)
