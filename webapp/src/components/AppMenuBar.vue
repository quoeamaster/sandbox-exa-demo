<script setup lang="ts">
import { Telescope } from 'lucide-vue-next'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

// Built from the route table: every route with `meta.menu` gets an entry (see router/index.ts).
const router = useRouter()
// transform the route table into a list of menu entries, sorted by `meta.menu.order`
// - routes that does not have `meta.menu` are ignored
// - the menu entries are copied to the route root level (simplified the structure)
const entries = computed(() =>
  router
    .getRoutes()
    .filter((route) => route.meta.menu)
    .map((route) => ({ path: route.path, ...route.meta.menu! }))
    .sort((a, b) => a.order - b.order),
)
</script>

<template>
  <header class="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
    <nav class="mx-auto flex h-14 max-w-4xl items-center gap-6 px-4" aria-label="Main">
      <!-- the `telescope` icon is used as a logo for this demo app, click on it goes to `HomeView.vue` -->
      <RouterLink to="/" class="flex items-center gap-2 font-semibold text-slate-900">
        <Telescope class="size-5 text-indigo-600" aria-hidden="true" />
        <span>Exa demo</span>
      </RouterLink>

      <!-- list of menu entries (using html `list` to present) -->
      <ul class="flex items-center gap-1">
        <li v-for="entry in entries" :key="entry.path">
          <RouterLink
            :to="entry.path"
            class="flex items-center gap-2 rounded-md px-3 py-1.5 text-sm font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
            exact-active-class="!bg-indigo-50 !text-indigo-700"
          >
            <!-- showing the lucide icon here -->
            <component :is="entry.icon" class="size-4" aria-hidden="true" />
            <span>{{ entry.label }}</span>
          </RouterLink>
        </li>
      </ul>
    </nav>
  </header>
</template>
