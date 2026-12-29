import type { SchemaInfo, SchemaInput, SearchRequest, SearchResponse } from '../types/search'
import { requestJson } from './client'

export function postSearch(body: SearchRequest) {
  return requestJson<SearchResponse>('/search', { method: 'POST', body: JSON.stringify(body) })
}

export function getSchemas() {
  return requestJson<SchemaInfo[]>('/schemas')
}

export function createSchema(body: SchemaInput) {
  return requestJson<SchemaInfo>('/schemas', { method: 'POST', body: JSON.stringify(body) })
}

export function updateSchema(id: number, body: SchemaInput) {
  return requestJson<SchemaInfo>(`/schemas/${id}`, { method: 'PUT', body: JSON.stringify(body) })
}

export function deleteSchema(id: number) {
  return requestJson<null>(`/schemas/${id}`, { method: 'DELETE' })
}
