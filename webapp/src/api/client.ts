import { API_BASE_URL } from '../config'

/** Outcome of an API call. Never thrown: the UI shows failures as data. */
export type ApiResult<T> =
  | { ok: true; status: number; elapsedMs: number; data: T }
  | {
      ok: false
      /** HTTP status, or null when the service could not be reached. */
      status: number | null
      elapsedMs: number
      /** Readable message (422 details joined into lines). */
      message: string
      /** Raw response body, if any (e.g. the 422 `detail` list). */
      body: unknown
    }

interface ValidationErrorItem {
  loc?: (string | number)[]
  msg?: string
}

/** Turn FastAPI's `detail` (a string, or the 422 list) into readable text. */
export function describeDetail(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item: ValidationErrorItem) => {
        const loc = (item.loc ?? []).filter((part) => part !== 'body').join('.')
        return loc ? `${loc}: ${item.msg ?? 'invalid'}` : (item.msg ?? 'invalid')
      })
      .join('\n')
  }
  return null
}

export async function requestJson<T>(path: string, init: RequestInit = {}): Promise<ApiResult<T>> {
  const started = performance.now()
  const elapsed = () => Math.round(performance.now() - started)

  let res: Response
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...init.headers },
    })
  } catch {
    return { ok: false, status: null, elapsedMs: elapsed(), message: 'search service unreachable', body: null }
  }

  const text = await res.text()
  let body: unknown = text
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    // not JSON (e.g. a proxy error page): keep the raw text
  }

  if (res.ok) return { ok: true, status: res.status, elapsedMs: elapsed(), data: body as T }

  const detail = body && typeof body === 'object' && 'detail' in body ? (body as { detail: unknown }).detail : body
  const message = describeDetail(detail) ?? `${res.status} ${res.statusText}`.trim()
  return { ok: false, status: res.status, elapsedMs: elapsed(), message, body }
}
