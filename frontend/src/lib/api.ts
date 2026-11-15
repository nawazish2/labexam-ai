// Calls to the FastAPI backend. Everything lives under /api, which Vite forwards to
// localhost:8000 in development and nginx forwards in the deployed setup. The login cookie is
// httpOnly and same-origin, so the browser sends it with every call and page code never sees it.
// Once there are more routes, these types will be generated from FastAPI's OpenAPI schema.

export type Check = 'ok' | 'down'

export interface Health {
  status: 'ok' | 'degraded'
  database: Check
  sandbox: Check
  sandbox_version: string | null
  /** no_model: Ollama runs but the model isn't pulled */
  ollama: 'ok' | 'no_model' | 'down'
  ollama_model: string
  /** The AI-code detector's files are in place; off just means no hint */
  detector: 'ok' | 'off'
  /** Whisper's model for spoken viva answers is downloaded; without it students type */
  speech: 'ok' | 'no_model'
}

export type Role = 'teacher' | 'student'

export interface Me {
  id: number
  name: string
  role: Role
  email: string
  roll_no: string | null
}

/** The server answered with an error. `message` is its reason, ready to show to the user. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function reason(response: Response): Promise<string> {
  // FastAPI puts a readable sentence in `detail` for the errors the backend raises itself
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string') {
      return body.detail
    }
    // A request the schema refused: FastAPI lists what is wrong; the first item is enough
    if (body && typeof body === 'object' && 'detail' in body && Array.isArray(body.detail)) {
      const first: unknown = body.detail[0]
      if (first && typeof first === 'object' && 'msg' in first && typeof first.msg === 'string') {
        return first.msg.replace(/^Value error, /, '')
      }
    }
  } catch {
    // Not JSON, for example a proxy error page
  }
  return `${response.status} ${response.statusText}`.trim()
}

async function request<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  body?: unknown,
): Promise<T> {
  // A form (a recording, a file) goes as it is; anything else as JSON
  const form = body instanceof FormData
  const response = await fetch(`/api${path}`, {
    method,
    headers: body === undefined || form ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : form ? body : JSON.stringify(body),
  })
  if (!response.ok) {
    throw new ApiError(response.status, await reason(response))
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export function apiGet<T>(path: string): Promise<T> {
  return request<T>('GET', path)
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return request<T>('POST', path, body)
}

export function apiPut<T>(path: string, body: unknown): Promise<T> {
  return request<T>('PUT', path, body)
}

export function apiPatch<T>(path: string, body: unknown): Promise<T> {
  return request<T>('PATCH', path, body)
}

export function apiDelete(path: string): Promise<void> {
  return request<void>('DELETE', path)
}

/** The page's own server, for a WebSocket under /api: ws:// or wss:// like the page itself. */
export function socketUrl(path: string): string {
  const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${window.location.host}/api${path}`
}
