import { defineStore } from 'pinia'
import { computed, reactive, ref } from 'vue'

import type { ApiResult } from '../api/client'
import { createSchema, deleteSchema, getSchemas, postSearch, updateSchema } from '../api/search'
import {
  ADDITIONAL_QUERIES_MAX,
  DEFAULT_SCHEMA_NAME,
  QUERY_MAX,
  TEXT_MAX,
  type Mode,
  type SchemaInfo,
  type SchemaInput,
  type SearchRequest,
  type SearchResponse,
} from '../types/search'

/** Identifies a schema in the list: names may repeat, so a saved schema goes by its number. */
export function schemaKey(schema: SchemaInfo): string {
  return schema.id === null ? `name:${schema.name}` : `id:${schema.id}`
}

/** No usable answer from `search` or `report`: a change may have been made or not. */
export function isUnconfirmed(status: number | null): boolean {
  return status === null || status === 500 || status === 502 || status === 504
}

/** The create-query form, the schema list and the last search. Kept while navigating between views. */
export const useSearchStore = defineStore('search', () => {
  // ---- form ----------------------------------------------------------------------------------
  const form = reactive({
    query: '',
    mode: 'auto' as Mode,
    schemaKey: '', // see schemaKey(); '' = none
    systemPrompt: '',
    objective: '',
    additionalQueries: [''] as string[],
  })

  // ---- schema repository (GET /schemas) ------------------------------------------------------
  const schemas = ref<SchemaInfo[]>([])
  const schemasLoading = ref(false)
  const schemasError = ref<string | null>(null)
  const schemasLoaded = ref(false)

  const selectedSchema = computed(() => schemas.value.find((s) => schemaKey(s) === form.schemaKey) ?? null)

  const defaultSchema = computed(() => schemas.value.find((s) => s.id === null && s.name === DEFAULT_SCHEMA_NAME) ?? null)
  /** Pick the default once the list is there. False after that, so that `None` picked by the user is kept. */
  const defaultPending = ref(true)
  /** The default is about to be selected: a search now would go out, and be paid, without it. */
  const waitingForDefault = computed(() => defaultPending.value && (schemasLoading.value || !schemasError.value))

  /** `select`: key of the schema to pick once the list is loaded. */
  async function loadSchemas(force = false, select?: string) {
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
      if (select) form.schemaKey = select
      // a STALE pick must NOT be sent (e.g. the schema was deleted): use the default instead
      const stale = form.schemaKey !== '' && !selectedSchema.value
      if (stale || (defaultPending.value && !select)) {
        form.schemaKey = defaultSchema.value ? schemaKey(defaultSchema.value) : ''
      }
      defaultPending.value = false
    } else {
      schemas.value = []
      // schemasError could be...
      // - "422: ..." (HTTP status + message)
      // - "..." (message only)
      schemasError.value = result.status ? `${result.status}: ${result.message}` : result.message
      // the pick is lost with the list: after a successful Retry the default takes its place
      if (form.schemaKey) defaultPending.value = true
      form.schemaKey = ''
    }
  }

  /** Save a new schema (`id` null) or update a saved one, then reload the list and select it. */
  async function saveSchema(id: number | null, input: SchemaInput): Promise<ApiResult<SchemaInfo>> {
    const result = id === null ? await createSchema(input) : await updateSchema(id, input)
    if (result.ok) await loadSchemas(true, schemaKey(result.data))
    else if (listMayBeStale(result.status)) await loadSchemas(true)
    return result
  }

  /** Delete a saved schema and reload the list, which selects the default if it was selected. */
  async function removeSchema(id: number): Promise<ApiResult<null>> {
    const result = await deleteSchema(id)
    if (result.ok || listMayBeStale(result.status)) await loadSchemas(true)
    return result
  }

  /** After a failed change: the schema is gone (404), or it is unknown whether the change was made. */
  function listMayBeStale(status: number | null) {
    return status === 404 || isUnconfirmed(status)
  }

  // ---- request body (mirrors the backend rules) ----------------------------------------------
  /** The body POST /search will get: empty optional fields left out, mode-only fields dropped. */
  const requestBody = computed<SearchRequest>(() => {
    // create the SearchRequest
    const body: SearchRequest = { query: form.query.trim(), mode: form.mode }
    
    // set objective
    const objective = form.objective.trim()
    if (objective) body.objective = objective
    
    // set schema_id (saved) or schema_name (built-in), and system_prompt (only with a schema)
    const schema = selectedSchema.value
    if (schema) {
      if (schema.id !== null) body.schema_id = schema.id
      else body.schema_name = schema.name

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

  /** How many optional parameters the user has set (badge on the collapsed section). */
  const OPTIONAL_KEYS = ['schema_name', 'schema_id', 'system_prompt', 'objective', 'additional_queries'] as const
  const optionalCount = computed(() => {
    const count = OPTIONAL_KEYS.filter((key) => key in requestBody.value).length
    const isDefault = selectedSchema.value !== null && selectedSchema.value === defaultSchema.value
    return isDefault ? count - 1 : count // the default schema was not set by the user
  })

  /** Client-side checks, so obviously bad requests are not sent. The backend still validates. */
  const formErrors = computed(() => {
    const errors: string[] = []
    const query = requestBody.value.query
    if (!query) errors.push('Enter a query.')
    if (query.length > QUERY_MAX) errors.push(`The query is longer than ${QUERY_MAX} characters.`)
    if (form.objective.trim().length > TEXT_MAX) errors.push(`The objective is longer than ${TEXT_MAX} characters.`)
    if (form.schemaKey && form.systemPrompt.trim().length > TEXT_MAX)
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
    if (loading.value || waitingForDefault.value || formErrors.value.length) return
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
    waitingForDefault,
    loadSchemas,
    saveSchema,
    removeSchema,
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
