<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, isAdmin, type Agent, type Model, type Run, type Tool } from '../api'
import EmptyState from '../components/EmptyState.vue'
import FormDialog from '../components/FormDialog.vue'
import StatusPill from '../components/StatusPill.vue'
import { useAction, usePolling, when } from '../util'

const agents = ref<Agent[]>([])
const models = ref<Model[]>([])
const tools = ref<Tool[]>([])
const runs = ref<Run[]>([])
const page = useAction()
const router = useRouter()
const load = () => page.run(async () => {
  [agents.value, models.value, tools.value] = await Promise.all([api('GET', '/agents'), api('GET', '/models'), api('GET', '/tools')])
})
onMounted(load)
const runsError = ref('')
usePolling(async () => {
  try { runs.value = await api('GET', '/runs'); runsError.value = '' } catch (e) { runsError.value = (e as Error).message }
}, 3000)
const agentName = (id: number) => agents.value.find((a) => a.id === id)?.name ?? ''
const modelName = (id: number) => models.value.find((m) => m.id === id)?.name ?? ''

const form = reactive<any>({})
const dialog = ref<'edit' | 'run' | null>(null)
const save = useAction()
function edit(agent?: Agent) {
  for (const key of Object.keys(form)) delete form[key]
  Object.assign(form, agent ?? { name: '', instructions: '', model_id: models.value[0]?.id, max_steps: 10, timeout_s: 600, enabled: true })
  form.tools = [...(agent?.tools ?? [])]
  save.error.value = ''
  dialog.value = 'edit'
}
async function submit() {
  const done = await save.run(() => (form.id ? api('PUT', `/agents/${form.id}`, form) : api('POST', '/agents', form)))
  if (done) { dialog.value = null; await load() }
}
const target = ref<Agent | null>(null)
const input = ref('')
function startRun(agent: Agent) {
  target.value = agent
  input.value = ''
  save.error.value = ''
  dialog.value = 'run'
}
const submitRun = () => save.run(async () => {
  const run = await api<Run>('POST', `/agents/${target.value!.id}/runs`, { input: input.value })
  await router.push(`/runs/${run.id}`)
})
</script>

<template>
  <div class="row between">
    <h1>Agents</h1>
    <button v-if="isAdmin()" class="primary" :disabled="!models.length" @click="edit()">Create agent</button>
  </div>
  <p v-if="page.error.value || runsError" class="notice" role="alert">{{ page.error.value || runsError }}</p>

  <section class="table"><table v-if="agents.length">
    <thead><tr><th>Agent</th><th>Model</th><th>Tools</th><th>Step limit</th><th>Status</th><th></th></tr></thead>
    <tbody>
      <tr v-for="a in agents" :key="a.id">
        <td><strong>{{ a.name }}</strong></td><td><code>{{ modelName(a.model_id) }}</code></td>
        <td>{{ a.tools.length ? a.tools.join(', ') : 'None' }}</td><td class="num">{{ a.max_steps }}</td>
        <td><StatusPill :status="a.enabled ? 'Active' : 'Off'" /></td>
        <td class="actions"><template v-if="isAdmin()">
          <button class="small" :disabled="!a.enabled" @click="startRun(a)">Run</button>
          <button class="small" @click="edit(a)">Edit</button>
        </template></td>
      </tr>
    </tbody>
  </table><EmptyState v-else-if="!page.busy.value" title="No agents yet">An agent works through a task in steps, using tools you allow. It needs a model that supports tools, so an OCR model will not work here.</EmptyState></section>

  <section class="stack">
    <h2>Recent runs</h2>
    <div class="table"><table>
      <thead><tr><th>Run</th><th>Agent</th><th>Task</th><th>Started</th><th>Status</th></tr></thead>
      <tbody>
        <tr v-for="r in runs" :key="r.id">
          <td><RouterLink :to="`/runs/${r.id}`">Run {{ r.id }}</RouterLink></td><td>{{ agentName(r.agent_id) }}</td>
          <td><div class="clip">{{ r.input }}</div></td><td>{{ when(r.created_at) }}</td><td><StatusPill :status="r.status" /></td>
        </tr>
        <tr v-if="!runs.length"><td colspan="5" class="muted">Nothing has run yet.</td></tr>
      </tbody>
    </table></div>
  </section>

  <FormDialog v-if="dialog === 'edit'" :title="form.id ? 'Edit agent' : 'Create agent'" :busy="save.busy.value" :error="save.error.value" @save="submit" @close="dialog = null">
    <label>Name<input v-model="form.name" required maxlength="100" /></label>
    <label>Instructions<span class="hint">What the agent is for, and how it should decide.</span><textarea v-model="form.instructions" required rows="6" /></label>
    <label>Model<span class="hint">Must support tool calling.</span><select v-model="form.model_id" required><option v-for="m in models" :key="m.id" :value="m.id">{{ m.name }}</option></select></label>
    <fieldset><legend>Tools it may use</legend>
      <label v-for="t in tools" :key="t.name" class="check"><input v-model="form.tools" type="checkbox" :value="t.name" />
        <span><code>{{ t.name }}</code> <span v-if="t.risk === 'high'" class="pill warn">Needs approval</span><br /><span class="muted small">{{ t.description }}</span></span></label>
    </fieldset>
    <div class="grid">
      <label>Step limit<input v-model.number="form.max_steps" type="number" min="1" max="100" required /></label>
      <label>Time limit (seconds)<input v-model.number="form.timeout_s" type="number" min="10" max="7200" required /></label>
    </div>
    <label class="check"><input v-model="form.enabled" type="checkbox" />Enabled</label>
  </FormDialog>

  <FormDialog v-if="dialog === 'run'" :title="`Run ${target?.name}`" submit="Start run" :busy="save.busy.value" :error="save.error.value" @save="submitRun" @close="dialog = null">
    <label>Task<textarea v-model="input" required rows="5" placeholder="What should the agent do?" /></label>
  </FormDialog>
</template>
