<script lang="ts">
/** Line icons on a 24 grid. */
const icons = {
  chat: 'M4 5h16v11H10l-5 4v-4H4z',
  scan: 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 10h8M8 14h5',
  overview: 'M4 19h16M7 15v-4M12 15V6M17 15v-7',
  endpoints: 'M3 7h18M3 17h5c5 0 3-10 8-10M12 17h9',
  agents: 'M6 9h12v10H6zM12 9V5M9.5 13.5v1M14.5 13.5v1M3 13v3M21 13v3',
  logs: 'M5 6h14M5 12h14M5 18h9',
  access: 'M14.5 9.5a4 4 0 1 0-3.6 4L13 15.500h2v2h2v2h3v-3l-5.700-5.700',
  settings: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4',
  guide: 'M12 7c-2-1.700-5-2-8-2v13c3 0 6 .3 8 2 2-1.700 5-2 8-2V5c-3 0-6 .3-8 2zM12 7v13',
  light: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 3v1.500M12 19.500V21M3 12h1.500M19.500 12H21M5.600 5.600l1 1M17.400 17.400l1 1M5.600 18.400l1-1M17.400 6.600l1-1',
  dark: 'M19 14.500A7.500 7.500 0 0 1 9.500 5a7.500 7.500 0 1 0 9.500 9.500',
  system: 'M4 5h16v11H4zM9 20h6M12 16v4',
  signout: 'M10 4H5v16h5M14 8l4 4-4 4M18 12H9',
  menu: 'M4 7h16M4 12h16M4 17h16',
  file: 'M7 3h7l4 4v14H7zM14 3v4h4',
}
export type IconName = keyof typeof icons
</script>

<script setup lang="ts">
withDefaults(defineProps<{ name: IconName; size?: number }>(), { size: 20 })
</script>

<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="icons[name]" /></svg>
</template>

<style scoped>svg { flex: none; }</style>
