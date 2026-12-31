<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ status: string }>()
const tone = computed(() => {
  if (['ok', 'succeeded', 'Active'].includes(props.status)) return 'good'
  if (['queued', 'running', 'cancelling', 'truncated'].includes(props.status)) return 'warn'
  if (['cancelled', 'Off', 'Revoked'].includes(props.status)) return ''
  return 'bad'
})
const label = computed(() => {
  const text = props.status.replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
})
</script>

<template><span class="pill" :class="tone">{{ label }}</span></template>
