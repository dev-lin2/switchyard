<script lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

/** The open tab lives in the address, so it can be linked to and survives a refresh. */
export function useTab<T extends string>(ids: readonly T[]) {
  const route = useRoute()
  return computed(() => ids.find((id) => id === route.query.tab) ?? ids[0])
}
</script>

<script setup lang="ts">
defineProps<{ tabs: { id: string; label: string; count?: number }[]; current: string; label: string }>()
</script>

<template>
  <nav class="tabs" :aria-label="label">
    <RouterLink v-for="t in tabs" :key="t.id" :to="{ query: { tab: t.id } }" replace :aria-current="t.id === current ? 'page' : undefined">
      {{ t.label }}<span v-if="t.count != null" class="num count">{{ t.count }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
.tabs { display: flex; gap: 24px; border-bottom: 1px solid var(--line); overflow: auto hidden; }
.tabs a { padding: 8px 0 10px; color: var(--muted); text-decoration: none; font-weight: 550; white-space: nowrap; }
.tabs a:hover { color: var(--text); }
.tabs a[aria-current] { color: var(--text); box-shadow: inset 0 -3px var(--route); }
.count { margin-left: 7px; color: var(--muted); font-weight: 400; }
</style>
