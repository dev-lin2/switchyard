import { watch } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import { api, isAdmin, session, type User } from './api'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('./views/LoginView.vue'), meta: { public: true } },
    { path: '/', component: () => import('./views/OverviewView.vue') },
    { path: '/tools/chat/:id(\\d+)?', component: () => import('./views/ChatView.vue'), meta: { full: true } },
    { path: '/tools/image-to-text', component: () => import('./views/ImageToTextView.vue') },
    { path: '/chat/:id(\\d+)?', redirect: (to) => `/tools${to.path}` },  // Old address
    { path: '/endpoints', component: () => import('./views/EndpointsView.vue') },
    { path: '/agents', component: () => import('./views/AgentsView.vue') },
    { path: '/runs/:id(\\d+)', component: () => import('./views/RunView.vue') },
    { path: '/logs', component: () => import('./views/LogsView.vue') },
    { path: '/access', component: () => import('./views/AccessView.vue'), meta: { admin: true } },
    { path: '/settings', component: () => import('./views/SettingsView.vue') },
    { path: '/:rest(.*)', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  if (!session.loaded) {
    session.user = await api<User>('GET', '/auth/me').catch(() => null)
    session.loaded = true
  }
  if (!to.meta.public && !session.user) return '/login'
  if (to.path === '/login' && session.user) return '/'
  if (to.meta.admin && !isAdmin()) return '/'
})

// Covers sessions that expire while a page is open.
watch(() => session.user, (user) => { if (!user && session.loaded) router.push('/login') })
