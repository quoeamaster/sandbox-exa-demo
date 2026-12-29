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
    // return a human readable string for FastAPI's 422 validation error details
    // e.g.
    // - [
    //   { loc: ['body', 'profile', 'age'], msg: 'must be greater than 0' },
    //   { loc: ['body'], msg: 'invalid JSON payload' }
    // ]
    // returns... (body is stripped)
    // [
    //   "profile.age: must be greater than 0",
    //   "invalid JSON payload"
    // ]
    return detail
      .map((item: ValidationErrorItem) => {
        const loc = (item.loc ?? []).filter((part) => part !== 'body').join('.')
        return loc ? `${loc}: ${item.msg ?? 'invalid'}` : (item.msg ?? 'invalid')
      })
      .join('\n')
  }
  return null
}

/** A downloaded file. */
export interface ApiFile {
  blob: Blob
  filename: string
}

export function requestJson<T>(path: string, init: RequestInit = {}): Promise<ApiResult<T>> {
  return request(path, init, 'application/json', async (res) => parseBody(await res.text()) as T)
}

/** Get a file, under the name the server gives it (`Content-Disposition`), else `fallbackName`. */
export function requestFile(path: string, fallbackName: string): Promise<ApiResult<ApiFile>> {
  return request(path, {}, '*/*', async (res) => ({
    blob: await res.blob(),
    filename: /filename="?([^";]+)"?/.exec(res.headers.get('Content-Disposition') ?? '')?.[1] ?? fallbackName,
  }))
}

async function request<T>(
  path: string,
  // maybe bad naming convention here, but `init` is actually a state object that encapsulates the http-request
  // eg.
  // - method = GET | POST (browser only supports GET or POST, real REST api supports PUT | PATCH | DELETE etc)
  // - body = payload for this request
  init: RequestInit,
  accept: string,
  /** Reads the body of a successful response. */
  read: (res: Response) => Promise<T>,
): Promise<ApiResult<T>> {
  const started = performance.now()
  const elapsed = () => Math.round(performance.now() - started)

  let res: Response
  let body: unknown
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: accept, ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...init.headers },
    })
    if (res.ok) return { ok: true, status: res.status, data: await read(res), elapsedMs: elapsed() }
    body = parseBody(await res.text())
  } catch {
    // no connection, or it was lost while reading the body
    return { ok: false, status: null, elapsedMs: elapsed(), message: 'search service unreachable', body: null }
  }

  const detail = body && typeof body === 'object' && 'detail' in body ? (body as { detail: unknown }).detail : body
  const message = describeDetail(detail) ?? `${res.status} ${res.statusText}`.trim()
  return { ok: false, status: res.status, elapsedMs: elapsed(), message, body }
}

function parseBody(text: string): unknown {
  try {
    return text ? JSON.parse(text) : null
  } catch {
    return text // not JSON (e.g. a proxy error page): keep the raw text
  }
}
