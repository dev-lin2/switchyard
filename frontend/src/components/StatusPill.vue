<script setup lang="ts">
import { computed } from 'vue'
import { statusLabel } from '../util'

const props = defineProps<{ status: string }>()
const tone = computed(() => {
  if (['ok', 'succeeded', 'Active'].includes(props.status)) return 'good'
  if (['queued', 'running', 'cancelling', 'truncated'].includes(props.status)) return 'warn'
  if (['cancelled', 'Off', 'Revoked'].includes(props.status)) return ''
  return 'bad'
})
</script>

<template><span class="pill" :class="tone">{{ statusLabel(status) }}</span></template>
