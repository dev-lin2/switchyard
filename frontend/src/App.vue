<script setup lang="ts">
import { api, isAdmin, session } from './api'
import { tools } from './tools'

async function signOut() {
  await api('POST', '/auth/logout').catch(() => null)
  session.user = null
}
</script>

<template>
  <div v-if="session.user" class="layout">
    <aside class="side">
      <div class="brand">Switchyard</div>
      <nav aria-label="Main">
        <p class="group">Tools</p>
        <RouterLink v-for="t in tools" :key="t.path" :to="t.path" :class="{ 'router-link-exact-active': $route.path.startsWith(t.path) }">{{ t.name }}</RouterLink>
        <p class="group">Manage</p>
        <RouterLink to="/">Health</RouterLink>
        <RouterLink to="/endpoints">Endpoints</RouterLink>
        <RouterLink to="/agents">Agents</RouterLink>
        <RouterLink to="/logs">Request logs</RouterLink>
        <RouterLink v-if="isAdmin()" to="/access">Access</RouterLink>
        <RouterLink to="/settings">Settings</RouterLink>
      </nav>
      <div class="account">
        <span>{{ session.user.email }}<br />{{ isAdmin() ? 'Admin' : 'Viewer' }}</span>
        <button class="small" @click="signOut">Sign out</button>
      </div>
    </aside>
    <main :class="{ full: $route.meta.full }"><RouterView /></main>
  </div>
  <RouterView v-else-if="$route.meta.public" />
</template>
