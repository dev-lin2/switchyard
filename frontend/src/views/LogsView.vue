<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../api'
import StatusPill from '../components/StatusPill.vue'
import { duration, taskLabel, useAction, when } from '../util'

const logs = ref<any[]>([])
const more = ref(false)
const { busy, error, run } = useAction()
const load = (older = false) => run(async () => {
  const before = older ? `?before=${logs.value.at(-1).id}` : ''
  const page = await api<any[]>('GET', `/logs${before}`)
  logs.value = older ? [...logs.value, ...page] : page
  more.value = page.length === 100
})
onMounted(() => load())
</script>

<template>
  <div class="row between">
    <div><h1>Request logs</h1><p class="muted">Prompts, files and answers are not stored here.</p></div>
    <button :disabled="busy" @click="load()">Refresh</button>
  </div>
  <p v-if="error" class="notice" role="alert">{{ error }}</p>
  <div class="table"><table>
    <thead><tr><th>Time</th><th>Source</th><th>Task</th><th>Model</th><th>Duration</th><th>Tokens in / out</th><th>Result</th></tr></thead>
    <tbody>
      <tr v-for="l in logs" :key="l.id">
        <td>{{ when(l.created_at) }}</td><td>{{ l.source }}</td><td>{{ taskLabel(l.task) }}</td><td><code>{{ l.model }}</code></td>
        <td class="num">{{ duration(l.duration_ms) }}</td><td class="num">{{ l.prompt_tokens }} / {{ l.completion_tokens }}</td><td><StatusPill :status="l.status" /></td>
      </tr>
      <tr v-if="!logs.length && !busy"><td colspan="7" class="muted">No requests yet.</td></tr>
    </tbody>
  </table></div>
  <div v-if="more"><button :disabled="busy" @click="load(true)">Show older</button></div>
</template>
