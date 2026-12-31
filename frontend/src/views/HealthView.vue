<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../api'
import { bytes, duration, useAction, usePolling, when } from '../util'

const data = ref<any>(null)
const { error, run } = useAction()
usePolling(() => run(async () => { data.value = await api('GET', '/health/overview') }), 10_000)
const percent = (used: number, total: number) => (total ? Math.round((used / total) * 100) : 0)
</script>

<template>
  <h1>Health</h1>
  <p v-if="error" class="notice" role="alert">{{ error }}</p>
  <template v-if="data">
    <section class="stack">
      <div class="row between">
        <h2>Host machine</h2>
        <span v-if="data.host" class="muted small">{{ data.host.hostname }}, updated {{ when(data.host_updated_at) }}</span>
      </div>
      <p v-if="!data.host" class="notice warn">
        No RAM or disk data yet. Run <code>scripts/host_metrics.py</code> on the machine that hosts Docker.
      </p>
      <template v-else>
        <p v-if="data.host_stale" class="notice warn">These numbers are old. Check that the host metrics script is running.</p>
        <div class="meters panel">
          <div v-for="m in [
            { label: 'RAM', used: data.host.ram_used_bytes, total: data.host.ram_total_bytes },
            { label: 'Disk', used: data.host.disk_used_bytes, total: data.host.disk_total_bytes },
          ]" :key="m.label">
            <div class="row between"><strong>{{ m.label }}</strong><span class="num">{{ bytes(m.used) }} of {{ bytes(m.total) }}</span></div>
            <progress :value="percent(m.used, m.total)" max="100" :aria-label="m.label"
              :class="{ high: percent(m.used, m.total) >= 90 }" />
          </div>
          <div>
            <div class="row between"><strong>CPU</strong><span class="num">{{ Math.round(data.host.cpu_percent) }}%</span></div>
            <progress :value="data.host.cpu_percent" max="100" aria-label="CPU" />
          </div>
        </div>
      </template>
    </section>

    <section class="stack">
      <h2>Model servers</h2>
      <div v-for="p in data.providers" :key="p.id" class="panel stack">
        <div class="row between">
          <h3>{{ p.name }}</h3>
          <span class="pill" :class="p.reachable ? 'good' : 'bad'">{{ p.reachable ? 'Connected' : 'Not reachable' }}</span>
        </div>
        <p v-if="p.error" class="muted">{{ p.error }}</p>
        <p v-else-if="!p.loaded_models.length" class="muted">No models in memory. One loads on the next request.</p>
        <div v-for="m in p.loaded_models" :key="m.name" class="row between">
          <code>{{ m.name }}</code>
          <span class="num muted">{{ bytes(m.size_bytes) }} in memory, {{ percent(m.gpu_bytes, m.size_bytes) }}% on GPU</span>
        </div>
      </div>
      <p v-if="!data.providers.length" class="muted">No model servers are enabled. Add one under Endpoints.</p>
    </section>

    <section class="stack">
      <h2>Activity</h2>
      <div class="table"><table>
        <tbody>
          <tr><td>Requests in the last 24 hours</td><td class="num">{{ data.requests_24h.total }}</td></tr>
          <tr><td>With problems</td><td class="num">{{ data.requests_24h.problems }}</td></tr>
          <tr><td>Average time per request</td><td class="num">{{ duration(data.requests_24h.avg_ms) }}</td></tr>
          <tr><td>Agent runs waiting</td><td class="num">{{ data.runs.queued }}</td></tr>
          <tr><td>Agent runs in progress</td><td class="num">{{ data.runs.running }}</td></tr>
          <tr><td>Database size</td><td class="num">{{ bytes(data.database_bytes) }}</td></tr>
        </tbody>
      </table></div>
    </section>
  </template>
  <p v-else-if="!error" class="muted">Loading...</p>
</template>

<style scoped>
.meters { display: grid; gap: 20px 32px; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }
progress { appearance: none; width: 100%; height: 8px; margin-top: 8px; border: 0; border-radius: 4px; overflow: hidden; background: var(--sunken); display: block; }
progress::-webkit-progress-bar { background: var(--sunken); }
progress::-webkit-progress-value { background: var(--accent); }
progress::-moz-progress-bar { background: var(--accent); }
progress.high::-webkit-progress-value { background: var(--bad); }
progress.high::-moz-progress-bar { background: var(--bad); }
</style>
