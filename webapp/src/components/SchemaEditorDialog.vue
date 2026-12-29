<script setup lang="ts">
import { CircleAlert, LoaderCircle, Save } from 'lucide-vue-next'
import { computed, reactive, ref, useTemplateRef } from 'vue'

import { isUnconfirmed, useSearchStore } from '../stores/search'
import { SCHEMA_DESCRIPTION_MAX, SCHEMA_NAME_MAX, type Mode, type SchemaInfo } from '../types/search'
import ModalDialog from './ModalDialog.vue'

// Create, copy or edit an output schema. Render it with `v-if`: it opens when mounted.
const props = defineProps<{
  action: 'new' | 'copy' | 'edit'
  /** The schema to copy or edit; null for a new one. */
  source: SchemaInfo | null
}>()
const emit = defineEmits<{ close: [] }>()

const COPY_SUFFIX = '_copy'
const STARTER_EXAMPLE = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'Summary of the findings, at most 300 words.' },
    items: {
      type: 'array',
      items: {
        type: 'object',
        properties: { name: { type: 'string' }, url: { type: 'string' } },
        required: ['name', 'url'],
      },
    },
  },
  required: ['summary', 'items'],
}

const store = useSearchStore()
const modal = useTemplateRef<InstanceType<typeof ModalDialog>>('modal')

// `source` does not change while the popup is open, even if the list is loaded again
const { action, source } = props
const editedId = action === 'edit' ? (source?.id ?? null) : null

function initialName() {
  if (!source) return ''
  return action === 'copy' ? source.name.slice(0, SCHEMA_NAME_MAX - COPY_SUFFIX.length) + COPY_SUFFIX : source.name
}

const initial = {
  name: initialName(),
  description: source?.description ?? '',
  mode: source?.recommended_mode ?? ('auto' as Mode),
  json: JSON.stringify(source?.schema ?? STARTER_EXAMPLE, null, 2),
}
const form = reactive({ ...initial })

const title = computed(() => {
  if (action === 'edit') return `Edit schema #${editedId}`
  if (!source) return 'New schema'
  return `New schema, copied from ${source.id === null ? source.name : `#${source.id}`}`
})

/** The browser's message about a syntax error. The structure is checked by `search` on Save. */
const syntaxError = computed(() => {
  try {
    JSON.parse(form.json)
    return null
  } catch (error) {
    return (error as Error).message
  }
})

const saving = ref(false)
const saveError = ref<string | null>(null)
const unconfirmed = ref(false)

const canSave = computed(
  () => !saving.value && !syntaxError.value && Boolean(form.name.trim()) && Boolean(form.description.trim()),
)

async function save() {
  if (!canSave.value) return
  saving.value = true
  saveError.value = null
  unconfirmed.value = false
  const result = await store.saveSchema(editedId, {
    name: form.name.trim(),
    description: form.description.trim(),
    recommended_mode: form.mode,
    schema: JSON.parse(form.json),
  })
  saving.value = false
  if (result.ok) {
    modal.value?.close()
  } else {
    saveError.value = result.message
    unconfirmed.value = isUnconfirmed(result.status)
  }
}

function mayClose() {
  if (saving.value) return false
  const changed = (Object.keys(initial) as (keyof typeof initial)[]).some((field) => form[field] !== initial[field])
  return !changed || window.confirm('Discard your changes to this schema?')
}
</script>

<template>
  <ModalDialog ref="modal" :title="title" :may-close="mayClose" @close="emit('close')">
    <form id="schema-form" @submit.prevent="save">
      <fieldset class="min-w-0 space-y-4" :disabled="saving">
        <div>
          <label for="schema-name" class="form-label">Name</label>
          <input
            id="schema-name"
            v-model="form.name"
            type="text"
            class="form-field"
            :maxlength="SCHEMA_NAME_MAX"
            placeholder="e.g. company_funding"
            autocomplete="off"
            autofocus
          />
        </div>

        <div>
          <label for="schema-description" class="form-label">Description</label>
          <input
            id="schema-description"
            v-model="form.description"
            type="text"
            class="form-field"
            :maxlength="SCHEMA_DESCRIPTION_MAX"
            placeholder="e.g. Funding per company"
            autocomplete="off"
          />
        </div>

        <div>
          <label for="schema-mode" class="form-label">Recommended mode</label>
          <select id="schema-mode" v-model="form.mode" class="form-field">
            <option value="auto">auto</option>
            <option value="deep">deep</option>
          </select>
        </div>

        <div>
          <label for="schema-json" class="form-label">Schema (JSON)</label>
          <textarea
            id="schema-json"
            v-model="form.json"
            rows="16"
            class="form-field font-mono text-xs leading-relaxed"
            spellcheck="false"
            autocapitalize="off"
            :aria-invalid="syntaxError !== null"
            aria-describedby="schema-json-error schema-json-help"
          />
          <p id="schema-json-error" class="text-xs text-red-600" aria-live="polite">
            <span v-if="syntaxError" class="mt-1 block break-words">Invalid JSON: {{ syntaxError }}</span>
          </p>
          <p id="schema-json-help" class="mt-1 text-xs text-slate-500">
            At most 10 top-level fields and one nested object level. A <code>description</code> tells Exa what to put in
            a field; a <code>url</code> field gives the report its source links.
          </p>
        </div>
      </fieldset>
    </form>

    <template #footer>
      <div v-if="saveError" class="mb-3 flex items-start gap-2 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
        <CircleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <div class="min-w-0 break-words">
          <p class="whitespace-pre-line">Could not save the schema: {{ saveError }}</p>
          <p v-if="unconfirmed">It may have been saved anyway: check the list before you save again.</p>
        </div>
      </div>
      <div class="flex justify-end gap-3">
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="modal?.requestClose()">Cancel</button>
        <button type="submit" form="schema-form" class="btn btn-primary" :disabled="!canSave">
          <LoaderCircle v-if="saving" class="size-4 animate-spin" aria-hidden="true" />
          <Save v-else class="size-4" aria-hidden="true" />
          {{ saving ? 'Saving…' : 'Save' }}
        </button>
      </div>
    </template>
  </ModalDialog>
</template>
