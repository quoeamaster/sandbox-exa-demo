<script setup lang="ts">
import { LoaderCircle } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'

import { getStoredRecord } from '../api/reports'
import type { StoredRecord } from '../types/reports'
import JsonViewer from './JsonViewer.vue'
import ModalDialog from './ModalDialog.vue'

// Everything stored in SQLite about one search. Render it with `v-if`: it opens when mounted.
const props = defineProps<{ reportId: number }>()
const emit = defineEmits<{ close: [] }>()

const JSON_FIELDS = ['request_json', 'response_json']

const record = ref<StoredRecord | null>(null)
const error = ref<string | null>(null)

onMounted(async () => {
  const result = await getStoredRecord(props.reportId)
  if (result.ok) record.value = result.data
  else error.value = result.message
})

function parseJson(value: string | number | null): unknown {
  try {
    return JSON.parse(String(value))
  } catch {
    return value // not valid JSON: show it as stored
  }
}
</script>

<template>
  <ModalDialog :title="`Stored record ${reportId}`" close-on-click-outside @close="emit('close')">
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
  </ModalDialog>
</template>
