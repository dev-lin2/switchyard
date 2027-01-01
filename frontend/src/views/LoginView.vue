<script setup lang="ts">
import { reactive } from 'vue'
import { useRouter } from 'vue-router'
import { api, session, type User } from '../api'
import Logo from '../components/Logo.vue'
import YardGraphic from '../components/YardGraphic.vue'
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
    <div class="yard">
      <YardGraphic />
      <div class="name"><Logo :size="52" /><h1>Switchyard</h1></div>
      <p>One place for your AI models</p>
    </div>
    <form class="stack" @submit.prevent="signIn">
      <h2>Sign in</h2>
      <label>Email<input v-model="form.email" type="email" autocomplete="username" required autofocus /></label>
      <label>Password<input v-model="form.password" type="password" autocomplete="current-password" required /></label>
      <p v-if="error" class="notice" role="alert">{{ error }}</p>
      <button class="primary" :disabled="busy">{{ busy ? 'Signing in...' : 'Sign in' }}</button>
      <p class="muted small">No account, or forgot your password? Ask your Switchyard admin. <a href="/guide/" target="_blank">Read the guide</a></p>
    </form>
  </div>
</template>

<style scoped>
.login { min-height: 100vh; min-height: 100dvh; display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(340px, 1fr); background: var(--surface); }
.yard { position: relative; overflow: hidden; background: var(--rail); color: #fff; padding: 36px 40px; }
.yard > svg { position: absolute; inset: 124px 0 0; width: 100%; height: calc(100% - 124px); }
.name { position: relative; display: flex; align-items: center; gap: 14px; }
.name h1 { font-size: 38px; }
.yard p { position: relative; color: var(--rail-text); font-size: 17px; margin-top: 4px; padding-left: 66px; }
form { align-self: center; justify-self: center; width: min(340px, 100% - 40px); padding: 32px 0; }
h2 { font-size: 24px; }
@media (max-width: 760px) {
  .login { grid-template-columns: minmax(0, 1fr); grid-template-rows: 210px 1fr; }
  .yard { padding: 20px; }
  .name h1 { font-size: 28px; }
  .yard > svg { inset: 96px 0 0; height: calc(100% - 96px); }
  form { align-self: start; }
}
</style>
