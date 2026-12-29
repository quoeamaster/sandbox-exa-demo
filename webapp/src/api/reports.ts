import type { HistoryEntry, StoredRecord } from '../types/reports'
import { requestFile, requestJson } from './client'

/** The latest searches, newest first. */
export function getHistory() {
  return requestJson<HistoryEntry[]>('/reports')
}

export function getStoredRecord(reportId: number) {
  return requestJson<StoredRecord>(`/reports/${reportId}`)
}

export function getReportPdf(reportId: number) {
  return requestFile(`/reports/${reportId}/pdf`, `report-${reportId}.pdf`)
}
