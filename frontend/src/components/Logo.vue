<script setup lang="ts">
withDefaults(defineProps<{ size?: number }>(), { size: 28 })
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 32 32" fill="none" stroke-width="3.6" stroke-linecap="round" aria-hidden="true">
    <path class="track" d="M19 10h8M5 22h8" />
    <path class="route" d="M5 10h4c8 0 6 12 14 12h4" />
  </svg>
</template>

<style scoped>
svg { flex: none; }
.track { stroke: var(--logo-track); }
.route { stroke: var(--route); }
</style>
