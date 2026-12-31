<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import EmptyState from '../components/EmptyState.vue'
import StatusPill from '../components/StatusPill.vue'
import { duration, shortWhen, statusHelp, taskLabel, useAction, when } from '../util'

const route = useRoute()
const router = useRouter()
const logs = ref<any[]>([])
const more = ref(false)
const loaded = ref(false)
const options = ref<{ sources: string[]; models: string[] }>({ sources: [], models: [] })
const { busy, error, run } = useAction()

// Filters live in the address, so a filtered list can be linked to.
const pick = (key: string) => (typeof route.query[key] === 'string' ? (route.query[key] as string) : '')
const filters = reactive({ source: pick('source'), model: pick('model'), result: pick('result') })
const active = computed(() => Object.fromEntries(Object.entries(filters).filter(([, v]) => v)))
const filtered = computed(() => Object.keys(active.value).length > 0)

let latest = 0  // Ignores a slow reply for filters that have since changed.
const load = (older = false) => run(async () => {
  const mine = ++latest
  const query = new URLSearchParams(active.value)
  if (older) query.set('before', logs.value.at(-1).id)
  const page = await api<any[]>('GET', `/logs?${query}`)
  if (mine !== latest) return
  logs.value = older ? [...logs.value, ...page] : page
  more.value = page.length === 100
  loaded.value = true
})
const loadOptions = async () => { options.value = await api('GET', '/logs/filters').catch(() => options.value) }
const refresh = () => { load(); loadOptions() }
const clear = () => Object.assign(filters, { source: '', model: '', result: '' })
onMounted(refresh)
watch(filters, () => { router.replace({ query: active.value }); load() })
</script>

<template>
  <div class="row between">
    <div><h1>Request logs</h1><p class="muted">Prompts, files and answers are not stored here.</p></div>
    <button :disabled="busy" @click="refresh">Refresh</button>
  </div>
  <p v-if="error" class="notice" role="alert">{{ error }}</p>
  <section class="stack">
    <div class="filters">
      <label>App<select v-model="filters.source"><option value="">All apps</option><option v-for="s in options.sources" :key="s">{{ s }}</option></select></label>
      <label>Model<select v-model="filters.model"><option value="">All models</option><option v-for="m in options.models" :key="m">{{ m }}</option></select></label>
      <label>Result<select v-model="filters.result"><option value="">All results</option><option value="ok">Worked</option><option value="problem">Problems</option><option value="cancelled">Cancelled</option></select></label>
      <button v-if="filtered" @click="clear">Clear filters</button>
    </div>
    <div class="table">
      <table v-if="logs.length">
        <thead><tr><th>Time</th><th>App</th><th>Task</th><th>Model</th><th class="right">Duration</th><th class="right">Tokens in</th><th class="right">Tokens out</th><th>Result</th></tr></thead>
        <tbody>
          <template v-for="l in logs" :key="l.id">
          <tr :class="{ explained: statusHelp(l.status) }">
            <td class="nowrap" :title="when(l.created_at)">{{ shortWhen(l.created_at) }}</td><td class="nowrap">{{ l.source }}</td><td class="nowrap">{{ taskLabel(l.task) }}</td><td class="nowrap">{{ l.model }}</td>
            <td class="num right nowrap">{{ duration(l.duration_ms) }}</td><td class="num right">{{ l.prompt_tokens.toLocaleString() }}</td><td class="num right">{{ l.completion_tokens.toLocaleString() }}</td>
            <td><StatusPill :status="l.status" /></td>
          </tr>
          <tr v-if="statusHelp(l.status)"><td colspan="8" class="small muted help">{{ statusHelp(l.status) }}</td></tr>
          </template>
        </tbody>
      </table>
      <EmptyState v-else-if="loaded && filtered" title="No requests match">Change or clear the filters to see more.</EmptyState>
      <EmptyState v-else-if="loaded" title="No requests yet">Each call to a model appears here. Send a message in Chat to see the first one.</EmptyState>
      <p v-else-if="!error" class="muted loading">Loading...</p>
    </div>
    <div v-if="more"><button :disabled="busy" @click="load(true)">Show older</button></div>
  </section>
</template>

<style scoped>
.filters { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; }
.filters label { flex: 0 1 190px; }
.right { text-align: right; }
.explained td { border-bottom: 0; padding-bottom: 2px; }
.help { padding-top: 0; }
.loading { padding: 20px; }
</style>
