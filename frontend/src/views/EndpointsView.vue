<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, isAdmin, type Endpoint, type Model, type Provider } from '../api'
import FormDialog from '../components/FormDialog.vue'
import StatusPill from '../components/StatusPill.vue'
import { taskLabel, useAction } from '../util'

const endpoints = ref<Endpoint[]>([])
const models = ref<Model[]>([])
const providers = ref<Provider[]>([])
const types = ref<string[]>([])
const page = useAction()
const load = () => page.run(async () => {
  [endpoints.value, models.value, providers.value, types.value] = await Promise.all([
    api('GET', '/endpoints'), api('GET', '/models'), api('GET', '/providers'), api('GET', '/provider-types'),
  ])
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

function open(kind: 'endpoint' | 'model' | 'provider', item: object) {
  for (const key of Object.keys(form)) delete form[key]
  Object.assign(form, item)
  save.error.value = ''
  editing.value = kind
  if (kind === 'model') loadInstalled()
}
async function loadInstalled() {
  installed.value = await api<string[]>('GET', `/providers/${form.provider_id}/installed-models`).catch(() => [])
}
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

  <section class="stack">
    <div><h2>Tasks</h2><p class="muted">Apps call a task. You choose which model answers it.</p></div>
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

  <section class="stack">
    <div class="row between">
      <h2>Models</h2>
      <button v-if="isAdmin()" :disabled="!providers.length" @click="newModel">Add model</button>
    </div>
    <div class="table"><table>
      <thead><tr><th>Model</th><th>Server</th><th>Context</th><th>Max output</th><th>Stays loaded</th><th>At once</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="m in models" :key="m.id">
          <td><code>{{ m.name }}</code></td><td>{{ providerName(m.provider_id) }}</td>
          <td class="num">{{ m.num_ctx.toLocaleString() }}</td><td class="num">{{ m.num_predict.toLocaleString() }}</td>
          <td>{{ m.keep_alive === '-1' ? 'Always' : m.keep_alive === '0' ? 'No' : m.keep_alive }}</td>
          <td class="num">{{ m.max_concurrent }}</td>
          <td><StatusPill :status="m.enabled ? 'Active' : 'Off'" /></td>
          <td class="actions"><template v-if="isAdmin()">
            <button class="small" @click="open('model', m)">Edit</button>
            <button class="small danger" @click="remove('models', m.id, m.name)">Delete</button>
          </template></td>
        </tr>
        <tr v-if="!models.length"><td colspan="8" class="muted">No models yet.</td></tr>
      </tbody>
    </table></div>
  </section>

  <section class="stack">
    <div class="row between"><h2>Model servers</h2><button v-if="isAdmin()" @click="newProvider">Add server</button></div>
    <div class="table"><table>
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
        <tr v-if="!providers.length"><td colspan="5" class="muted">No model servers yet.</td></tr>
      </tbody>
    </table></div>
  </section>

  <FormDialog v-if="editing === 'endpoint'" :title="`Edit ${taskLabel(form.task)}`" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="editing = null">
    <label>Model<select v-model="form.model_id"><option :value="null">No model</option><option v-for="m in models" :key="m.id" :value="m.id">{{ m.name }}</option></select></label>
    <label>{{ form.task === 'image_to_text' ? 'Prompt sent with each page' : 'System prompt' }}<textarea v-model="form.prompt" /></label>
    <label class="check"><input v-model="form.enabled" type="checkbox" />Accept requests</label>
  </FormDialog>

  <FormDialog v-if="editing === 'model'" :title="form.id ? 'Edit model' : 'Add model'" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="editing = null">
    <label>Server<select v-model="form.provider_id" @change="loadInstalled"><option v-for="p in providers" :key="p.id" :value="p.id">{{ p.name }}</option></select></label>
    <label>Model name<span class="hint">{{ installed.length ? `${installed.length} models installed on this server. Pick one or type a name.` : 'Type the exact name used by the server.' }}</span>
      <input v-model="form.name" list="installed" required /><datalist id="installed"><option v-for="n in installed" :key="n" :value="n" /></datalist></label>
    <div class="grid">
      <label>Context length<span class="hint">Tokens. More uses more RAM.</span><input v-model.number="form.num_ctx" type="number" min="512" required /></label>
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
