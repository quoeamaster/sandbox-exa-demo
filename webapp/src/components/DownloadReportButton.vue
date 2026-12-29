<script setup lang="ts">
import { Download, LoaderCircle } from 'lucide-vue-next'
import { ref } from 'vue'

import { getReportPdf } from '../api/reports'

const props = defineProps<{ reportId: number }>()

const downloading = ref(false)
const error = ref<string | null>(null)

// Fetched by script, not through a plain link: a failed download then shows a message on the page.
async function download() {
  downloading.value = true
  error.value = null
  const result = await getReportPdf(props.reportId)
  downloading.value = false
  if (result.ok) save(result.data.blob, result.data.filename)
  else error.value = result.message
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
    <button type="button" class="btn btn-secondary" :disabled="downloading" @click="download">
      <LoaderCircle v-if="downloading" class="size-4 animate-spin" aria-hidden="true" />
      <Download v-else class="size-4" aria-hidden="true" />
      {{ downloading ? 'Downloading…' : 'Download report' }}
    </button>
    <p v-if="error" class="text-red-600">Download failed: {{ error }}</p>
  </div>
</template>
