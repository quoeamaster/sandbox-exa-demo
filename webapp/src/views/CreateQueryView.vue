<script setup lang="ts">
import {
  ChevronRight,
  CircleAlert,
  Copy,
  LoaderCircle,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  SlidersHorizontal,
  Trash2,
  X,
} from 'lucide-vue-next'
import { storeToRefs } from 'pinia'
import { computed, onMounted, ref, watch } from 'vue'

import DownloadReportButton from '../components/DownloadReportButton.vue'
import JsonViewer from '../components/JsonViewer.vue'
import SchemaEditorDialog from '../components/SchemaEditorDialog.vue'
import { schemaKey, useSearchStore } from '../stores/search'
import { ADDITIONAL_QUERIES_MAX, QUERY_MAX, TEXT_MAX, type Mode, type SchemaInfo } from '../types/search'

const store = useSearchStore()
const { form } = store
const {
  schemas,
  schemasLoading,
  schemasError,
  selectedSchema,
  waitingForDefault,
  optionalCount,
  formErrors,
  loading,
  lastRequest,
  lastResult,
} = storeToRefs(store)

const MODES: { value: Mode; label: string; help: string }[] = [
  { value: 'auto', label: 'auto', help: 'Fast, single search. Good default.' },
  { value: 'deep', label: 'deep', help: 'Slower, multi-query research; allows additional queries.' },
]

const showOptional = ref(optionalCount.value > 0)
const showRequest = ref(false)

const summary = computed(() => {
  const result = lastResult.value
  if (!result) return null
  const parts = [result.status ? `HTTP ${result.status}` : 'no response', `${result.elapsedMs} ms`]
  if (result.ok) {
    parts.push(`${result.data.results.length} result${result.data.results.length === 1 ? '' : 's'}`)
    if (result.data.request_id) parts.push(`request_id ${result.data.request_id}`)
    if (result.data.report_id !== null) parts.push(`report_id ${result.data.report_id}`)
  }
  return parts.join(' · ')
})

// ---- output schemas: list labels, popup, delete ------------------------------------------------
const BUILT_IN_HINT = 'Built-in schemas cannot be changed: copy it instead'

type EditorAction = 'new' | 'copy' | 'edit'
const editor = ref<{ action: EditorAction; source: SchemaInfo | null } | null>(null)
const deleting = ref(false)
const deleteError = ref<string | null>(null)

const schemasReady = computed(() => !schemasLoading.value && !schemasError.value && !deleting.value)
const isBuiltIn = computed(() => selectedSchema.value?.id === null)
const isSaved = computed(() => selectedSchema.value !== null && !isBuiltIn.value)

/** e.g. `#12 · company_funding`; a built-in schema has no number. */
function schemaTitle(schema: SchemaInfo) {
  return schema.id === null ? schema.name : `#${schema.id} · ${schema.name}`
}

function openEditor(action: EditorAction) {
  deleteError.value = null
  editor.value = { action, source: action === 'new' ? null : selectedSchema.value }
}

async function deleteSelected() {
  const schema = selectedSchema.value
  if (!schema || schema.id === null) return
  if (!window.confirm(`Delete schema ${schemaTitle(schema)}? Past reports are kept.`)) return
  deleting.value = true
  deleteError.value = null
  const result = await store.removeSchema(schema.id)
  deleting.value = false
  // 404: already deleted, e.g. in another tab; the list has been loaded again
  if (!result.ok && result.status !== 404) deleteError.value = `Could not delete ${schemaTitle(schema)}: ${result.message}`
}

// the message is about the schema that was selected; a pick made by the user makes it obsolete
watch(
  () => form.schemaKey,
  (key) => {
    if (key) deleteError.value = null
  },
)

onMounted(() => store.loadSchemas())
</script>

<template>
  <div class="space-y-8">
    <header>
      <h1 class="text-2xl font-semibold tracking-tight">Create query</h1>
      <p class="text-sm text-slate-600">Send a query or research prompt to the search service (Exa).</p>
    </header>

    <form class="space-y-5 rounded-lg border border-slate-200 bg-white p-5 shadow-sm" @submit.prevent="store.submit()">
      <!-- query -->
      <div>
        <label for="query" class="form-label">Query or research prompt</label>
        <textarea id="query" v-model="form.query" rows="4" class="form-field" placeholder="e.g. Latest EU AI Act enforcement fines" />
        <p class="mt-1 text-right text-xs" :class="form.query.trim().length > QUERY_MAX ? 'text-red-600' : 'text-slate-400'">
          {{ form.query.trim().length }} / {{ QUERY_MAX }}
        </p>
      </div>

      <!-- mode -->
      <fieldset>
        <legend class="form-label">Mode</legend>
        <div class="inline-flex rounded-md border border-slate-300 p-0.5">
          <button
            v-for="m in MODES"
            :key="m.value"
            type="button"
            :aria-pressed="form.mode === m.value"
            class="rounded px-4 py-1.5 text-sm font-medium transition"
            :class="form.mode === m.value ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'"
            @click="form.mode = m.value"
          >
            {{ m.label }}
          </button>
        </div>
        <p class="mt-1 text-xs text-slate-500">{{ MODES.find((m) => m.value === form.mode)?.help }}</p>
      </fieldset>

      <!-- optional parameters -->
      <div class="rounded-md border border-slate-200">
        <button
          type="button"
          class="flex w-full items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          :aria-expanded="showOptional"
          @click="showOptional = !showOptional"
        >
          <!-- 
            the ChevronRight icon would turn 90 degress if `clicked` to show optional config
            the class `trnsition-transform` is used to animate the rotation of the icon when the button is clicked (important for animation effect)
          -->
          <ChevronRight class="size-4 transition-transform" :class="{ 'rotate-90': showOptional }" aria-hidden="true" />
          <SlidersHorizontal class="size-4" aria-hidden="true" />
          Optional parameters
          <span v-if="optionalCount" class="rounded-full bg-indigo-100 px-2 text-xs text-indigo-700">{{ optionalCount }} set</span>
        </button>

        <div v-show="showOptional" class="space-y-5 border-t border-slate-200 p-4">
          <!-- schema_name (built-in) or schema_id (saved) -->
          <div>
            <div class="mb-1 flex items-center justify-between">
              <label for="schema" class="text-sm font-medium text-slate-700">Output schema</label>
              <button
                v-if="schemasError"
                type="button"
                class="flex items-center gap-1 text-xs text-indigo-600 hover:underline"
                @click="store.loadSchemas(true)"
              >
                <RefreshCw class="size-3" aria-hidden="true" /> Retry
              </button>
            </div>
            <div class="flex items-center gap-1">
              <select id="schema" v-model="form.schemaKey" class="form-field min-w-0" :disabled="schemasLoading || deleting">
                <option value="">None (results only)</option>
                <option v-for="s in schemas" :key="schemaKey(s)" :value="schemaKey(s)">
                  {{ schemaTitle(s) }} · {{ s.description }}
                </option>
              </select>
              <button
                type="button"
                class="btn-icon"
                title="New schema"
                aria-label="New schema"
                :disabled="!schemasReady"
                @click="openEditor('new')"
              >
                <Plus class="size-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                class="btn-icon"
                title="Copy as new schema"
                aria-label="Copy as new schema"
                :disabled="!schemasReady || !selectedSchema"
                @click="openEditor('copy')"
              >
                <Copy class="size-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                class="btn-icon"
                :title="isBuiltIn ? BUILT_IN_HINT : 'Edit schema'"
                aria-label="Edit schema"
                :disabled="!schemasReady || !isSaved"
                @click="openEditor('edit')"
              >
                <Pencil class="size-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                class="btn-icon"
                :title="isBuiltIn ? BUILT_IN_HINT : 'Delete schema'"
                aria-label="Delete schema"
                :disabled="!schemasReady || !isSaved"
                @click="deleteSelected"
              >
                <LoaderCircle v-if="deleting" class="size-4 animate-spin" aria-hidden="true" />
                <Trash2 v-else class="size-4" aria-hidden="true" />
              </button>
            </div>
            <p v-if="schemasLoading" class="mt-1 text-xs text-slate-500">Loading schemas…</p>
            <p v-else-if="schemasError" class="mt-1 flex items-center gap-1 text-xs text-red-600">
              <CircleAlert class="size-3.5" aria-hidden="true" /> Could not load schemas: {{ schemasError }}
            </p>
            <p v-if="deleteError" class="mt-1 flex items-center gap-1 text-xs text-red-600" role="alert">
              <CircleAlert class="size-3.5 shrink-0" aria-hidden="true" /> {{ deleteError }}
            </p>
            <div v-if="selectedSchema" class="mt-2 space-y-1">
              <p class="text-xs text-slate-500">
                Recommended mode: <strong>{{ selectedSchema.recommended_mode }}</strong>
                <span v-if="selectedSchema.recommended_mode !== form.mode" class="text-amber-600">&nbsp;(you picked {{ form.mode }})</span>
                · extractor: {{ selectedSchema.has_extractor ? 'yes (response has `extracted`)' : 'no' }}
              </p>
              <JsonViewer :value="selectedSchema.schema" label="Schema" :rows="8" />
            </div>
          </div>

          <!-- system_prompt -->
          <div>
            <label for="system-prompt" class="form-label">System prompt</label>
            <textarea
              id="system-prompt"
              v-model="form.systemPrompt"
              rows="2"
              class="form-field"
              :disabled="!form.schemaKey"
              :placeholder="form.schemaKey ? 'Guides how the output is synthesized' : 'Pick an output schema first'"
            />
            <p class="mt-1 text-xs text-slate-500">Only used together with an output schema · max {{ TEXT_MAX }} chars.</p>
          </div>

          <!-- objective -->
          <div>
            <label for="objective" class="form-label">Objective</label>
            <textarea id="objective" v-model="form.objective" rows="2" class="form-field" placeholder="What the search should achieve" />
            <p class="mt-1 text-xs text-slate-500">Max {{ TEXT_MAX }} chars.</p>
          </div>

          <!-- additional_queries (deep only) -->
          <div v-if="form.mode === 'deep'">
            <span class="form-label">Additional queries</span>
            <div class="space-y-2">
              <div v-for="(_, i) in form.additionalQueries" :key="i" class="flex gap-2">
                <input v-model="form.additionalQueries[i]" type="text" class="form-field" :aria-label="`Additional query ${i + 1}`" />
                <button
                  type="button"
                  class="rounded-md border border-slate-300 px-2 text-slate-500 hover:bg-slate-100"
                  aria-label="Remove query"
                  @click="store.removeAdditionalQuery(i)"
                >
                  <X class="size-4" aria-hidden="true" />
                </button>
              </div>
            </div>
            <button
              v-if="form.additionalQueries.length < ADDITIONAL_QUERIES_MAX"
              type="button"
              class="mt-2 flex items-center gap-1 text-sm text-indigo-600 hover:underline"
              @click="store.addAdditionalQuery()"
            >
              <Plus class="size-4" aria-hidden="true" /> Add query
            </button>
            <p class="mt-1 text-xs text-slate-500">Deep mode only · up to {{ ADDITIONAL_QUERIES_MAX }}; empty ones are not sent.</p>
          </div>
          <p v-else class="text-xs text-slate-500">Additional queries are available in <strong>deep</strong> mode.</p>
        </div>
      </div>

      <!-- submit -->
      <div class="flex flex-wrap items-center gap-4">
        <button
          type="submit"
          class="btn btn-primary"
          :disabled="loading || waitingForDefault || formErrors.length > 0"
        >
          <LoaderCircle v-if="loading" class="size-4 animate-spin" aria-hidden="true" />
          <Search v-else class="size-4" aria-hidden="true" />
          {{ loading ? 'Searching…' : 'Search' }}
        </button>
        <p v-if="!selectedSchema && !schemasLoading && !waitingForDefault" class="text-xs text-slate-500">
          No output schema: this search gives results only, no PDF.
        </p>
        <ul v-if="formErrors.length && form.query" class="text-xs text-red-600">
          <li v-for="e in formErrors" :key="e">{{ e }}</li>
        </ul>
      </div>
    </form>

    <!-- output: of the running or the last search, never of an earlier one -->
    <section v-if="loading || lastResult" class="space-y-4" aria-live="polite">
      <div v-if="loading" class="flex items-center gap-2 rounded-md bg-slate-100 px-3 py-2 text-sm font-medium text-slate-700">
        <LoaderCircle class="size-4 shrink-0 animate-spin" aria-hidden="true" />
        Searching…{{ lastRequest?.mode === 'deep' ? ' deep mode can take a while.' : '' }}
      </div>

      <template v-if="lastResult">
        <div
          class="flex items-start gap-2 rounded-md px-3 py-2 text-sm"
          :class="lastResult.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-800'"
        >
          <CircleAlert v-if="!lastResult.ok" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <div>
            <p class="font-medium">{{ summary }}</p>
            <p v-if="!lastResult.ok" class="whitespace-pre-line">{{ lastResult.message }}</p>
            <p v-else-if="lastResult.data.report_error" class="text-amber-600">No report: {{ lastResult.data.report_error }}</p>
            <!-- the key gives every report a fresh button, without the error of an earlier download -->
            <DownloadReportButton
              v-if="lastResult.ok && lastResult.data.report_id !== null"
              :key="lastResult.data.report_id"
              :report-id="lastResult.data.report_id"
              class="mt-2"
            />
          </div>
        </div>

        <JsonViewer
          :value="lastResult.ok ? lastResult.data : (lastResult.body ?? lastResult.message)"
          :label="lastResult.ok ? 'Response' : 'Error response'"
          :rows="24"
        />

        <div v-if="lastRequest">
          <button
            type="button"
            class="flex items-center gap-1 text-sm text-slate-600 hover:text-slate-900"
            :aria-expanded="showRequest"
            @click="showRequest = !showRequest"
          >
            <ChevronRight class="size-4 transition-transform" :class="{ 'rotate-90': showRequest }" aria-hidden="true" />
            Request sent
          </button>
          <JsonViewer v-if="showRequest" class="mt-2" :value="lastRequest" label="POST /search" :rows="8" />
        </div>
      </template>
    </section>

    <!-- outside the search form: a form cannot contain another one -->
    <SchemaEditorDialog v-if="editor" :action="editor.action" :source="editor.source" @close="editor = null" />
  </div>
</template>
