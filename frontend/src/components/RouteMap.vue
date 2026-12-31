<script setup lang="ts">
import { computed } from 'vue'
import type { Endpoint, Model, Provider } from '../api'
import { taskLabel } from '../util'

const props = defineProps<{ endpoints: Endpoint[]; models: Model[]; servers: Provider[]; loaded: string[]; down: number[] }>()
const ROW = 60

// Tasks first, so lines cross as little as possible. Models without a task sit below, in a siding.
const tasks = computed(() => props.endpoints)
const shownModels = computed(() => {
  const used = props.endpoints.map((e) => e.model_id).filter((id) => id !== null)
  const rank = (m: Model) => (used.includes(m.id) ? used.indexOf(m.id) : 99)
  return props.models.filter((m) => m.enabled || used.includes(m.id)).sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name))
})
const height = computed(() => Math.max(tasks.value.length, shownModels.value.length, props.servers.length) * ROW)
const y = (index: number) => index * ROW + ROW / 2
const curve = (from: number, to: number) => `M0 ${from}C50 ${from} 50 ${to} 100 ${to}`

const modelOf = (e: Endpoint) => props.models.find((m) => m.id === e.model_id)
const serverOf = (m?: Model) => props.servers.find((s) => s.id === m?.provider_id)
const isLoaded = (m: Model) => props.loaded.includes(m.name) || props.loaded.includes(`${m.name}:latest`)
const isDown = (s?: Provider) => !s || !s.enabled || props.down.includes(s.id)
const isOpen = (e: Endpoint) => { const m = modelOf(e); return e.enabled && !!m?.enabled && !isDown(serverOf(m)) }
const isBroken = (e: Endpoint) => e.enabled && !isOpen(e)
const taskNote = (e: Endpoint) => {
  if (!e.enabled) return 'Turned off'
  const m = modelOf(e)
  if (!m) return 'No model chosen'
  if (!m.enabled) return `${m.name} is off`
  return isDown(serverOf(m)) ? 'Server not reachable' : 'Ready'
}

const taskLines = computed(() => tasks.value.flatMap((e, i) => {
  const to = shownModels.value.findIndex((m) => m.id === e.model_id)
  return to < 0 ? [] : [{ key: e.task, d: curve(y(i), y(to)), open: isOpen(e) }]
}))
const stops = computed(() => tasks.value.flatMap((e, i) => (modelOf(e) ? [] : [{ key: e.task, y: y(i), broken: isBroken(e) }])))
const modelLines = computed(() => shownModels.value.flatMap((m, i) => {
  const to = props.servers.findIndex((s) => s.id === m.provider_id)
  const open = tasks.value.some((e) => e.model_id === m.id && isOpen(e))
  return to < 0 ? [] : [{ key: m.id, d: curve(y(i), y(to)), open }]
}).sort((a, b) => Number(a.open) - Number(b.open)))
</script>

<template>
  <div class="map">
    <div class="heads muted small"><span>Task</span><span /><span>Model</span><span /><span>Server</span></div>
    <div class="yard" :style="{ height: `${height}px` }">
      <ul>
        <li v-for="e in tasks" :key="e.task"><RouterLink to="/endpoints?tab=tasks"><strong>{{ taskLabel(e.task) }}</strong>
          <span class="small" :class="isBroken(e) ? 'problem' : 'muted'">{{ taskNote(e) }}<span class="reader"><template v-if="modelOf(e)">, answered by {{ modelOf(e)!.name }}</template></span></span></RouterLink></li>
      </ul>
      <svg :viewBox="`0 0 100 ${height}`" preserveAspectRatio="none" aria-hidden="true">
        <path v-for="l in taskLines" :key="l.key" :d="l.d" :class="{ open: l.open }" />
        <template v-for="s in stops" :key="s.key"><path :d="`M0 ${s.y}H26`" /><path class="stop" :class="{ broken: s.broken }" :d="`M27 ${s.y - 10}V${s.y + 10}`" /></template>
      </svg>
      <ul>
        <li v-for="m in shownModels" :key="m.id"><RouterLink to="/endpoints?tab=models"><strong>{{ m.name }}</strong>
          <span class="small muted"><i v-if="isLoaded(m)" class="lamp" />{{ isLoaded(m) ? 'In memory' : m.enabled ? 'Loads when needed' : 'Off' }}</span></RouterLink></li>
      </ul>
      <svg :viewBox="`0 0 100 ${height}`" preserveAspectRatio="none" aria-hidden="true">
        <path v-for="l in modelLines" :key="l.key" :d="l.d" :class="{ open: l.open }" />
      </svg>
      <ul>
        <li v-for="s in servers" :key="s.id"><RouterLink to="/endpoints?tab=servers"><strong>{{ s.name }}</strong>
          <span class="small" :class="s.enabled && isDown(s) ? 'problem' : 'muted'">{{ !s.enabled ? 'Off' : isDown(s) ? 'Not reachable' : 'Connected' }}</span></RouterLink></li>
      </ul>
    </div>
    <ul class="narrow">
      <li v-for="e in tasks" :key="e.task"><strong>{{ taskLabel(e.task) }}</strong><span>{{ modelOf(e)?.name ?? '' }}</span>
        <span class="small" :class="isBroken(e) ? 'problem' : 'muted'">{{ taskNote(e) }}</span></li>
    </ul>
  </div>
</template>

<style scoped>
.map { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 16px 20px 12px; }
.heads, .yard { display: grid; grid-template-columns: minmax(130px, 1.1fr) minmax(48px, 1fr) minmax(130px, 1.2fr) minmax(48px, 1fr) minmax(110px, 1fr); }
.heads { padding-bottom: 6px; }
.yard { grid-template-rows: 100%; }
ul { list-style: none; margin: 0; padding: 0; min-width: 0; }
.yard li { height: 60px; display: flex; align-items: center; }
.yard a { display: grid; min-width: 0; width: 100%; padding: 5px 10px; border-radius: 4px; color: inherit; text-decoration: none; line-height: 1.35; }
.yard a:hover { background: var(--sunken); }
.yard ul:first-child a { margin-left: -10px; }
.yard strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.yard svg { width: 100%; height: 100%; overflow: visible; }
.yard path { fill: none; stroke: var(--line); stroke-width: 4; stroke-linecap: round; vector-effect: non-scaling-stroke; }
.yard path.open { stroke: var(--route); }
.yard path.stop { stroke-width: 5; }
.yard path.stop.broken { stroke: var(--bad); }
.problem { color: var(--bad); }
.lamp { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: var(--good); margin-right: 6px; }
.reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.narrow { display: none; }
@media (max-width: 680px) {
  .heads, .yard { display: none; }
  .narrow { display: grid; gap: 12px; }
  .narrow li { display: grid; }
}
</style>
