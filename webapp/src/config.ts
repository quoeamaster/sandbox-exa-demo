/** Base URL of the search API, without a trailing slash. Empty = same origin (the default). */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')
