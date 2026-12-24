<script setup lang="ts">
import { Check, Copy } from 'lucide-vue-next'
import { computed, ref, useTemplateRef } from 'vue'

// Read-only, selectable, scrollable view of a value as pretty JSON (strings are shown as is).
const props = withDefaults(defineProps<{ value: unknown; label: string; rows?: number }>(), { rows: 18 })

// make sure the value is a string; in case the value is non `string` typed convert it at very best to json -> JSON.stringify it with indentation
const text = computed(() => (typeof props.value === 'string' ? props.value : JSON.stringify(props.value, null, 2)))
const box = useTemplateRef<HTMLTextAreaElement>('box')
const copied = ref(false)

async function copy() {
  try {
    await navigator.clipboard.writeText(text.value)
  } catch {
    // clipboard API needs a secure context (https or localhost): fall back to select + copy
    box.value?.select()
    document.execCommand('copy')
  }
  copied.value = true
  // reset state back to "copied = false" after a short delay (1.5s around)
  setTimeout(() => (copied.value = false), 1500)
}
</script>

<template>
  <div class="space-y-1">
    <div class="flex items-center justify-between">
      <span class="text-xs font-medium uppercase tracking-wide text-slate-500">{{ label }}</span>
      <button
        type="button"
        class="flex items-center gap-1 rounded px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
        @click="copy"
      >
      <!-- label and icon depends on the state of `copied` -->
        <component :is="copied ? Check : Copy" class="size-3.5" aria-hidden="true" />
        {{ copied ? 'Copied' : 'Copy' }}
      </button>
    </div>
    <textarea
      ref="box"
      readonly
      :rows="rows"
      :value="text"
      :aria-label="label"
      spellcheck="false"
      class="block w-full resize-y rounded-md border border-slate-300 bg-slate-900 p-3 font-mono text-xs leading-relaxed text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
    />
  </div>
</template>
