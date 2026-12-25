/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the search API; empty = same origin (see .env.example). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
