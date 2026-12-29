<script setup lang="ts">
import { X } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted, useId, useTemplateRef } from 'vue'

// Shared popup frame: title bar, scrolling content, optional `footer` slot.
// Render the component that uses it with `v-if`: it opens when mounted, and emits `close` once it has faded out.
const props = defineProps<{
  title: string
  closeOnClickOutside?: boolean
  /** Asked before the user closes it (close button, Esc, click outside); false keeps it open. */
  mayClose?: () => boolean
}>()
const emit = defineEmits<{ close: [] }>()

const FADE_MS = 200 // as in the style below

const titleId = useId()
const dialog = useTemplateRef<HTMLDialogElement>('dialog')

onMounted(() => {
  dialog.value?.showModal()
  document.addEventListener('keydown', onKeyDown)
})
onBeforeUnmount(() => document.removeEventListener('keydown', onKeyDown))

/** Close it as the user would: `mayClose` can refuse. */
function requestClose() {
  if (dialog.value?.open && (props.mayClose?.() ?? true)) close()
}

/** Close it without asking. */
function close() {
  dialog.value?.close()
}

defineExpose({ close, requestClose })

// Esc is handled here and not only in `cancel`: Chrome closes a dialog on the second Esc in a row,
// even if `cancel` was prevented.
function onKeyDown(event: KeyboardEvent) {
  if (event.key !== 'Escape' || event.isComposing || !dialog.value?.open) return
  event.preventDefault()
  if (!event.repeat) requestClose()
}

// Close on a click outside, but not when a text selection started inside ends there.
// The dialog has no padding of its own, so an event on the element itself is outside the content.
let pressedOutside = false
function onMouseDown(event: MouseEvent) {
  pressedOutside = event.target === dialog.value
}
function onClick(event: MouseEvent) {
  if (props.closeOnClickOutside && pressedOutside && event.target === dialog.value) requestClose()
}

// The parent removes this component on `close`: wait until it has faded out.
function onClose() {
  setTimeout(() => emit('close'), FADE_MS)
}
</script>

<template>
  <!-- `cancel`: other ways to dismiss a dialog, e.g. the back gesture on Android -->
  <dialog
    ref="dialog"
    class="m-auto w-full max-w-3xl rounded-lg bg-white text-slate-900 shadow-xl"
    :aria-labelledby="titleId"
    @cancel.self.prevent="requestClose"
    @close="onClose"
    @mousedown="onMouseDown"
    @click="onClick"
  >
    <div class="flex h-[85vh] flex-col">
      <header class="flex items-center justify-between border-b border-slate-200 px-5 py-3">
        <h2 :id="titleId" class="font-semibold">{{ title }}</h2>
        <button type="button" class="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Close" @click="requestClose">
          <X class="size-5" aria-hidden="true" />
        </button>
      </header>

      <div class="grow overflow-y-auto overscroll-contain p-5 text-sm">
        <slot />
      </div>

      <footer v-if="$slots.footer" class="border-t border-slate-200 px-5 py-3">
        <slot name="footer" />
      </footer>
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
