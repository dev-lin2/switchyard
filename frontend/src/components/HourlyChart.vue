<script setup lang="ts">
import { computed, ref } from 'vue'

export interface Hour { start: string; total: number; problems: number }
const props = defineProps<{ hours: Hour[] }>()
const active = ref<number | null>(null)

const top = computed(() => {
  const max = Math.max(...props.hours.map((h) => h.total), 1)
  const step = 10 ** Math.floor(Math.log10(max))
  return Math.max([1, 2, 5, 10].map((n) => n * step).find((n) => n >= max)!, 4)
})
const share = (n: number) => `${(n / top.value) * 100}%`
const clock = (iso: string, add = 0) => new Date(new Date(iso).getTime() + add * 3_600_000).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
const span = (h: Hour) => `${clock(h.start)} to ${clock(h.start, 1)}`
</script>

<template>
  <figure>
    <figcaption class="row between"><span class="muted small">Requests each hour</span>
      <span class="row small muted legend"><span><i class="ok" />Worked or stopped by the person</span><span><i class="bad" />Problem</span></span></figcaption>
    <div class="plot" aria-hidden="true" @mouseleave="active = null">
      <span class="grid-line small muted num" style="bottom: 100%">{{ top }}</span><span class="grid-line small muted num" style="bottom: 50%">{{ top / 2 }}</span>
      <div v-for="(h, i) in hours" :key="h.start" class="hour" :class="{ dim: active !== null && active !== i }" @mouseenter="active = i">
        <span v-if="h.problems" class="bar bad" :style="{ height: share(h.problems) }" /><span v-if="h.total > h.problems" class="bar ok" :style="{ height: share(h.total - h.problems) }" />
      </div>
      <div v-if="active !== null" class="tip small" :class="{ left: active > 15 }" :style="{ '--at': `${((active + 0.5) / hours.length) * 100}%` }">
        <strong>{{ span(hours[active]) }}</strong><span class="num">{{ hours[active].total }} {{ hours[active].total === 1 ? 'request' : 'requests' }}</span><span class="num">{{ hours[active].problems }} with problems</span>
      </div>
    </div>
    <div class="axis small muted num" aria-hidden="true"><span>{{ clock(hours[0].start) }}</span><span>{{ clock(hours[12].start) }}</span><span>Now</span></div>
    <details class="small"><summary class="muted">Show as a table</summary>
      <table><thead><tr><th>Time</th><th>Requests</th><th>Problems</th></tr></thead>
        <tbody><tr v-for="h in hours.filter((x) => x.total)" :key="h.start"><td>{{ span(h) }}</td><td class="num">{{ h.total }}</td><td class="num">{{ h.problems }}</td></tr>
          <tr v-if="!hours.some((h) => h.total)"><td colspan="3" class="muted">No requests in the last 24 hours.</td></tr></tbody></table>
    </details>
  </figure>
</template>

<style scoped>
figure { margin: 0; display: grid; gap: 8px; }
figcaption { gap: 6px 16px; }
.legend { gap: 16px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; }
.ok { background: var(--chart-ok); }
.bad { background: var(--chart-bad); }
.plot { position: relative; height: 150px; margin-top: 14px; display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; border-bottom: 1px solid var(--line); padding-left: 30px; }
.grid-line { position: absolute; left: 0; right: 0; border-bottom: 1px solid var(--line); line-height: 1; padding-bottom: 3px; opacity: 0.75; pointer-events: none; }
.hour { position: relative; display: flex; flex-direction: column-reverse; gap: 2px; padding: 0 12%; }
.bar { display: block; width: 100%; max-width: 22px; margin: 0 auto; min-height: 3px; }
.bar:last-child { border-radius: 4px 4px 0 0; }
.dim .bar { opacity: 0.4; }
.tip { position: absolute; bottom: 60%; left: var(--at); margin-left: 14px; display: grid; background: var(--text); color: var(--bg); border-radius: 4px; padding: 8px 12px; white-space: nowrap; pointer-events: none; z-index: 1; }
.tip.left { transform: translateX(-100%); margin-left: -6px; }
.axis { display: flex; justify-content: space-between; padding-left: 30px; }
summary { cursor: pointer; width: fit-content; }
details table { margin-top: 8px; max-width: 420px; }
details th, details td { padding: 5px 12px 5px 0; }
</style>
