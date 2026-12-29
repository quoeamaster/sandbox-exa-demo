import { History, House, SearchCode } from 'lucide-vue-next'
import type { Component } from 'vue'
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

declare module 'vue-router' {
  interface RouteMeta {
    /** Browser tab title. */
    title?: string
    /** Set to show the route in the top menu bar (sorted by `order`). */
    menu?: { label: string; icon: Component; order: number }
  }
}

// Add a view: create views/XxxView.vue and add one entry here (with `meta.menu` to list it in the menu bar).
const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: () => import('../views/HomeView.vue'),
    meta: { title: 'Home', menu: { label: 'Home', icon: House, order: 1 } },
  },
  {
    path: '/create',
    name: 'create-query',
    component: () => import('../views/CreateQueryView.vue'),
    meta: { title: 'Create query', menu: { label: 'Create query', icon: SearchCode, order: 2 } },
  },
  {
    path: '/history',
    name: 'history',
    component: () => import('../views/HistoryView.vue'),
    meta: { title: 'History', menu: { label: 'History', icon: History, order: 3 } },
  },
  // a catch-all route to redirect unknown paths to the home page (SPA fallback)
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export const router = createRouter({
  // Clean URLs (HTML5 history). Reloads work because Vite (dev) and search's SPA fallback (prod)
  // answer unknown extension-less paths with index.html.
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Exa demo` : 'Exa demo'
})
