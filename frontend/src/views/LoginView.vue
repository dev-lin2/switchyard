<script setup lang="ts">
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { api, session, type User } from '../api'
import { useAction } from '../util'

const form = reactive({ email: '', password: '' })
const { busy, error, run } = useAction()
const router = useRouter()
const signIn = () => run(async () => {
  session.user = await api<User>('POST', '/auth/login', form)
  await router.push('/')
})
</script>

<template>
  <div class="login">
    <form class="panel stack" @submit.prevent="signIn">
      <h1>Switchyard</h1>
      <label>Email<input v-model="form.email" type="email" autocomplete="username" required autofocus /></label>
      <label>Password<input v-model="form.password" type="password" autocomplete="current-password" required /></label>
      <p v-if="error" class="notice" role="alert">{{ error }}</p>
      <button class="primary" :disabled="busy">{{ busy ? 'Signing in...' : 'Sign in' }}</button>
    </form>
  </div>
</template>
