/**
 * Gọi khối api và đọc SSE.
 *
 * Đây là "hợp đồng" với khối api: kiểu dữ liệu ở đây khớp `api/app/schemas.py`
 * (kế hoạch mục 8.3). Đổi một bên thì đổi bên kia.
 * Đọc SSE bằng fetch + ReadableStream (EventSource chỉ hỗ trợ GET):
 * https://github.com/rexxars/eventsource-parser
 */
import { EventSourceParserStream } from 'eventsource-parser/stream'

export type Mode = 'docs' | 'chat'
export type Source = 'docs' | 'web' | 'chat' | 'none' | 'clarify' | 'blocked'
export type MessageStatus = 'done' | 'stopped' | 'error'

/** Mã lỗi của lõi (core/src/api_types.rs, ErrorCode) */
export type ErrorCode =
  | 'rate_limited'
  | 'web_search_quota'
  | 'model_quota'
  | 'overloaded'
  | 'timeout'
  | 'upstream'
  | 'invalid'

export type FileRef = { name: string; page: number | null }
export type LinkRef = { url: string; title: string }

export type Conversation = {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  content: string
  mode: Mode
  model: string | null
  thinking_level: string | null
  source: Source | null
  files: FileRef[]
  links: LinkRef[]
  search_suggestions: string | null
  input_tokens: number | null
  output_tokens: number | null
  thought_tokens: number | null
  latency_ms: number | null
  status: MessageStatus
  /** Câu báo lỗi của lõi khi status = error */
  error: string | null
  created_at: string
}

export type ModelInfo = { id: string; label: string; thinking_levels: string[] }
export type ModelsResponse = {
  default_model: string
  default_thinking_level: string
  models: ModelInfo[]
}

export type DocumentStatus = 'processing' | 'ready' | 'failed'
export type DocumentItem = {
  id: string
  display_name: string
  topic: string | null
  /** Kho chứa tài liệu dạng fileSearchStores/... */
  store: string | null
  size_bytes: number
  status: DocumentStatus
  created_at: string
}

/** Một kho tài liệu (api/app/schemas.py, StoreOut). `enabled`: chế độ Tài liệu có tìm trong kho này. */
export type StoreItem = {
  id: string
  name: string
  display_name: string
  enabled: boolean
  document_count: number
  created_at: string
}

export type SendMessageBody = {
  message: string
  mode: Mode
  model?: string | null
  thinking_level?: string | null
  web_search: boolean
  regenerate?: boolean
}

/** Sự kiện SSE của `POST /api/conversations/{id}/messages`. */
export type StreamEvent =
  | {
      event: 'start'
      data: { conversation_id: string; user_message_id: string; assistant_message_id: string }
    }
  | { event: 'status'; data: { text: string } }
  | { event: 'text'; data: { text: string } }
  | {
      event: 'sources'
      data: {
        source: Source
        files: FileRef[]
        links: LinkRef[]
        search_suggestions: string | null
      }
    }
  | {
      event: 'usage'
      data: { input: number; output: number; thought: number; model: string; thinking_level: string }
    }
  | { event: 'done'; data: { latency_ms: number } }
  | { event: 'error'; data: { code: ErrorCode; message: string } }

/** Lỗi HTTP có câu thông báo đọc được cho người dùng. */
export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, init)
  if (!resp.ok) throw new ApiError(resp.status, await errorMessage(resp))
  if (resp.status === 204) return undefined as T
  return (await resp.json()) as T
}

/** Lấy câu thông báo từ `detail` của FastAPI, không có thì dùng mã HTTP. */
async function errorMessage(resp: Response): Promise<string> {
  try {
    const body = (await resp.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return body.detail
  } catch {
    // body không phải JSON: dùng câu chung bên dưới
  }
  if (resp.status >= 500) return 'Máy chủ đang lỗi hoặc chưa chạy. Thử lại sau ít phút.'
  return `Yêu cầu không thành công (HTTP ${resp.status}).`
}

const json = (body: unknown): RequestInit => ({
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  models: () => request<ModelsResponse>('/api/models'),

  conversations: () => request<Conversation[]>('/api/conversations'),
  createConversation: () =>
    request<Conversation>('/api/conversations', { method: 'POST', ...json({}) }),
  renameConversation: (id: string, title: string) =>
    request<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', ...json({ title }) }),
  deleteConversation: (id: string) =>
    request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),
  messages: (id: string) => request<Message[]>(`/api/conversations/${id}/messages`),

  documents: () => request<DocumentItem[]>('/api/documents'),
  stores: () => request<StoreItem[]>('/api/stores'),
  createStore: (displayName: string) =>
    request<StoreItem>('/api/stores', { method: 'POST', ...json({ display_name: displayName }) }),
  updateStore: (id: string, body: { display_name?: string; enabled?: boolean }) =>
    request<StoreItem>(`/api/stores/${id}`, { method: 'PATCH', ...json(body) }),
  deleteStore: (id: string) => request<void>(`/api/stores/${id}`, { method: 'DELETE' }),
  /** `store` trống thì api nạp vào kho tạo đầu tiên */
  uploadDocument: (file: File, topic: string, store: string | null) => {
    const form = new FormData()
    form.append('file', file)
    if (topic.trim()) form.append('topic', topic.trim())
    if (store) form.append('store', store)
    return request<DocumentItem>('/api/documents', { method: 'POST', body: form })
  },
  deleteDocument: (id: string) => request<void>(`/api/documents/${id}`, { method: 'DELETE' }),
}

/**
 * Gửi tin nhắn và trả từng sự kiện SSE. `signal` hủy thì đóng kết nối:
 * khối api lưu phần chữ đã nhận với trạng thái "stopped" và lõi ngừng gọi Gemini.
 */
export async function* streamMessage(
  conversationId: string,
  body: SendMessageBody,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const resp = await fetch(`/api/conversations/${conversationId}/messages`, {
    method: 'POST',
    signal,
    ...json(body),
  })
  if (!resp.ok || !resp.body) throw new ApiError(resp.status, await errorMessage(resp))

  const events = resp.body
    .pipeThrough(new TextDecoderStream())
    .pipeThrough(new EventSourceParserStream())
  const reader = events.getReader()
  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) return
      if (!value.event) continue
      yield { event: value.event, data: JSON.parse(value.data) } as StreamEvent
    }
  } finally {
    reader.releaseLock()
  }
}
