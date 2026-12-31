<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, streamEvents, type ChatEvent, type ChatMessage, type ChatModel, type Conversation } from '../api'
import Logo from '../components/Logo.vue'
import AnswerText from '../components/AnswerText.vue'
import FormDialog from '../components/FormDialog.vue'
import { duration, useAction } from '../util'

const route = useRoute()
const router = useRouter()
const chats = ref<Conversation[]>([])
const models = ref<ChatModel[]>([])
const modelId = ref<number | null>(null)
const messages = ref<ChatMessage[]>([])
const openId = ref<number | null>(null)
const draft = ref('')
const error = ref('')
const loaded = ref(false)
const showList = ref(false)
const title = computed(() => chats.value.find((c) => c.id === openId.value)?.title ?? 'New chat')

// Status of the answer being written
const phase = ref<'' | 'waiting' | 'thinking' | 'writing'>('')
const seconds = ref(0)
let running: AbortController | null = null
let clock: ReturnType<typeof setInterval> | undefined
const label = computed(() => ({
  '': '', waiting: 'Waiting for the model', thinking: 'Thinking', writing: 'Writing',
})[phase.value])

function pickModel(preferred?: number | null) {
  const pick = models.value.find((m) => m.id === preferred) ?? models.value.find((m) => m.is_default) ?? models.value[0]
  modelId.value = pick?.id ?? null
}
const loadChats = async () => { chats.value = await api('GET', '/chat/conversations') }

async function openChat(id: number | null) {
  if (id === openId.value && loaded.value) return
  stop()
  openId.value = id
  messages.value = []
  error.value = ''
  showList.value = false
  if (id === null) return pickModel(modelId.value)
  try {
    const chat = await api('GET', `/chat/conversations/${id}`)
    if (openId.value !== id) return  // Another chat was opened meanwhile.
    messages.value = chat.messages
    pickModel(chat.model_id)
    scrollDown(true)
  } catch (e) {
    if (openId.value !== id) return
    error.value = (e as Error).message
  }
}
const routeId = () => (route.params.id ? Number(route.params.id) : null)
onMounted(async () => {
  try {
    [models.value] = await Promise.all([api<ChatModel[]>('GET', '/chat/models'), loadChats()])
    pickModel()
    await openChat(routeId())
  } catch (e) {
    error.value = (e as Error).message
  }
  loaded.value = true
})
watch(() => route.params.id, () => { if (route.path.startsWith('/tools/chat')) openChat(routeId()) })
onUnmounted(stop)

function stop() {
  running?.abort()
}

const blank = (role: 'user' | 'assistant', content = ''): ChatMessage => ({
  id: 0, role, content, thinking: '', model: models.value.find((m) => m.id === modelId.value)?.name ?? null,
  status: 'writing', error: null, thinking_ms: 0, duration_ms: 0,
})

async function send() {
  const content = draft.value.trim()
  if (!content || phase.value || modelId.value === null) return
  const controller = running = new AbortController()
  const question = reactive(blank('user', content))
  const answer = reactive(blank('assistant'))
  const before = messages.value
  const isCurrent = () => running === controller
  let started = false
  messages.value = [...before, question, answer]
  draft.value = ''
  error.value = ''
  phase.value = 'waiting'
  seconds.value = 0
  clearInterval(clock)
  clock = setInterval(() => seconds.value++, 1000)
  scrollDown(true)

  const onEvent = (e: ChatEvent) => {
    if (controller.signal.aborted) return
    if (e.type === 'start') {
      started = true
      question.id = e.question.id
      answer.id = e.answer.id
      chats.value = [e.conversation, ...chats.value.filter((c) => c.id !== e.conversation.id)]
      if (openId.value === null) {
        openId.value = e.conversation.id
        router.replace(`/tools/chat/${e.conversation.id}`)
      }
    } else if (e.type === 'done') {
      const { type, ...result } = e
      Object.assign(answer, result)
    } else {
      if (e.type === 'thinking') answer.thinking += e.text
      else answer.content += e.text
      const next = e.type === 'thinking' ? 'thinking' : 'writing'
      if (phase.value !== next) {
        if (phase.value === 'thinking') answer.thinking_ms = seconds.value * 1000
        phase.value = next
        seconds.value = 0
      }
      scrollDown()
    }
  }
  try {
    const path = openId.value === null ? '/chat/conversations' : `/chat/conversations/${openId.value}/messages`
    await streamEvents<ChatEvent>(path, { content, model_id: modelId.value }, controller.signal, onEvent)
    if (answer.status === 'writing') throw new Error('The connection closed before the answer finished.')
  } catch (e) {
    if (controller.signal.aborted) {
      answer.status = 'stopped'
      if (!started) loadChats().catch(() => null)
    } else if (started) {
      Object.assign(answer, { status: 'failed', error: (e as Error).message })
    } else {  // Nothing was saved, so give the text back.
      messages.value = before
      draft.value = content
      error.value = (e as Error).message
    }
  } finally {
    if (isCurrent()) {
      running = null
      phase.value = ''
      clearInterval(clock)
    }
    scrollDown()
  }
}

function onEnter(e: KeyboardEvent) {
  if (e.shiftKey || e.isComposing) return
  e.preventDefault()
  send()
}

// Follow the answer, unless the person scrolled up to read.
const scroller = ref<HTMLElement>()
async function scrollDown(force = false) {
  const el = scroller.value
  const near = el && el.scrollHeight - el.scrollTop - el.clientHeight < 80
  if (!force && !near) return
  await nextTick()
  if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
}

const renaming = ref(false)
const newTitle = ref('')
const save = useAction()
function startRename() {
  newTitle.value = title.value
  save.error.value = ''
  renaming.value = true
}
async function rename() {
  if (await save.run(async () => {
    await api('PATCH', `/chat/conversations/${openId.value}`, { title: newTitle.value })
    await loadChats()
  })) renaming.value = false
}
async function remove() {
  if (!confirm(`Delete "${title.value}"? This cannot be undone.`)) return
  try {
    stop()
    await api('DELETE', `/chat/conversations/${openId.value}`)
    chats.value = chats.value.filter((c) => c.id !== openId.value)
    router.push('/tools/chat')
  } catch (e) {
    error.value = (e as Error).message
  }
}
</script>

<template>
  <div class="chat">
    <section class="list" :class="{ open: showList }" aria-label="Your chats">
      <RouterLink class="button new" to="/tools/chat" @click="showList = false">New chat</RouterLink>
      <nav aria-label="Chats">
        <RouterLink v-for="c in chats" :key="c.id" :to="`/tools/chat/${c.id}`" :title="c.title" @click="showList = false">{{ c.title }}</RouterLink>
        <p v-if="loaded && !chats.length" class="muted small">Your chats will appear here. Only you can see them.</p>
      </nav>
    </section>

    <section class="talk">
      <header class="row between">
        <div class="row heading">
          <button class="small toggle" :aria-expanded="showList" @click="showList = !showList">Chats</button>
          <h1>{{ title }}</h1>
        </div>
        <div class="row">
          <template v-if="openId !== null">
            <button class="small" @click="startRename">Rename</button>
            <button class="small danger" @click="remove">Delete</button>
          </template>
          <select v-model="modelId" aria-label="Model" :disabled="!models.length">
            <option v-if="!models.length" :value="null">No models</option>
            <option v-for="m in models" :key="m.id" :value="m.id">{{ m.name }}</option>
          </select>
        </div>
      </header>

      <div ref="scroller" class="scroll">
        <div class="column">
          <p v-if="loaded && !models.length" class="notice warn">No chat model is available yet. An admin can add one under Endpoints.</p>
          <div v-else-if="loaded && openId === null && !messages.length" class="empty">
            <span class="mark"><Logo :size="40" /></span>
            <h2>What would you like to ask?</h2>
            <p class="muted">Pick a model at the top right. You can switch at any time to compare answers.</p>
          </div>

          <template v-for="(m, i) in messages" :key="i">
            <div v-if="m.role === 'user'" class="question">{{ m.content }}</div>
            <article v-else class="stack reply">
              <details v-if="m.thinking">
                <summary>{{ m.status === 'writing' && phase === 'thinking' ? 'Show thinking' : m.thinking_ms ? `Thought for ${duration(m.thinking_ms)}` : 'Thinking' }}</summary>
                <div class="thinking">{{ m.thinking }}</div>
              </details>
              <AnswerText v-if="m.content" :text="m.content" />
              <p v-if="m.status === 'writing'" class="status"><span class="dot" aria-hidden="true" /><span role="status">{{ label }}</span><span class="num">{{ seconds }}s</span></p>
              <template v-else>
                <p v-if="m.status === 'failed'" class="notice" role="alert">{{ m.error }}</p>
                <p v-if="m.status === 'truncated'" class="notice warn">The answer reached the model's output limit and was cut off.</p>
                <p class="muted small num">{{ m.model }}<template v-if="m.duration_ms">, {{ duration(m.duration_ms) }}</template><template v-if="m.status === 'stopped'">, stopped</template></p>
              </template>
            </article>
          </template>
        </div>
      </div>

      <form class="column compose" @submit.prevent="send">
        <p v-if="error" class="notice" role="alert">{{ error }}</p>
        <div class="box">
          <textarea v-model="draft" rows="2" maxlength="50000" aria-label="Message" placeholder="Write a message" autofocus @keydown.enter="onEnter" />
          <button v-if="phase" type="button" @click="stop">Stop</button>
          <button v-else class="primary" :disabled="!draft.trim() || modelId === null">Send</button>
        </div>
        <p class="muted small">Enter sends. Shift+Enter adds a line. Models can be wrong, so check important answers.</p>
      </form>
    </section>
  </div>

  <FormDialog v-if="renaming" title="Rename chat" :busy="save.busy.value" :error="save.error.value" @save="rename" @close="renaming = false">
    <label>Name<input v-model="newTitle" required maxlength="200" /></label>
  </FormDialog>
</template>

<style scoped>
.chat { display: grid; grid-template-columns: 232px minmax(0, 1fr); height: 100%; min-height: 0; }
.list { grid-template-columns: minmax(0, 1fr); border-right: 1px solid var(--line); padding: 20px 12px; display: grid; grid-template-rows: auto minmax(0, 1fr); gap: 14px; min-height: 0; }
.new { text-align: center; text-decoration: none; }
.new:hover { background: var(--sunken); }
.list nav { overflow-y: auto; display: grid; gap: 2px; align-content: start; }
.list nav p { padding: 0 12px; }
.list nav a { color: var(--muted); text-decoration: none; padding: 7px 12px; border-radius: 6px; font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.list nav a:hover { color: var(--text); background: var(--sunken); }
.list nav a.router-link-exact-active { color: var(--text); background: var(--sunken); font-weight: 600; }

.talk { display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: auto minmax(0, 1fr) auto; min-width: 0; min-height: 0; }
header { padding: 14px 24px; border-bottom: 1px solid var(--line); flex-wrap: nowrap; }
.heading { min-width: 0; flex-wrap: nowrap; }
h1 { font-size: 16px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
header .row { flex-wrap: nowrap; }
header > .row:last-child { flex: none; }
header select { width: auto; max-width: 240px; padding: 4px 8px; }
.toggle { display: none; }

.scroll { overflow-y: auto; }
.column { width: 100%; max-width: 768px; margin: 0 auto; padding: 24px; }
.scroll .column { display: grid; grid-template-columns: minmax(0, 1fr); gap: 24px; }
.empty { padding-top: 14vh; display: grid; gap: 6px; }
.empty h2 { font-size: 22px; }
.mark { display: grid; place-items: center; width: 60px; height: 60px; background: var(--rail); border-radius: 8px; margin-bottom: 10px; }
.question { justify-self: end; max-width: 85%; background: var(--sunken); border-radius: 10px; padding: 10px 14px; white-space: pre-wrap; overflow-wrap: anywhere; }
.reply { min-width: 0; grid-template-columns: minmax(0, 1fr); gap: 10px; }
summary { cursor: pointer; color: var(--muted); font-size: 14px; }
.thinking { margin-top: 8px; padding-left: 14px; border-left: 3px solid var(--line); color: var(--muted); font-size: 14px; white-space: pre-wrap; overflow-wrap: anywhere; }
.status { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: 14px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--accent); animation: pulse 1.2s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: 0.25; } }
@media (prefers-reduced-motion: reduce) { .dot { animation: none; } }

.compose { padding-top: 8px; padding-bottom: 14px; display: grid; gap: 8px; }
.box { display: flex; align-items: flex-end; gap: 10px; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 8px; }
.box:focus-within { border-color: var(--focus); }
.box textarea { border: 0; background: none; resize: none; min-height: 0; max-height: 220px; field-sizing: content; }
.box textarea:focus-visible { outline: none; }

@media (max-width: 900px) {
  .chat { grid-template-columns: minmax(0, 1fr); }
  .list { display: none; }
  .list.open { display: grid; border-right: 0; border-bottom: 1px solid var(--line); max-height: 40vh; }
  .chat:has(.list.open) { grid-template-rows: auto minmax(0, 1fr); }
  .toggle { display: inline-block; }
  header { padding: 12px 16px; flex-wrap: wrap; }
  .column { padding-left: 16px; padding-right: 16px; }
}
</style>
