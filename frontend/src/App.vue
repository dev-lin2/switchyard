<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, isAdmin, session } from './api'
import Icon, { type IconName } from './components/Icon.vue'
import Logo from './components/Logo.vue'
import { setTheme, theme, themes } from './theme'
import { tools } from './tools'

const pages: { name: string; path: string; icon: IconName; admin?: boolean }[] = [
  { name: 'Overview', path: '/', icon: 'overview' },
  { name: 'Endpoints', path: '/endpoints', icon: 'endpoints' },
  { name: 'Agents', path: '/agents', icon: 'agents' },
  { name: 'Request logs', path: '/logs', icon: 'logs' },
  { name: 'Access', path: '/access', icon: 'access', admin: true },
  { name: 'Settings', path: '/settings', icon: 'settings' },
]
const groups = computed(() => [
  { name: 'Tools', links: tools },
  { name: 'Manage', links: pages.filter((p) => !p.admin || isAdmin()) },
])
const route = useRoute()
const isHere = (path: string) => (path === '/' ? route.path === '/' : route.path.startsWith(path) || (path === '/agents' && route.path.startsWith('/runs')))

const open = ref(false)  // The menu on small screens
watch(() => route.path, () => { open.value = false })

const nextTheme = computed(() => themes[(themes.findIndex((t) => t.id === theme.value) + 1) % themes.length])
const themeLabel = computed(() => themes.find((t) => t.id === theme.value)!.label)

async function signOut() {
  await api('POST', '/auth/logout').catch(() => null)
  session.user = null
}
</script>

<template>
  <div v-if="session.user" class="layout">
    <aside class="side" :class="{ open }">
      <div class="brand"><Logo />Switchyard
        <button class="icon menu" :aria-expanded="open" aria-label="Menu" @click="open = !open"><Icon name="menu" /></button></div>
      <nav aria-label="Main">
        <template v-for="g in groups" :key="g.name">
          <p class="group">{{ g.name }}</p>
          <RouterLink v-for="l in g.links" :key="l.path" :to="l.path" :class="{ here: isHere(l.path) }"><Icon :name="l.icon" />{{ l.name }}</RouterLink>
        </template>
        <p class="group">Help</p>
        <a href="/guide/" target="_blank"><Icon name="guide" />Guide</a>
      </nav>
      <div class="account">
        <div class="who"><span :title="session.user.email">{{ session.user.email }}</span>{{ isAdmin() ? 'Admin' : 'Viewer' }}</div>
        <button class="icon" :title="`Theme: ${themeLabel}. Click for: ${nextTheme.label}`" :aria-label="`Theme: ${themeLabel}. Change to: ${nextTheme.label}`" @click="setTheme(nextTheme.id)"><Icon :name="theme" /></button>
        <button class="icon" title="Sign out" aria-label="Sign out" @click="signOut"><Icon name="signout" /></button>
      </div>
    </aside>
    <main :class="{ full: $route.meta.full }"><RouterView /></main>
  </div>
  <RouterView v-else-if="$route.meta.public" />
</template>
