<script setup lang="ts">
/** One line opening into many: the yard behind the sign-in form. */
const rows = [-4, -3, -2, -1, 0, 1, 2, 3, 4]
const track = (row: number) => {
  const start = 210 - Math.abs(row) * 34
  const y = 300 + row * 58
  return `M-20 300H${start}c${60 + Math.abs(row) * 14} 0 ${40 + Math.abs(row) * 10} ${y - 300} ${120 + Math.abs(row) * 26} ${y - 300}H820`
}
</script>

<template>
  <svg viewBox="0 0 800 600" preserveAspectRatio="xMidYMid slice" fill="none" stroke-linecap="round" aria-hidden="true">
    <path v-for="r in rows" :key="r" :d="track(r)" class="track" />
    <path :d="track(2)" class="route" pathLength="1" />
  </svg>
</template>

<style scoped>
.track { stroke: #2b5f80; stroke-width: 5; }
.route { stroke: var(--route); stroke-width: 6; stroke-dasharray: 1; animation: run 1.4s cubic-bezier(0.5, 0, 0.2, 1) both; }
@keyframes run { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
@media (prefers-reduced-motion: reduce) { .route { animation: none; } }
</style>
