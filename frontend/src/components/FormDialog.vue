<script setup lang="ts">
import { onMounted, ref } from 'vue'

defineProps<{ title: string; busy: boolean; error: string; submit?: string }>()
const emit = defineEmits<{ save: []; close: [] }>()
const dialog = ref<HTMLDialogElement>()
onMounted(() => dialog.value?.showModal())
</script>

<template>
  <dialog ref="dialog" :aria-label="title" @close="emit('close')">
    <form class="stack" @submit.prevent="emit('save')">
      <h2>{{ title }}</h2>
      <slot />
      <p v-if="error" class="notice" role="alert">{{ error }}</p>
      <div class="row">
        <button class="primary" :disabled="busy">{{ busy ? 'Saving...' : (submit ?? 'Save') }}</button>
        <button type="button" @click="dialog?.close()">Cancel</button>
      </div>
    </form>
  </dialog>
</template>
