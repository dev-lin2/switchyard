import { onMounted, onUnmounted, ref } from 'vue'

export function bytes(n: number | null | undefined): string {
  if (n == null) return 'n/a'
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++ }
  return `${n.toFixed(i < 2 || n >= 100 ? 0 : 1)} ${units[i]}`
}

export const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'Never'

export const duration = (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`)

export const taskLabel = (task: string) =>
  ({ chat: 'General chat', coding: 'Coding', image_to_text: 'Image to text', agents: 'Agents', agent: 'Agent', direct: 'Model by name' })[task] ?? task

/** Runs an action while tracking its busy state and error message. */
export function useAction() {
  const busy = ref(false)
  const error = ref('')
  async function run(fn: () => Promise<unknown>): Promise<boolean> {
    busy.value = true
    error.value = ''
    try {
      await fn()
      return true
    } catch (e) {
      error.value = (e as Error).message
      return false
    } finally {
      busy.value = false
    }
  }
  return { busy, error, run }
}

/** Calls fn now and then again after each interval, until the page closes. */
export function usePolling(fn: () => Promise<unknown>, ms: number) {
  let timer: ReturnType<typeof setTimeout> | undefined
  let stopped = false
  const tick = async () => {
    if (!document.hidden) await fn()
    if (!stopped) timer = setTimeout(tick, ms)
  }
  onMounted(tick)
  onUnmounted(() => { stopped = true; clearTimeout(timer) })
}
