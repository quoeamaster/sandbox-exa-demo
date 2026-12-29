// Mirrors the records of report/app/main.py, which `search` passes through. Keep in sync.

/** One entry of GET /reports: a past search. */
export interface HistoryEntry {
  report_id: number
  exa_request_id: string | null
  title: string
  query: string
  /** State of the report, not of the search. */
  status: 'pending' | 'done' | 'failed'
  /** True only when a PDF was created. */
  success: boolean
  failure_reason: string | null
  /** UTC, ISO 8601. */
  created_at: string
}

/** GET /reports/{id}: every database column, as stored. */
export type StoredRecord = Record<string, string | number | null>
