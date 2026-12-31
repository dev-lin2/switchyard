<script setup lang="ts">
import BufferStop from './BufferStop.vue'
defineProps<{ title: string }>()
</script>

<template>
  <div class="empty"><BufferStop /><h3>{{ title }}</h3><p class="muted"><slot /></p></div>
</template>

<style scoped>
.empty { padding: 32px 20px; display: grid; gap: 6px; justify-items: start; }
.empty h3 { margin-top: 6px; }
.empty p { max-width: 56ch; }
</style>
