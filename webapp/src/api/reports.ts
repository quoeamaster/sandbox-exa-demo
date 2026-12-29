import { requestFile } from './client'

export function getReportPdf(reportId: number) {
  return requestFile(`/reports/${reportId}/pdf`, `report-${reportId}.pdf`)
}
