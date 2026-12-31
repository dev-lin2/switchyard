<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api, isAdmin, type RunDetail } from '../api'
import StatusPill from '../components/StatusPill.vue'
import { useAction, usePolling, when } from '../util'

const id = useRoute().params.id
const data = ref<RunDetail | null>(null)
const active = computed(() => !data.value || ['queued', 'running', 'cancelling'].includes(data.value.status))
const load = useAction()
const cancel = useAction()
usePolling(async () => {
  if (active.value) await load.run(async () => { data.value = await api('GET', `/runs/${id}`) })
}, 1500)
const stop = () => cancel.run(async () => { Object.assign(data.value!, await api('POST', `/runs/${id}/cancel`)) })
</script>

<template>
  <div class="row between">
    <div class="row"><RouterLink to="/agents" class="back">Agents</RouterLink><h1>Run {{ id }}</h1><StatusPill v-if="data" :status="data.status" /></div>
    <button v-if="isAdmin() && data && ['queued', 'running'].includes(data.status)" class="danger" :disabled="cancel.busy.value" @click="stop">Cancel run</button>
  </div>
  <p v-if="load.error.value || cancel.error.value" class="notice" role="alert">{{ load.error.value || cancel.error.value }}</p>
  <template v-if="data">
    <section class="stack"><h2>Task</h2><pre class="output">{{ data.input }}</pre>
      <p class="muted small">Created {{ when(data.created_at) }}<template v-if="data.finished_at">, finished {{ when(data.finished_at) }}</template></p></section>
    <section class="stack" aria-live="polite">
      <h2>Steps</h2>
      <p v-if="!data.steps.length" class="muted">{{ active ? 'Waiting for the first step...' : 'The run ended before its first step.' }}</p>
      <ol v-else class="steps">
        <li v-for="s in data.steps" :key="s.position">
          <template v-if="s.type === 'model'">
            <strong>{{ s.content.tool_calls.length ? 'Chose what to do' : 'Answered' }}</strong>
            <pre v-if="s.content.text">{{ s.content.text }}</pre>
            <pre v-for="(c, i) in s.content.tool_calls" :key="i" class="muted">{{ c.tool }}({{ JSON.stringify(c.arguments) }})</pre>
          </template>
          <template v-else>
            <div class="row"><strong>Used <code>{{ s.content.tool }}</code></strong><span v-if="!s.content.ok" class="pill bad">Did not work</span></div>
            <pre class="muted">{{ s.content.output }}</pre>
          </template>
        </li>
      </ol>
    </section>
    <section v-if="data.error" class="stack"><h2>Problem</h2><p class="notice">{{ data.error }}</p></section>
    <section v-if="data.output" class="stack"><h2>Result</h2><pre class="output">{{ data.output }}</pre></section>
  </template>
</template>

<style scoped>
.back { flex-basis: 100%; }
.steps { margin: 0; padding: 0; list-style: none; background: var(--surface); border: 1px solid var(--line); border-radius: 8px; }
.steps li { padding: 14px 20px; border-bottom: 1px solid var(--line); display: grid; gap: 6px; }
.steps li:last-child { border: 0; }
</style>
