<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, isAdmin, type Endpoint, type Model, type Provider } from '../api'
import EmptyState from '../components/EmptyState.vue'
import FormDialog from '../components/FormDialog.vue'
import StatusPill from '../components/StatusPill.vue'
import Tabs, { useTab } from '../components/Tabs.vue'
import { taskLabel, useAction } from '../util'

const endpoints = ref<Endpoint[]>([])
const models = ref<Model[]>([])
const providers = ref<Provider[]>([])
const types = ref<string[]>([])
const page = useAction()
const loaded = ref(false)
const tab = useTab(['tasks', 'models', 'servers'])
const tabs = computed(() => [
  { id: 'tasks', label: 'Tasks', count: endpoints.value.length }, { id: 'models', label: 'Models', count: models.value.length },
  { id: 'servers', label: 'Model servers', count: providers.value.length },
])
const load = () => page.run(async () => {
  [endpoints.value, models.value, providers.value, types.value] = await Promise.all([
    api('GET', '/endpoints'), api('GET', '/models'), api('GET', '/providers'), api('GET', '/provider-types'),
  ])
  loaded.value = true
})
onMounted(load)
const modelName = (id: number | null) => models.value.find((m) => m.id === id)?.name ?? 'No model chosen'
const providerName = (id: number) => providers.value.find((p) => p.id === id)?.name ?? ''
const address = (task: string) => (task === 'image_to_text' ? 'POST /v1/ocr' : 'POST /v1/chat/completions')

// One dialog at a time, for whichever item is being edited.
const editing = ref<'endpoint' | 'model' | 'provider' | null>(null)
const form = reactive<any>({})
const save = useAction()
const installed = ref<string[]>([])
const lookup = ref<'loading' | 'done' | 'failed'>('done')
const typing = ref(false)  // Typing a name instead of picking an installed model.
// Models on the chosen server that have not been added yet, plus the one being edited.
const choices = computed(() => {
  const taken = models.value.filter((m) => m.provider_id === form.provider_id && m.id !== form.id).map((m) => m.name)
  const names = installed.value.map((n) => n.replace(/:latest$/, '')).filter((n) => !taken.includes(n) && !taken.includes(`${n}:latest`))
  return form.id && form.name && !names.includes(form.name) ? [form.name, ...names] : names
})

function open(kind: 'endpoint' | 'model' | 'provider', item: object) {
  for (const key of Object.keys(form)) delete form[key]
  Object.assign(form, item)
  save.error.value = ''
  editing.value = kind
  if (kind === 'model') loadInstalled()
}
async function loadInstalled() {
  const id = form.provider_id
  installed.value = []
  lookup.value = 'loading'
  const found = await api<string[]>('GET', `/providers/${id}/installed-models`).catch(() => null)
  if (id !== form.provider_id) return  // Another server was chosen meanwhile.
  installed.value = found ?? []
  lookup.value = found ? 'done' : 'failed'
  typing.value = !choices.value.length
}
function changeServer() {
  form.name = ''
  loadInstalled()
}
const CONTEXT_LENGTHS: Record<number, string> = {
  4096: 'short chats', 8192: 'chat and documents', 16384: 'coding tools', 32768: 'larger coding jobs',
  65536: 'needs a lot of memory', 131072: 'needs a powerful computer',
}
const contextLengths = computed(() => {
  const saved = models.value.find((m) => m.id === form.id)?.num_ctx  // May be a size that is not in the list.
  return [...new Set([...Object.keys(CONTEXT_LENGTHS).map(Number), ...(saved ? [saved] : [])])].sort((a, b) => a - b)
})
const newModel = () => open('model', {
  provider_id: providers.value[0]?.id, name: '', num_ctx: 8192, num_predict: 2048, temperature: null,
  keep_alive: '5m', timeout_s: 120, max_concurrent: 1, enabled: true,
})
const newProvider = () => open('provider', { name: '', type: types.value[0], base_url: '', api_key: '', enabled: true })

const submit = async () => {
  const done = await save.run(async () => {
    const body = { ...form }
    if (editing.value === 'endpoint') return api('PUT', `/endpoints/${form.task}`, body)
    if (editing.value === 'model' && body.temperature === '') body.temperature = null
    if (editing.value === 'provider' && !body.api_key) delete body.api_key
    const base = editing.value === 'model' ? '/models' : '/providers'
    return form.id ? api('PUT', `${base}/${form.id}`, body) : api('POST', base, body)
  })
  if (done) { editing.value = null; await load() }
}
async function remove(kind: 'models' | 'providers', id: number, name: string) {
  if (!confirm(`Delete ${name}?`)) return
  if (await page.run(() => api('DELETE', `/${kind}/${id}`))) await load()
}

const tests = reactive<Record<number, { ok: boolean; text: string }>>({})
async function test(p: Provider) {
  tests[p.id] = { ok: true, text: 'Testing...' }
  try {
    const found = await api<string[]>('GET', `/providers/${p.id}/installed-models`)
    tests[p.id] = { ok: true, text: `Connected. ${found.length} models installed.` }
  } catch (e) {
    tests[p.id] = { ok: false, text: (e as Error).message }
  }
}
</script>

<template>
  <h1>Endpoints</h1>
  <p v-if="page.error.value" class="notice" role="alert">{{ page.error.value }}</p>

  <Tabs :tabs="tabs" :current="tab" label="Endpoints" />

  <section v-if="tab === 'tasks'" class="stack">
    <p class="muted">Apps call a task. You choose which model answers it.</p>
    <div class="table"><table>
      <thead><tr><th>Task</th><th>Address</th><th>Model</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="e in endpoints" :key="e.task">
          <td><strong>{{ taskLabel(e.task) }}</strong></td>
          <td><code>{{ address(e.task) }}</code><div v-if="e.task === 'coding'" class="small muted">For coding tools. Use <code>coding</code> as the model name.</div></td>
          <td :class="{ muted: !e.model_id }">{{ modelName(e.model_id) }}</td>
          <td><StatusPill :status="e.enabled && e.model_id ? 'Active' : 'Off'" /></td>
          <td class="actions"><button v-if="isAdmin()" class="small" @click="open('endpoint', e)">Edit</button></td>
        </tr>
      </tbody>
    </table></div>
  </section>

  <section v-if="tab === 'models'" class="stack">
    <div class="row between">
      <p class="muted">The models Switchyard may use, and the limits for each.</p>
      <button v-if="isAdmin()" class="primary" :disabled="!providers.length" @click="newModel">Add model</button>
    </div>
    <div class="table"><table v-if="models.length">
      <thead><tr><th>Model</th><th v-if="providers.length > 1">Server</th><th>Context</th><th>Max output</th><th>Stays loaded</th><th>At once</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="m in models" :key="m.id">
          <td class="nowrap"><strong>{{ m.name }}</strong></td><td v-if="providers.length > 1" class="nowrap">{{ providerName(m.provider_id) }}</td>
          <td class="num">{{ m.num_ctx.toLocaleString() }}</td><td class="num">{{ m.num_predict.toLocaleString() }}</td>
          <td>{{ m.keep_alive === '-1' ? 'Always' : m.keep_alive === '0' ? 'No' : m.keep_alive }}</td>
          <td class="num">{{ m.max_concurrent }}</td>
          <td><StatusPill :status="m.enabled ? 'Active' : 'Off'" /></td>
          <td class="actions"><template v-if="isAdmin()">
            <button class="small" @click="open('model', m)">Edit</button>
            <button class="small danger" @click="remove('models', m.id, m.name)">Delete</button>
          </template></td>
        </tr>
      </tbody>
    </table><EmptyState v-else-if="loaded" title="No models yet">Add a model that is installed on one of your servers. Then choose it for a task.</EmptyState></div>
  </section>

  <section v-if="tab === 'servers'" class="stack">
    <div class="row between"><p class="muted">The programs that run your models, such as Ollama.</p><button v-if="isAdmin()" class="primary" @click="newProvider">Add server</button></div>
    <div class="table"><table v-if="providers.length">
      <thead><tr><th>Name</th><th>Type</th><th>URL</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="p in providers" :key="p.id">
          <td><strong>{{ p.name }}</strong><div v-if="tests[p.id]" class="small" role="status" :style="{ color: tests[p.id].ok ? 'var(--good)' : 'var(--bad)' }">{{ tests[p.id].text }}</div></td>
          <td>{{ p.type }}</td><td><code>{{ p.base_url }}</code></td>
          <td><StatusPill :status="p.enabled ? 'Active' : 'Off'" /></td>
          <td class="actions"><template v-if="isAdmin()">
            <button class="small" @click="test(p)">Test connection</button>
            <button class="small" @click="open('provider', { ...p, api_key: '' })">Edit</button>
            <button class="small danger" @click="remove('providers', p.id, p.name)">Delete</button>
          </template></td>
        </tr>
      </tbody>
    </table><EmptyState v-else-if="loaded" title="No model servers yet">Add the address of a program that runs models, such as Ollama on this computer.</EmptyState></div>
  </section>

  <FormDialog v-if="editing === 'endpoint'" :title="`Edit ${taskLabel(form.task)}`" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="editing = null">
    <label>Model<select v-model="form.model_id"><option :value="null">No model</option><option v-for="m in models" :key="m.id" :value="m.id">{{ m.name }}</option></select></label>
    <label>{{ form.task === 'image_to_text' ? 'Prompt sent with each page' : 'System prompt' }}<textarea v-model="form.prompt" /></label>
    <label class="check"><input v-model="form.enabled" type="checkbox" />Accept requests</label>
  </FormDialog>

  <FormDialog v-if="editing === 'model'" :title="form.id ? 'Edit model' : 'Add model'" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="editing = null">
    <label>Server<select v-model="form.provider_id" @change="changeServer"><option v-for="p in providers" :key="p.id" :value="p.id">{{ p.name }}</option></select></label>
    <p v-if="lookup === 'loading'" class="muted" role="status">Looking up the models on this server...</p>
    <template v-else>
      <label v-if="!typing">Model<span class="hint">Installed on this server and not added yet.</span>
        <select v-model="form.name" required><option value="" disabled>Choose a model</option><option v-for="n in choices" :key="n">{{ n }}</option></select></label>
      <label v-else>Model name<span class="hint">{{ lookup === 'failed' ? 'This server could not be reached, so type the exact name it uses.' : choices.length ? 'Type the exact name used by the server.' : 'Every installed model is already added. Install another one, or type its exact name.' }}</span>
        <input v-model="form.name" required /></label>
      <div v-if="choices.length"><button type="button" class="small" @click="typing = !typing">{{ typing ? 'Choose from installed models' : 'Type a name instead' }}</button></div>
    </template>
    <div class="grid">
      <label>Context length<span class="hint">Tokens it can see at once. More is slower and uses more RAM.</span>
        <select v-model="form.num_ctx"><option v-for="n in contextLengths" :key="n" :value="n">{{ n.toLocaleString() }}, {{ CONTEXT_LENGTHS[n] ?? 'current setting' }}</option></select></label>
      <label>Max output tokens<span class="hint">Longer answers are cut off.</span><input v-model.number="form.num_predict" type="number" min="1" required /></label>
      <label>Requests at once<span class="hint">Others wait their turn.</span><input v-model.number="form.max_concurrent" type="number" min="1" max="64" required /></label>
      <label>Stay loaded for<span class="hint">5m, 1h, -1 always, 0 never.</span><input v-model="form.keep_alive" pattern="-1|0|[0-9]+[smh]" required /></label>
      <label>Timeout<span class="hint">Seconds</span><input v-model.number="form.timeout_s" type="number" min="5" max="3600" required /></label>
      <label>Temperature<span class="hint">Blank uses the default.</span><input v-model.number="form.temperature" type="number" min="0" max="2" step="0.1" /></label>
    </div>
    <label class="check"><input v-model="form.enabled" type="checkbox" />Enabled</label>
  </FormDialog>

  <FormDialog v-if="editing === 'provider'" :title="form.id ? 'Edit server' : 'Add server'" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="editing = null">
    <label>Name<input v-model="form.name" required maxlength="100" /></label>
    <label>Type<select v-model="form.type"><option v-for="t in types" :key="t">{{ t }}</option></select></label>
    <label>URL<span class="hint">For Ollama on the same computer: http://host.docker.internal:11434</span><input v-model="form.base_url" type="url" required /></label>
    <label>API key<span class="hint">{{ form.has_api_key ? 'A key is saved. Leave blank to keep it.' : 'Optional. Ollama on your own computer needs none.' }}</span><input v-model="form.api_key" type="password" autocomplete="new-password" /></label>
    <label class="check"><input v-model="form.enabled" type="checkbox" />Enabled</label>
  </FormDialog>
</template>
