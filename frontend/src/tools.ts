import type { IconName } from './components/Icon.vue'

/** Features people use directly, in sidebar order. Each needs a route in router.ts. */
export const tools: { name: string; path: string; icon: IconName }[] = [
  { name: 'Chat', path: '/tools/chat', icon: 'chat' },
  { name: 'Image to text', path: '/tools/image-to-text', icon: 'scan' },
]
