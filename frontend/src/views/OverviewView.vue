<script setup lang="ts">
import { computed, ref } from 'vue'
import { api, type Endpoint, type Model, type Provider } from '../api'
import HourlyChart from '../components/HourlyChart.vue'
import RouteMap from '../components/RouteMap.vue'
import { bytes, duration, shortWhen, statusHelp, statusLabel, taskLabel, useAction, usePolling, when } from '../util'

const data = ref<any>(null)
const endpoints = ref<Endpoint[]>([])
const models = ref<Model[]>([])
const servers = ref<Provider[]>([])
const problems = ref<any[]>([])
const { error, run } = useAction()
usePolling(() => run(async () => {
  [data.value, endpoints.value, models.value, servers.value, problems.value] = await Promise.all([
    api('GET', '/health/overview'), api('GET', '/endpoints'), api('GET', '/models'), api('GET', '/providers'), api('GET', '/logs?result=problem'),
  ])
}), 10_000)

const down = computed<number[]>(() => data.value.providers.filter((p: any) => !p.reachable).map((p: any) => p.id))
const loaded = computed<string[]>(() => data.value.providers.flatMap((p: any) => p.loaded_models.map((m: any) => m.name)))
const memory = computed<any[]>(() => data.value.providers.flatMap((p: any) => p.loaded_models))
const percent = (used: number, total: number) => (total ? Math.round((used / total) * 100) : 0)

const attention = computed(() => {
  const list: string[] = data.value.providers.filter((p: any) => !p.reachable).map((p: any) => `${p.name}: ${p.error}`)
  if (!servers.value.some((s) => s.enabled)) list.push('No model server is turned on. Add one under Endpoints.')
  for (const e of endpoints.value.filter((x) => x.enabled)) {
    const model = models.value.find((m) => m.id === e.model_id)
    if (!model) list.push(`${taskLabel(e.task)} has no model. Choose one under Endpoints.`)
    else if (!model.enabled) list.push(`${taskLabel(e.task)} uses ${model.name}, which is turned off.`)
    else if (servers.value.some((s) => s.id === model.provider_id && !s.enabled)) list.push(`${taskLabel(e.task)} uses a model server that is turned off.`)
  }
  return list
})
const meters = computed(() => {
  const h = data.value.host
  return h ? [
    { label: 'Memory', value: percent(h.ram_used_bytes, h.ram_total_bytes), text: `${bytes(h.ram_used_bytes)} of ${bytes(h.ram_total_bytes)}` },
    { label: 'Disk', value: percent(h.disk_used_bytes, h.disk_total_bytes), text: `${bytes(h.disk_used_bytes)} of ${bytes(h.disk_total_bytes)}` },
    { label: 'Processor', value: Math.round(h.cpu_percent), text: `${Math.round(h.cpu_percent)}%` },
  ] : []
})
</script>

<template>
  <h1>Overview</h1>
  <p v-if="error" class="notice" role="alert">{{ error }}</p>
  <template v-if="data">
    <section class="stack">
      <div v-if="attention.length" class="notice" role="status">
        <strong>{{ attention.length === 1 ? 'One thing needs' : `${attention.length} things need` }} attention</strong>
        <ul><li v-for="a in attention" :key="a">{{ a }}</li></ul>
      </div>
      <p v-else class="muted" role="status">Every task that is turned on has a working route to a model.</p>
      <RouteMap :endpoints="endpoints" :models="models" :servers="servers" :loaded="loaded" :down="down" />
    </section>

    <section class="stack">
      <h2>Last 24 hours</h2>
      <div class="panel activity">
        <HourlyChart :hours="data.requests_24h.hours" />
        <dl>
          <div><dt>Requests</dt><dd>{{ data.requests_24h.total }}</dd></div>
          <div><dt>With problems</dt><dd>{{ data.requests_24h.problems }}</dd></div>
          <div><dt>Average time</dt><dd>{{ data.requests_24h.total ? duration(data.requests_24h.avg_ms) : 'n/a' }}</dd></div>
          <div><dt>Agent runs now</dt><dd>{{ data.runs.running }}<span v-if="data.runs.queued" class="small muted"> and {{ data.runs.queued }} waiting</span></dd></div>
        </dl>
      </div>
    </section>

    <div class="two">
      <section class="stack">
        <div class="row between"><h2>Latest problems</h2><RouterLink v-if="problems.length" to="/logs?result=problem">See all problems</RouterLink></div>
        <ul class="panel list">
          <li v-for="p in problems.slice(0, 4)" :key="p.id">
            <div class="row between"><strong>{{ statusLabel(p.status) }}</strong><span class="small muted">{{ shortWhen(p.created_at) }}</span></div>
            <p class="small muted">{{ taskLabel(p.task) }} for {{ p.source }}, using {{ p.model }}. {{ statusHelp(p.status) }}</p>
          </li>
          <li v-if="!problems.length" class="muted">No problems in the logs.</li>
        </ul>
      </section>

      <section class="stack">
        <h2>This computer</h2>
        <div class="panel stack">
          <p v-if="!data.host" class="muted">Memory and disk use are not being reported. To see them here, run <code>scripts/host_metrics.py</code> on the computer that runs Docker.</p>
          <template v-else>
            <p v-if="data.host_stale" class="notice warn">Last updated {{ when(data.host_updated_at) }}. Check that the host metrics script is running.</p>
            <div v-for="m in meters" :key="m.label">
              <div class="row between"><span>{{ m.label }}</span><span class="num muted">{{ m.text }}</span></div>
              <progress :value="m.value" max="100" :aria-label="m.label" :class="{ high: m.value >= 90 }" />
            </div>
          </template>
          <div v-for="m in memory" :key="m.name" class="row between small"><span>{{ m.name }} is in memory</span><span class="num muted">{{ bytes(m.size_bytes) }}, {{ percent(m.gpu_bytes, m.size_bytes) }}% on graphics card</span></div>
          <div v-if="data.database_bytes !== null" class="row between small"><span>Database size</span><span class="num muted">{{ bytes(data.database_bytes) }}</span></div>
        </div>
      </section>
    </div>
  </template>
  <p v-else-if="!error" class="muted">Loading...</p>
</template>

<style scoped>
.notice ul { margin: 4px 0 0; padding-left: 20px; }
.activity { display: grid; grid-template-columns: minmax(0, 1fr) 170px; gap: 32px; }
dl { margin: 0; display: grid; gap: 12px; align-content: start; }
dt { color: var(--muted); font-size: 13px; }
dd { margin: 0; font-size: 20px; font-weight: 620; font-variant-numeric: tabular-nums; line-height: 1.3; }
dd span { font-weight: 400; }
.list { list-style: none; margin: 0; padding: 4px 20px; }
.list li { padding: 12px 0; border-bottom: 1px solid var(--line); }
.list li:last-child { border: 0; }
progress { appearance: none; width: 100%; height: 8px; margin-top: 6px; border: 0; border-radius: 2px; overflow: hidden; background: var(--sunken); display: block; }
progress::-webkit-progress-bar { background: var(--sunken); }
progress::-webkit-progress-value { background: var(--chart-ok); }
progress::-moz-progress-bar { background: var(--chart-ok); }
progress.high::-webkit-progress-value { background: var(--chart-bad); }
progress.high::-moz-progress-bar { background: var(--chart-bad); }
@media (max-width: 680px) {
  .activity { grid-template-columns: minmax(0, 1fr); }
  dl { grid-template-columns: 1fr 1fr; }
}
</style>
