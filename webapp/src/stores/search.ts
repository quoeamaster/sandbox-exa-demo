import { defineStore } from 'pinia'
import { computed, reactive, ref } from 'vue'

import type { ApiResult } from '../api/client'
import { getSchemas, postSearch } from '../api/search'
import {
  ADDITIONAL_QUERIES_MAX,
  QUERY_MAX,
  TEXT_MAX,
  type Mode,
  type SchemaInfo,
  type SearchRequest,
  type SearchResponse,
} from '../types/search'

/** The create-query form, the schema list and the last search. Kept while navigating between views. */
export const useSearchStore = defineStore('search', () => {
  // ---- form ----------------------------------------------------------------------------------
  const form = reactive({
    query: '',
    mode: 'auto' as Mode,
    schemaName: '', // '' = none
    systemPrompt: '',
    objective: '',
    additionalQueries: [''] as string[],
  })

  // ---- schema repository (GET /schemas) ------------------------------------------------------
  const schemas = ref<SchemaInfo[]>([])
  const schemasLoading = ref(false)
  const schemasError = ref<string | null>(null)
  const schemasLoaded = ref(false)

  const selectedSchema = computed(() => schemas.value.find((s) => s.name === form.schemaName) ?? null)

  async function loadSchemas(force = false) {
    // If already loading, OR 
    // already loaded and NOT forced, 
    // 
    // do nothing.
    if (schemasLoading.value || (schemasLoaded.value && !force)) return

    schemasLoading.value = true
    const result = await getSchemas()
    schemasLoading.value = false

    if (result.ok) {
      // result.data = SchemaInfo[]
      schemas.value = result.data
      schemasError.value = null
      schemasLoaded.value = true
    } else {
      schemas.value = []
      // schemasError could be...
      // - "422: ..." (HTTP status + message)
      // - "..." (message only)
      schemasError.value = result.status ? `${result.status}: ${result.message}` : result.message
    }
    // a STALE pick must NOT be sent 
    // (e.g. previous schema pick is VALID, but now it is NOT, hence reset the form.schemaName to ``)
    if (!selectedSchema.value) form.schemaName = '' 
  }

  // ---- request body (mirrors the backend rules) ----------------------------------------------
  /** The body POST /search will get: empty optional fields left out, mode-only fields dropped. */
  const requestBody = computed<SearchRequest>(() => {
    // create the SearchRequest
    const body: SearchRequest = { query: form.query.trim(), mode: form.mode }
    
    // set objective
    const objective = form.objective.trim()
    if (objective) body.objective = objective
    
    // set schema_name and system_prompt (only if schema_name is set)
    if (form.schemaName) {
      body.schema_name = form.schemaName

      const systemPrompt = form.systemPrompt.trim()
      if (systemPrompt) body.system_prompt = systemPrompt // backend: only with a schema
    }

    // set additional_queries (only if mode is `deep`)
    if (form.mode === 'deep') {
      // include ONLY non-empty additional queries (trimmed)
      // filter(fn | delegate); Boolean() is a built-in function and provide a boolean based on the parameter supplied...
      //    working together with filter(); true = keep, false = discard
      const extra = form.additionalQueries.map((q) => q.trim()).filter(Boolean)
      if (extra.length) body.additional_queries = extra // backend: deep only
    }
    return body
  })

  /** How many optional parameters will be sent (badge on the collapsed section). */
  const OPTIONAL_KEYS = ['schema_name', 'system_prompt', 'objective', 'additional_queries'] as const
  const optionalCount = computed(() => OPTIONAL_KEYS.filter((key) => key in requestBody.value).length)

  /** Client-side checks, so obviously bad requests are not sent. The backend still validates. */
  const formErrors = computed(() => {
    const errors: string[] = []
    const query = requestBody.value.query
    if (!query) errors.push('Enter a query.')
    if (query.length > QUERY_MAX) errors.push(`The query is longer than ${QUERY_MAX} characters.`)
    if (form.objective.trim().length > TEXT_MAX) errors.push(`The objective is longer than ${TEXT_MAX} characters.`)
    if (form.schemaName && form.systemPrompt.trim().length > TEXT_MAX)
      errors.push(`The system prompt is longer than ${TEXT_MAX} characters.`)
    // `deep` mode AND 
    //  at least one additional query longer than QUERY_MAX
    if (form.mode === 'deep' && form.additionalQueries.some((q) => q.trim().length > QUERY_MAX))
      errors.push(`An additional query is longer than ${QUERY_MAX} characters.`)
    return errors
  })

  function addAdditionalQuery() {
    if (form.additionalQueries.length < ADDITIONAL_QUERIES_MAX) form.additionalQueries.push('')
  }

  function removeAdditionalQuery(index: number) {
    form.additionalQueries.splice(index, 1)
    // make sure at least one empty additional query is present (for the UI)
    if (!form.additionalQueries.length) form.additionalQueries.push('')
  }

  // ---- search --------------------------------------------------------------------------------
  const loading = ref(false)
  const lastRequest = ref<SearchRequest | null>(null)
  const lastResult = ref<ApiResult<SearchResponse> | null>(null)

  async function submit() {
    if (loading.value || formErrors.value.length) return
    const body = requestBody.value
    loading.value = true
    lastRequest.value = body
    lastResult.value = null // hide the previous output: it must not be taken for the new one
    try {
      lastResult.value = await postSearch(body)
    } finally {
      loading.value = false
    }
  }

  // for `setup-store`; all referencable values must be returned, otherwise they are not reactive in the consuming component.
  // compute() fn => `getter() in option-store format
  // normal fn    => `actions` in option-store format
  // ref()        => `states` in option-store format
  return {
    form,
    schemas,
    schemasLoading,
    schemasError,
    selectedSchema,
    loadSchemas,
    requestBody,
    optionalCount,
    formErrors,
    addAdditionalQuery,
    removeAdditionalQuery,
    loading,
    lastRequest,
    lastResult,
    submit,
  }
})
