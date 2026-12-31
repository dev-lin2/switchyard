<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { streamEvents, type ReadEvent, type ReadPage } from '../api'

const file = ref<File | null>(null)
const pages = ref<ReadPage[]>([])
const total = ref(0)
const source = ref('')  // The file the results came from.
const state = ref<'idle' | 'reading' | 'done' | 'stopped' | 'failed'>('idle')
const error = ref('')
const seconds = ref(0)
const copied = ref(false)
let running: AbortController | null = null
let clock: ReturnType<typeof setInterval> | undefined

const text = computed(() => pages.value.map((p) => p.text).join('\n\n'))
const time = computed(() => {
  const s = seconds.value
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}s`
})
const progress = computed(() => {
  if (!total.value) return 'Preparing the file'
  return `Reading page ${Math.min(pages.value.length + 1, total.value)} of ${total.value}`
})
const summary = computed(() => {
  const count = `${pages.value.length} of ${total.value} ${total.value === 1 ? 'page' : 'pages'}`
  return state.value === 'done' ? `Finished. Read ${count} in ${time.value}.` : `Stopped after ${count}.`
})

async function read() {
  if (!file.value || running) return
  const controller = running = new AbortController()
  const body = new FormData()
  body.append('file', file.value)
  source.value = file.value.name
  pages.value = []
  total.value = seconds.value = 0
  error.value = ''
  copied.value = false
  state.value = 'reading'
  clock = setInterval(() => seconds.value++, 1000)
  try {
    await streamEvents<ReadEvent>('/image-to-text', body, controller.signal, (e) => {
      if (e.type === 'start') total.value = e.pages
      else if (e.type === 'page') pages.value.push(e)
      else if (e.type === 'error') throw new Error(e.message)
      else state.value = 'done'
    })
    if (state.value === 'reading') throw new Error('The connection closed before the file was finished.')
  } catch (e) {
    state.value = controller.signal.aborted ? 'stopped' : 'failed'
    if (!controller.signal.aborted) error.value = (e as Error).message
  } finally {
    running = null
    clearInterval(clock)
  }
}
const stop = () => running?.abort()
onUnmounted(stop)

async function copy() {
  try { await navigator.clipboard.writeText(text.value); copied.value = true } catch { copied.value = false }
}
function download() {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([text.value], { type: 'text/plain;charset=utf-8' }))
  link.download = source.value.replace(/\.[^.]+$/, '') + '.txt'
  link.click()
  URL.revokeObjectURL(link.href)
}
</script>

<template>
  <div class="stack"><h1>Image to text</h1><p class="muted">Get the text out of a PDF or picture. Files and results are not stored.</p></div>

  <form class="panel stack" @submit.prevent="read">
    <label>File<span class="hint">PDF, PNG, JPEG, WebP, TIFF or BMP</span>
      <input type="file" required :disabled="state === 'reading'" accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp" @change="file = ($event.target as HTMLInputElement).files?.[0] ?? null" />
    </label>
    <div class="row">
      <button v-if="state === 'reading'" type="button" @click="stop">Stop</button>
      <button v-else class="primary" :disabled="!file">Extract text</button>
    </div>
    <div v-if="state === 'reading'" class="stack progress">
      <div class="row between"><strong role="status">{{ progress }}</strong><span class="muted num">{{ time }}</span></div>
      <progress :value="total ? pages.length : undefined" :max="total || 1" :aria-label="progress" />
      <p class="muted small">Large pages can take a few minutes each. Keep this page open, or the work stops.</p>
    </div>
    <p v-if="error" class="notice" role="alert">{{ error }}{{ pages.length ? ' The pages below were read before this happened.' : '' }}</p>
  </form>

  <section v-if="pages.length" class="stack">
    <div class="row between">
      <div><h2>{{ source }}</h2><p v-if="state !== 'reading'" class="muted" role="status">{{ summary }}</p></div>
      <div class="row">
        <button class="small" @click="copy">{{ copied ? 'Copied' : 'Copy text' }}</button>
        <button class="small" @click="download">Download as text</button>
      </div>
    </div>
    <article v-for="p in pages" :key="p.page" class="panel stack">
      <h3>Page {{ p.page }}</h3>
      <p v-if="!p.complete" class="notice warn">Some text is missing. Ask an admin to raise the model's max output.</p>
      <pre>{{ p.text || 'No text was found.' }}</pre>
    </article>
  </section>
</template>

<style scoped>
.progress { gap: 8px; }
progress { width: 100%; height: 8px; accent-color: var(--accent); }
</style>
