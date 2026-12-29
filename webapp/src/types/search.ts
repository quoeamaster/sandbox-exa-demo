// Mirrors search/app/models.py. Keep in sync when the API changes.

/** Exa's search `type`, called `mode` in our API. */
export type Mode = 'auto' | 'deep'

export const QUERY_MAX = 2000
export const TEXT_MAX = 4096
export const ADDITIONAL_QUERIES_MAX = 5
export const SCHEMA_NAME_MAX = 64
export const SCHEMA_DESCRIPTION_MAX = 200

/** Built-in schema selected by default, so that a search gives a PDF. Defined in search/app/output_schemas.py. */
export const DEFAULT_SCHEMA_NAME = 'text_briefing'

/** Body of POST /search. Optional fields are left out when empty. */
export interface SearchRequest {
  query: string
  mode: Mode
  objective?: string
  system_prompt?: string
  /** A built-in schema. At most one of `schema_name` and `schema_id` is sent. */
  schema_name?: string
  /** A saved schema. */
  schema_id?: number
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
export interface SchemaInfo extends SchemaInput {
  /** The number of a saved schema; null for a built-in one. */
  id: number | null
  has_extractor: boolean
}

/** Body of POST /schemas and PUT /schemas/{id}. */
export interface SchemaInput {
  name: string
  description: string
  recommended_mode: Mode
  schema: Record<string, unknown>
}
