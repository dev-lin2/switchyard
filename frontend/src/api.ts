import { reactive } from 'vue'

export interface User { id: number; email: string; role: 'admin' | 'viewer'; is_active: boolean }
export interface Provider { id: number; name: string; type: string; base_url: string; has_api_key: boolean; enabled: boolean }
export interface Model {
  id: number; provider_id: number; name: string; num_ctx: number; num_predict: number
  temperature: number | null; keep_alive: string; timeout_s: number; max_concurrent: number; enabled: boolean
}
export interface Endpoint { task: string; model_id: number | null; prompt: string; enabled: boolean }
export interface Agent {
  id: number; name: string; instructions: string; model_id: number; tools: string[]
  max_steps: number; timeout_s: number; enabled: boolean
}
export interface Tool { name: string; description: string; risk: string }
export interface Run {
  id: number; agent_id: number; status: string; input: string; output: string | null; error: string | null
  created_at: string; started_at: string | null; finished_at: string | null
}
export interface Step { position: number; type: string; content: any; created_at: string }
export interface RunDetail extends Run { steps: Step[] }
export interface ApiKey {
  id: number; name: string; prefix: string; scopes: string[]; model_ids: number[]; rate_limit_per_minute: number
  created_at: string; last_used_at: string | null; revoked_at: string | null
}

export interface ChatModel { id: number; name: string; is_default: boolean }
export interface Conversation { id: number; title: string; model_id: number | null; updated_at: string }
export interface ChatMessage {
  id: number; role: 'user' | 'assistant'; content: string; thinking: string; model: string | null
  status: string; error: string | null; thinking_ms: number; duration_ms: number
}
export type ChatEvent =
  | { type: 'start'; conversation: Conversation; question: ChatMessage; answer: ChatMessage }
  | { type: 'thinking' | 'text'; text: string }
  | { type: 'done'; status: string; error: string | null; thinking_ms: number; duration_ms: number }
export interface ReadPage { page: number; text: string; complete: boolean; source: 'file' | 'model' }
export type ReadEvent =
  | { type: 'start'; pages: number; model: string }
  | ({ type: 'page' } & ReadPage)
  | { type: 'done' }
  | { type: 'error'; message: string }

export const session = reactive<{ user: User | null; loaded: boolean }>({ user: null, loaded: false })
export const isAdmin = () => session.user?.role === 'admin'

async function request(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  const headers: Record<string, string> = { 'X-Requested-With': 'ui' }
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers['Content-Type'] = 'application/json'
  let response: Response
  try {
    response = await fetch('/api' + path, {
      method, headers, signal, body: isForm ? body : body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new Error('Cannot reach the server. Check that it is running.')
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    if (response.status === 401 && path !== '/auth/login') session.user = null
    throw new Error(readError(data, response.status))
  }
  return response
}

export async function api<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await request(method, path, body)
  return (response.status === 204 ? null : await response.json().catch(() => null)) as T
}

/** Posts something and calls onEvent for each JSON line of the reply as it arrives. */
export async function streamEvents<T>(path: string, body: unknown, signal: AbortSignal, onEvent: (e: T) => void) {
  const response = await request('POST', path, body, signal)
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) return
    const lines = (buffer + value).split('\n')
    buffer = lines.pop()!
    for (const line of lines) if (line) onEvent(JSON.parse(line))
  }
}

function readError(data: any, status: number): string {
  if (data?.error?.message) return data.error.message
  if (Array.isArray(data?.detail)) {
    return data.detail.map((d: any) => `${String(d.loc?.at(-1) ?? '').replaceAll('_', ' ')}: ${d.msg}`).join('. ')
  }
  return `The request failed (${status}).`
}
