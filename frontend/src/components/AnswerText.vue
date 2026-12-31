<script setup lang="ts">
import DOMPurify from 'dompurify'
import { marked } from 'marked'
import { computed } from 'vue'

const props = defineProps<{ text: string }>()

// Model output is untrusted. Images stay out: loading one could send chat text to another website.
const allowed = {
  ALLOWED_TAGS: ['p', 'br', 'hr', 'strong', 'em', 'del', 'code', 'pre', 'blockquote', 'ul', 'ol', 'li', 'a',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'table', 'thead', 'tbody', 'tr', 'th', 'td'],
  ALLOWED_ATTR: ['href', 'start', 'align'],
  ADD_URI_SAFE_ATTR: ['start', 'align'],  // Not links, so the link rule below must not remove them.
  ALLOWED_URI_REGEXP: /^(https?:|mailto:)/i,
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false,
}
const html = computed(() => DOMPurify.sanitize(marked.parse(props.text, { async: false, breaks: true }), allowed))

/** Links open in a new tab, so the chat stays where it is. */
function openLink(e: MouseEvent) {
  const link = (e.target as HTMLElement).closest('a')
  if (!link) return
  e.preventDefault()
  if (link.href) window.open(link.href, '_blank', 'noopener,noreferrer')
}
</script>

<template><div class="answer" @click="openLink" v-html="html" /></template>

<style scoped>
.answer { overflow-wrap: anywhere; }
.answer :deep(> * + *) { margin-top: 12px; }
.answer :deep(ul), .answer :deep(ol) { margin-bottom: 0; padding-left: 24px; }
.answer :deep(li + li) { margin-top: 4px; }
.answer :deep(h1), .answer :deep(h2), .answer :deep(h3), .answer :deep(h4) { font-size: 16px; margin-bottom: 0; }
.answer :deep(pre) { background: var(--sunken); border-radius: 6px; padding: 12px 14px; overflow-x: auto; white-space: pre; }
.answer :deep(:not(pre) > code) { background: var(--sunken); border-radius: 4px; padding: 1px 5px; }
.answer :deep(blockquote) { margin: 12px 0 0; padding-left: 14px; border-left: 3px solid var(--line); color: var(--muted); }
.answer :deep(table) { display: block; overflow-x: auto; width: fit-content; max-width: 100%; }
.answer :deep(th), .answer :deep(td) { padding: 6px 12px; border: 1px solid var(--line); }
</style>
