// Mirrors search/app/models.py. Keep in sync when the API changes.

/** Exa's search `type`, called `mode` in our API. */
export type Mode = 'auto' | 'deep'

export const QUERY_MAX = 2000
export const TEXT_MAX = 4096
export const ADDITIONAL_QUERIES_MAX = 5

/** Body of POST /search. Optional fields are left out when empty. */
export interface SearchRequest {
  query: string
  mode: Mode
  objective?: string
  system_prompt?: string
  schema_name?: string
  additional_queries?: string[]
}

export interface SearchResult {
  title: string | null
  url: string
  published_date: string | null
  author: string | null
  highlights: string[]
}

export interface OutputCitation {
  url: string
  title: string | null
}

export interface OutputGrounding {
  field: string
  citations: OutputCitation[]
  confidence: string | null
}

export interface SearchOutput {
  content: string | Record<string, unknown>
  grounding: OutputGrounding[]
}

export interface SearchResponse {
  request_id: string | null
  mode: Mode
  results: SearchResult[]
  output: SearchOutput | null
  extracted: Record<string, unknown> | null
  /** Id of the report created from this search; null when there is none. */
  report_id: number | null
  /** Why there is no report; null when there is one. */
  report_error: string | null
}

/** One entry of GET /schemas. */
export interface SchemaInfo {
  name: string
  description: string
  recommended_mode: Mode
  schema: Record<string, unknown>
  has_extractor: boolean
}
