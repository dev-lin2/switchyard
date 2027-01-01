<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import Icon from '../components/Icon.vue'
import { streamEvents, type ReadEvent, type ReadPage } from '../api'
import { bytes } from '../util'

const file = ref<File | null>(null)
const dragging = ref(false)
const asImage = ref(false)
const model = ref('')
const refused = ref(false)
const types = ['.pdf', '.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff', '.bmp']
function choose(chosen?: File) {
  dragging.value = false
  if (!chosen || state.value === 'reading') return
  // A dropped file skips the picker's own filter. The server checks the content as well.
  refused.value = !types.some((t) => chosen.name.toLowerCase().endsWith(t))
  file.value = refused.value ? null : chosen
}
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
  body.append('read_as_image', String(asImage.value))
  source.value = file.value.name
  pages.value = []
  total.value = seconds.value = 0
  error.value = ''
  copied.value = false
  state.value = 'reading'
  clock = setInterval(() => seconds.value++, 1000)
  try {
    await streamEvents<ReadEvent>('/image-to-text', body, controller.signal, (e) => {
      if (e.type === 'start') { total.value = e.pages; model.value = e.model }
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
    <label class="drop" :class="{ dragging, off: state === 'reading' }" @dragover.prevent="dragging = true" @dragleave="dragging = false" @drop.prevent="choose($event.dataTransfer?.files[0])">
      <input type="file" :disabled="state === 'reading'" :accept="types.join()" @change="choose(($event.target as HTMLInputElement).files?.[0])" />
      <Icon name="file" :size="32" />
      <span><strong>{{ file ? file.name : 'Drop a file here, or click to choose one' }}</strong><span class="hint">{{ file ? `${bytes(file.size)}. Click to choose a different file.` : 'PDF, PNG, JPEG, WebP, TIFF or BMP' }}</span></span>
    </label>
    <p v-if="refused" class="notice" role="alert">That kind of file cannot be read. Choose a PDF or a picture.</p>
    <label class="check"><input v-model="asImage" type="checkbox" :disabled="state === 'reading'" />
      <span>Read PDF pages as images<span class="hint block">Much slower. Use it if the text comes out wrong or something is missing.</span></span></label>
    <div class="row">
      <button v-if="state === 'reading'" type="button" @click="stop">Stop</button>
      <button v-else class="primary" :disabled="!file">Extract text</button>
    </div>
    <div v-if="state === 'reading'" class="stack progress">
      <div class="row between"><strong role="status">{{ progress }}</strong><span class="muted num">{{ time }}</span></div>
      <progress :value="total ? pages.length : undefined" :max="total || 1" :aria-label="progress" />
      <p class="muted small">Scans and pictures can take a few minutes each. Keep this page open, or the work stops.</p>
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
      <div class="row between"><h3>Page {{ p.page }}</h3><span class="muted small">{{ p.source === 'file' ? 'Text taken from the PDF' : `Read by ${model}` }}</span></div>
      <p v-if="!p.complete" class="notice warn">Some text is missing. Ask an admin to raise the model's max output.</p>
      <pre>{{ p.text || 'No text was found.' }}</pre>
    </article>
  </section>
</template>

<style scoped>
.drop { position: relative; display: flex; align-items: center; gap: 16px; padding: 24px 20px; border: 2px dashed var(--line); border-radius: 6px; cursor: pointer; overflow-wrap: anywhere; }
.drop > svg { color: var(--accent); }
.drop .hint, .block { display: block; }
.drop input { position: absolute; inset: 0; opacity: 0; pointer-events: none; }
.drop:hover, .drop.dragging { border-color: var(--accent); background: var(--sunken); }
.drop:focus-within { outline: 2px solid var(--focus); outline-offset: 2px; }
.drop.off { opacity: 0.6; cursor: default; }
.progress { gap: 8px; }
progress { width: 100%; height: 8px; accent-color: var(--accent); }
</style>
