<script setup lang="ts">
import { CircleAlert, CircleCheck, CircleHelp, CircleX, Database, LoaderCircle, RefreshCw, Search, X } from 'lucide-vue-next'
import { computed, onMounted, reactive, ref } from 'vue'

import { getHistory } from '../api/reports'
import DownloadReportButton from '../components/DownloadReportButton.vue'
import RecordSourceDialog from '../components/RecordSourceDialog.vue'
import type { HistoryEntry } from '../types/reports'

const QUERY_SHOWN = 200 // characters of the query in the list
const HISTORY_LIMIT = 100 // as in search/app/report_client.py

const entries = ref<HistoryEntry[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const filter = ref('')
const showHelp = ref(false)
/** The record shown in the popup. */
const openedId = ref<number | null>(null)
/** Messages of failed downloads, by report id. */
const downloadErrors = reactive<Record<number, string | null>>({})

async function load() {
  loading.value = true
  error.value = null
  const result = await getHistory()
  loading.value = false
  if (result.ok) entries.value = result.data
  else error.value = result.message
}
onMounted(load)

/** Line breaks and repeated spaces count as one space, as the page shows them. */
const normalize = (text: string) => text.replace(/\s+/g, ' ').trim().toLowerCase()

const phrases = computed(() => filter.value.split(',').map(normalize).filter(Boolean))
const shown = computed(() =>
  phrases.value.length
    ? entries.value.filter((entry) => {
        const query = normalize(entry.query)
        return phrases.value.some((phrase) => query.includes(phrase))
      })
    : entries.value,
)

function shorten(query: string) {
  const characters = [...query] // whole characters: an emoji is never cut in half
  return characters.length > QUERY_SHOWN ? `${characters.slice(0, QUERY_SHOWN).join('').trimEnd()}…` : query
}

const localTime = (utc: string) => new Date(utc).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })

const failure = (entry: HistoryEntry) =>
  entry.status === 'pending' ? 'The report is not finished' : (entry.failure_reason ?? 'Unknown reason')
</script>

<template>
  <div class="space-y-6">
    <header>
      <h1 class="text-2xl font-semibold tracking-tight">History</h1>
      <p class="text-sm text-slate-600">Past searches, newest first.</p>
    </header>

    <div v-if="error" class="flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
      <CircleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <div class="space-y-2">
        <p>Could not load the history: {{ error }}</p>
        <button type="button" class="btn btn-secondary" @click="load">
          <RefreshCw class="size-4" aria-hidden="true" /> Retry
        </button>
      </div>
    </div>

    <p v-else-if="loading" class="flex items-center gap-2 text-sm text-slate-600">
      <LoaderCircle class="size-4 animate-spin" aria-hidden="true" /> Loading…
    </p>

    <p v-else-if="!entries.length" class="text-sm text-slate-600">No searches yet</p>

    <template v-else>
      <!-- filter bar -->
      <div>
        <div class="mb-1 flex items-center gap-1">
          <label for="filter" class="form-label mb-0">Filter by query · separate phrases with a comma</label>
          <button
            type="button"
            class="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
            aria-label="How the filter works"
            title="How the filter works"
            aria-controls="filter-help"
            :aria-expanded="showHelp"
            @click="showHelp = !showHelp"
          >
            <CircleHelp class="size-4" aria-hidden="true" />
          </button>
        </div>
        <div class="relative">
          <Search class="pointer-events-none absolute top-2.5 left-3 size-4 text-slate-400" aria-hidden="true" />
          <input id="filter" v-model="filter" type="text" autocomplete="off" class="form-field px-9" placeholder="e.g. eu fine, ai" />
          <button
            v-if="filter"
            type="button"
            class="absolute top-1.5 right-2 rounded p-1 text-slate-500 hover:bg-slate-100"
            aria-label="Clear the filter"
            @click="filter = ''"
          >
            <X class="size-4" aria-hidden="true" />
          </button>
        </div>

        <div v-show="showHelp" id="filter-help" class="mt-2 rounded-md border border-slate-200 bg-white p-3 text-sm text-slate-700">
          <table>
            <thead>
              <tr class="text-left text-xs text-slate-500">
                <th scope="col" class="pr-6 pb-1 font-medium">You type</th>
                <th scope="col" class="pb-1 font-medium">You get</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="py-1 pr-6"><code class="rounded bg-slate-100 px-1">eu fine</code></td>
                <td>searches containing exactly <code class="rounded bg-slate-100 px-1">eu fine</code></td>
              </tr>
              <tr>
                <td class="py-1 pr-6"><code class="rounded bg-slate-100 px-1">eu fine, ai</code></td>
                <td>
                  searches containing either <code class="rounded bg-slate-100 px-1">eu fine</code> or
                  <code class="rounded bg-slate-100 px-1">ai</code>
                </td>
              </tr>
            </tbody>
          </table>
          <p class="mt-2 text-xs text-slate-500">
            Upper and lower case make no difference. A phrase is also found inside longer words: ai also finds "email".
          </p>
        </div>

        <p v-if="phrases.length" class="mt-1 text-xs text-slate-500" aria-live="polite">
          {{ shown.length }} of {{ entries.length }} searches
        </p>
      </div>

      <!-- list -->
      <p v-if="!shown.length" class="text-sm text-slate-600">No search matches this filter</p>
      <div v-else class="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
        <table class="w-full text-sm">
          <thead class="border-b border-slate-200 text-left text-xs text-slate-500">
            <tr>
              <th scope="col" class="px-4 py-2 font-medium">Query</th>
              <th scope="col" class="w-16 px-2 py-2 text-center font-medium">Status</th>
              <th scope="col" class="w-16 px-2 py-2 text-center font-medium">Report</th>
              <th scope="col" class="w-16 px-2 py-2 text-center font-medium">Source</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200">
            <tr v-for="entry in shown" :key="entry.report_id">
              <td class="px-4 py-3">
                <p class="wrap-anywhere">{{ shorten(entry.query) }}</p>
                <time :datetime="entry.created_at" class="text-xs text-slate-500">{{ localTime(entry.created_at) }}</time>
                <p v-if="downloadErrors[entry.report_id]" class="text-red-600" role="alert">
                  Download failed: {{ downloadErrors[entry.report_id] }}
                </p>
              </td>
              <td class="px-2 py-3 text-center">
                <span class="inline-block align-middle" :title="entry.success ? 'Success' : failure(entry)">
                  <CircleCheck v-if="entry.success" class="size-5 text-emerald-600" aria-hidden="true" />
                  <CircleX v-else class="size-5 text-red-600" aria-hidden="true" />
                  <span class="sr-only">{{ entry.success ? 'Success' : `Failed: ${failure(entry)}` }}</span>
                </span>
              </td>
              <td class="px-2 py-3 text-center">
                <DownloadReportButton
                  v-if="entry.success"
                  icon-only
                  :report-id="entry.report_id"
                  @error="downloadErrors[entry.report_id] = $event"
                />
                <span v-else class="text-slate-400" :title="failure(entry)">–</span>
              </td>
              <td class="px-2 py-3 text-center">
                <button
                  type="button"
                  class="btn-icon"
                  title="Show the stored record"
                  aria-label="Show the stored record"
                  @click="openedId = entry.report_id"
                >
                  <Database class="size-4" aria-hidden="true" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="entries.length >= HISTORY_LIMIT" class="text-xs text-slate-500">
        Only the latest {{ HISTORY_LIMIT }} searches are shown.
      </p>
    </template>

    <!-- the key: another record opened during the fade-out gets a new popup -->
    <RecordSourceDialog v-if="openedId !== null" :key="openedId" :report-id="openedId" @close="openedId = null" />
  </div>
</template>
