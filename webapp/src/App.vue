<script setup lang="ts">
import AppMenuBar from './components/AppMenuBar.vue'
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <AppMenuBar />
    <main class="mx-auto w-full max-w-4xl px-4 py-8">
      <RouterView />
    </main>
  </div>
</template>
