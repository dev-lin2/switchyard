<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, session, type ApiKey, type Model, type User } from '../api'
import EmptyState from '../components/EmptyState.vue'
import FormDialog from '../components/FormDialog.vue'
import StatusPill from '../components/StatusPill.vue'
import Tabs, { useTab } from '../components/Tabs.vue'
import { copyText, taskLabel, useAction, when } from '../util'

const keys = ref<ApiKey[]>([])
const users = ref<User[]>([])
const models = ref<Model[]>([])
const page = useAction()
const loaded = ref(false)
const tab = useTab(['keys', 'people'])
const tabs = computed(() => [{ id: 'keys', label: 'API keys', count: keys.value.length }, { id: 'people', label: 'People', count: users.value.length }])
const load = () => page.run(async () => { [keys.value, users.value, models.value] = await Promise.all([api('GET', '/keys'), api('GET', '/users'), api('GET', '/models')]); loaded.value = true })
onMounted(load)

const dialog = ref<'key' | 'user' | null>(null)
const save = useAction()
const blankKey = () => ({ id: 0, name: '', scopes: ['chat'] as string[], model_ids: [] as number[], rate_limit_per_minute: 60 })
const keyForm = reactive(blankKey())
const userForm = reactive({ email: '', password: '', role: 'viewer' })
const created = ref('')
const copied = ref(false)
const allowed = (k: ApiKey) => [
  ...k.scopes.map(taskLabel), ...models.value.filter((m) => k.model_ids.includes(m.id)).map((m) => m.name),
].join(', ')
function open(kind: 'key' | 'user', key?: ApiKey) {
  const { id, name, scopes, model_ids, rate_limit_per_minute } = key ?? blankKey()
  Object.assign(keyForm, { id, name, scopes: [...scopes], model_ids: [...model_ids], rate_limit_per_minute })
  Object.assign(userForm, { email: '', password: '', role: 'viewer' })
  save.error.value = ''
  dialog.value = kind
}
async function saveKey() {
  const { id, ...body } = keyForm
  if (await save.run(async () => {
    if (id) await api('PUT', `/keys/${id}`, body)
    else created.value = (await api('POST', '/keys', body)).key
  })) {
    copied.value = false
    dialog.value = null
    await load()
  }
}
async function addUser() {
  if (await save.run(() => api('POST', '/users', userForm))) { dialog.value = null; await load() }
}
async function copy() {
  copied.value = await copyText(created.value)
}
async function revoke(key: ApiKey) {
  if (!confirm(`Revoke ${key.name}? Apps using it stop working right away.`)) return
  if (await page.run(() => api('POST', `/keys/${key.id}/revoke`))) await load()
}
async function patch(user: User, change: object) {
  if (await page.run(() => api('PATCH', `/users/${user.id}`, change))) await load()
}
</script>

<template>
  <h1>Access</h1>
  <p v-if="page.error.value" class="notice" role="alert">{{ page.error.value }}</p>
  <Tabs :tabs="tabs" :current="tab" label="Access" />
  <section v-if="tab === 'keys'" class="stack">
    <div class="row between"><p class="muted">Create one for each app that uses Switchyard. See <a href="/guide/connect/api-key.html" target="_blank">how to connect an app</a>, or try every call in the <a href="/docs" target="_blank">API reference</a>.</p><button class="primary" @click="open('key')">Create API key</button></div>
    <div v-if="created" class="notice good stack">
      <p><strong>Copy this key now.</strong> It will not be shown again.</p>
      <div class="row"><code style="overflow-wrap: anywhere">{{ created }}</code><button class="small" @click="copy">{{ copied ? 'Copied' : 'Copy' }}</button><button class="small" @click="created = ''">Done</button></div>
    </div>
    <div class="table"><table v-if="keys.length">
      <thead><tr><th>Name</th><th>Key</th><th>Can use</th><th>Per minute</th><th>Last used</th><th>Status</th><th></th></tr></thead>
      <tbody>
        <tr v-for="k in keys" :key="k.id">
          <td class="nowrap"><strong>{{ k.name }}</strong></td><td><code>{{ k.prefix }}...</code></td><td>{{ allowed(k) }}</td>
          <td class="num">{{ k.rate_limit_per_minute }}</td><td class="nowrap">{{ when(k.last_used_at) }}</td><td><StatusPill :status="k.revoked_at ? 'Revoked' : 'Active'" /></td>
          <td class="actions"><template v-if="!k.revoked_at"><button class="small" @click="open('key', k)">Edit</button><button class="small danger" @click="revoke(k)">Revoke</button></template></td>
        </tr>
      </tbody>
    </table><EmptyState v-else-if="loaded" title="No API keys yet">An app needs a key to use Switchyard. People who only use Chat do not.</EmptyState></div>
  </section>
  <section v-if="tab === 'people'" class="stack">
    <div class="row between"><p class="muted">Everyone can chat. Only admins change settings. Viewers can see the rest, including agent runs.</p><button class="primary" @click="open('user')">Add person</button></div>
    <div class="table"><table>
      <thead><tr><th>Email</th><th>Role</th><th>Status</th><th></th></tr></thead>
      <tbody><tr v-for="u in users" :key="u.id">
        <td>{{ u.email }}</td><td>{{ u.role === 'admin' ? 'Admin' : 'Viewer' }}</td><td><StatusPill :status="u.is_active ? 'Active' : 'Off'" /></td>
        <td class="actions"><template v-if="u.id !== session.user?.id">
          <button class="small" @click="patch(u, { role: u.role === 'admin' ? 'viewer' : 'admin' })">Make {{ u.role === 'admin' ? 'viewer' : 'admin' }}</button>
          <button class="small" @click="patch(u, { is_active: !u.is_active })">{{ u.is_active ? 'Turn off' : 'Turn on' }}</button>
        </template></td>
      </tr></tbody>
    </table></div>
  </section>

  <FormDialog v-if="dialog === 'key'" :title="keyForm.id ? 'Edit API key' : 'Create API key'" :submit="keyForm.id ? 'Save' : 'Create API key'" :busy="save.busy.value" :error="save.error.value" @save="saveKey" @close="dialog = null">
    <label>App name<input v-model="keyForm.name" required maxlength="100" /></label>
    <fieldset><legend>Tasks</legend><p class="muted small">You choose the model for each task under Endpoints.</p><label v-for="s in ['chat', 'coding', 'image_to_text', 'agents']" :key="s" class="check"><input v-model="keyForm.scopes" type="checkbox" :value="s" />{{ taskLabel(s) }}</label></fieldset>
    <fieldset v-if="models.length"><legend>Models it can call by name</legend><p class="muted small">The app picks one of these itself. No system prompt is added.</p><label v-for="m in models" :key="m.id" class="check"><input v-model="keyForm.model_ids" type="checkbox" :value="m.id" />{{ m.name }}{{ m.enabled ? '' : ' (off)' }}</label></fieldset>
    <label>Requests per minute<input v-model.number="keyForm.rate_limit_per_minute" type="number" min="1" max="10000" required /></label>
  </FormDialog>
  <FormDialog v-if="dialog === 'user'" title="Add person" submit="Add person" :busy="save.busy.value" :error="save.error.value" @save="addUser" @close="dialog = null">
    <label>Email<input v-model="userForm.email" type="email" required autocomplete="off" /></label>
    <label>Password<span class="hint">At least 12 characters.</span><input v-model="userForm.password" type="password" minlength="12" required autocomplete="new-password" /></label>
    <label>Role<select v-model="userForm.role"><option value="viewer">Viewer</option><option value="admin">Admin</option></select></label>
  </FormDialog>
</template>
