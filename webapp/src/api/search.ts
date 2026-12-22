import type { SchemaInfo, SearchRequest, SearchResponse } from '../types/search'
import { requestJson } from './client'

export function postSearch(body: SearchRequest) {
  return requestJson<SearchResponse>('/search', { method: 'POST', body: JSON.stringify(body) })
}

export function getSchemas() {
  return requestJson<SchemaInfo[]>('/schemas')
}
