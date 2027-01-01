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

/** Short enough for one table line. The year shows only when it is not this year. */
export function shortWhen(iso: string): string {
  const date = new Date(iso)
  const year = date.getFullYear() === new Date().getFullYear() ? undefined : 'numeric'
  return date.toLocaleString(undefined, { day: 'numeric', month: 'short', year, hour: '2-digit', minute: '2-digit' })
}

export const duration = (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`)

export const taskLabel = (task: string) =>
  ({ chat: 'General chat', coding: 'Coding', image_to_text: 'Image to text', agents: 'Agents', agent: 'Agent', direct: 'Model by name' })[task] ?? task

const problems: Record<string, [label: string, help: string]> = {
  truncated: ['Cut short', 'The answer reached the output limit. Raise the max output for this model.'],
  model_timeout: ['Took too long', 'The model did not answer in time. Try a smaller model or a longer timeout.'],
  model_busy: ['Model busy', 'Too many requests were waiting. Try again, or allow more at once.'],
  provider_unreachable: ['Server not reachable', 'Check that the model server is running.'],
  provider_error: ['Model server error', 'The model server failed. Check that the model is installed there.'],
  internal_error: ['Switchyard error', 'Something went wrong inside Switchyard. The server log has details.'],
}
export function statusLabel(status: string): string {
  const text = problems[status]?.[0] ?? status.replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
export const statusHelp = (status: string) => problems[status]?.[1] ?? ''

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

/** Browsers offer navigator.clipboard only on HTTPS and localhost. The older way also works on http://server:port. */
export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch { /* Try the older way. */ }
  const box = document.createElement('textarea')
  box.value = text
  box.style.position = 'fixed'
  box.style.opacity = '0'
  const focused = document.activeElement as HTMLElement | null
  document.body.append(box)
  box.select()
  const copied = document.execCommand('copy')
  box.remove()
  focused?.focus()
  return copied
}
