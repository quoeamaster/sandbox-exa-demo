<script setup lang="ts">
import { LoaderCircle, X } from 'lucide-vue-next'
import { onMounted, ref, useTemplateRef } from 'vue'

import { getStoredRecord } from '../api/reports'
import type { StoredRecord } from '../types/reports'
import JsonViewer from './JsonViewer.vue'

// Everything stored in SQLite about one search. Render it with `v-if`: it opens when mounted.
const props = defineProps<{ reportId: number }>()
const emit = defineEmits<{ close: [] }>()

const FADE_MS = 200 // as in the style below
const JSON_FIELDS = ['request_json', 'response_json']

const dialog = useTemplateRef<HTMLDialogElement>('dialog')
const record = ref<StoredRecord | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  dialog.value?.showModal()
  const result = await getStoredRecord(props.reportId)
  if (result.ok) record.value = result.data
  else error.value = result.message
})

// Close on a click outside, but not when a text selection started inside ends there.
// The dialog has no padding of its own, so an event on the element itself is outside the content.
let pressedOutside = false
function onMouseDown(event: MouseEvent) {
  pressedOutside = event.target === dialog.value
}
function onClick(event: MouseEvent) {
  if (pressedOutside && event.target === dialog.value) dialog.value?.close()
}

// The parent removes this component on `close`: wait until it has faded out.
function onClose() {
  setTimeout(() => emit('close'), FADE_MS)
}

function parseJson(value: string | number | null): unknown {
  try {
    return JSON.parse(String(value))
  } catch {
    return value // not valid JSON: show it as stored
  }
}
</script>

<template>
  <!-- `close` also fires for Esc -->
  <dialog
    ref="dialog"
    class="m-auto w-full max-w-3xl rounded-lg bg-white text-slate-900 shadow-xl"
    aria-labelledby="record-title"
    @close="onClose"
    @mousedown="onMouseDown"
    @click="onClick"
  >
    <div class="flex h-[85vh] flex-col">
      <header class="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <h2 id="record-title" class="font-semibold">Stored record {{ reportId }}</h2>
        <button type="button" class="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Close" @click="dialog?.close()">
          <X class="size-5" aria-hidden="true" />
        </button>
      </header>

      <div class="overflow-y-auto overscroll-contain p-5 text-sm">
        <p v-if="error" class="rounded-md bg-red-50 px-3 py-2 text-red-800">Could not load the record: {{ error }}</p>
        <p v-else-if="!record" class="flex items-center gap-2 text-slate-600">
          <LoaderCircle class="size-4 animate-spin" aria-hidden="true" /> Loading…
        </p>
        <table v-else class="w-full table-fixed">
          <tbody class="divide-y divide-slate-200">
            <tr v-for="(value, field) in record" :key="field" class="align-top">
              <th scope="row" class="w-36 py-2 pr-4 text-left font-mono text-xs leading-5 font-medium text-slate-500">
                {{ field }}
              </th>
              <td class="py-2 break-words">
                <JsonViewer v-if="JSON_FIELDS.includes(field)" :value="parseJson(value)" :label="field" :rows="12" />
                <span v-else-if="value === null" class="text-slate-400">null</span>
                <template v-else>{{ value }}</template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
/* Fades in and out. `display` and `overlay` keep the closed dialog on screen until it has faded. */
dialog,
dialog::backdrop {
  opacity: 0;
  transition:
    opacity 200ms ease-out,
    transform 200ms ease-out,
    display 200ms allow-discrete,
    overlay 200ms allow-discrete;
}
dialog {
  transform: translateY(0.5rem);
}
dialog::backdrop {
  background: rgb(15 23 42 / 0.35);
}
dialog[open],
dialog[open]::backdrop {
  opacity: 1;
  transform: none;
}
/* where the fade-in starts */
@starting-style {
  dialog[open],
  dialog[open]::backdrop {
    opacity: 0;
  }
  dialog[open] {
    transform: translateY(0.5rem);
  }
}
/* no movement for users who asked their system for less motion; the fade stays */
@media (prefers-reduced-motion: reduce) {
  dialog {
    transform: none !important;
  }
}
</style>
