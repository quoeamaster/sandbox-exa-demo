<script setup lang="ts">
import { Download, LoaderCircle } from 'lucide-vue-next'
import { ref } from 'vue'

import { getReportPdf } from '../api/reports'

// `iconOnly` is for lists: no label, and the error is left to the parent, which has the room to show it.
const props = defineProps<{ reportId: number; iconOnly?: boolean }>()
const emit = defineEmits<{ error: [message: string | null] }>()

const downloading = ref(false)
const error = ref<string | null>(null)

// Fetched by script, not through a plain link: a failed download then shows a message on the page.
async function download() {
  downloading.value = true
  setError(null)
  const result = await getReportPdf(props.reportId)
  downloading.value = false
  if (result.ok) save(result.data.blob, result.data.filename)
  else setError(result.message)
}

function setError(message: string | null) {
  error.value = message
  emit('error', message)
}

/** Let the browser save the blob: click a temporary link to it. */
function save(blob: Blob, filename: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = filename
  link.click()
  // not at once: some browsers start reading the blob only after the click has returned
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
}
</script>

<template>
  <div class="space-y-1">
    <button
      type="button"
      :class="iconOnly ? 'btn-icon' : 'btn btn-secondary'"
      :title="iconOnly ? 'Download report' : undefined"
      :disabled="downloading"
      @click="download"
    >
      <LoaderCircle v-if="downloading" class="size-4 animate-spin" aria-hidden="true" />
      <Download v-else class="size-4" aria-hidden="true" />
      <span :class="{ 'sr-only': iconOnly }">{{ downloading ? 'Downloading…' : 'Download report' }}</span>
    </button>
    <p v-if="error && !iconOnly" class="text-red-600">Download failed: {{ error }}</p>
  </div>
</template>
