<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, isAdmin } from '../api'
import { useAction } from '../util'

const form = ref<Record<string, number> | null>(null)
const saved = ref(false)
const { busy, error, run } = useAction()
onMounted(() => run(async () => { form.value = await api('GET', '/settings') }))
const save = async () => {
  saved.value = false
  saved.value = await run(async () => { form.value = await api('PUT', '/settings', form.value) })
}
const fields = [
  { key: 'max_upload_mb', label: 'Largest upload (MB)', hint: 'For images and PDFs.', min: 1, max: 200 },
  { key: 'max_pdf_pages', label: 'Most pages per file', hint: 'Each page is a separate model call.', min: 1, max: 500 },
  { key: 'image_max_side', label: 'Resize images to (pixels)', hint: 'Longest side. Larger is sharper, slower and uses more context.', min: 512, max: 8192 },
  { key: 'chat_retention_days', label: 'Keep unused chats for (days)', hint: 'Counted from the last message. Applies to everyone.', min: 1, max: 3650 },
  { key: 'log_retention_days', label: 'Keep logs and agent runs for (days)', hint: 'Older ones are deleted automatically.', min: 1, max: 365 },
]
</script>

<template>
  <h1>Settings</h1>
  <p v-if="error" class="notice" role="alert">{{ error }}</p>
  <form v-if="form" class="panel stack" style="max-width: 520px" @submit.prevent="save" @input="saved = false">
    <label v-for="f in fields" :key="f.key">{{ f.label }}<span class="hint">{{ f.hint }}</span>
      <input v-model.number="form[f.key]" type="number" :min="f.min" :max="f.max" :disabled="!isAdmin()" required /></label>
    <div v-if="isAdmin()" class="row"><button class="primary" :disabled="busy">Save settings</button><span v-if="saved" role="status" class="muted">Settings saved</span></div>
  </form>
</template>
