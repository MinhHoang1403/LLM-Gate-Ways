/**
 * Gọi khối api và đọc SSE.
 *
 * Đây là "hợp đồng" với khối api: kiểu dữ liệu ở đây khớp `api/app/schemas.py`
 * (kế hoạch mục 8.3). Đổi một bên thì đổi bên kia.
 * Đọc SSE bằng fetch + ReadableStream (EventSource chỉ hỗ trợ GET):
 * https://github.com/rexxars/eventsource-parser
 *
 * Đăng nhập dùng cookie HttpOnly do api đặt (trình duyệt tự gửi, JavaScript không đọc được).
 * Mọi yêu cầu sửa dữ liệu gửi kèm header X-CSRF-Token lấy từ `GET /api/auth/me`
 * (OWASP CSRF Prevention, docs/ke-hoach-dang-nhap-phan-quyen.md mục 4.5).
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

// --- Đăng nhập, tài khoản, workspace (api/app/schemas.py) ---

export type Role = 'platform_admin' | 'workspace_admin' | 'member' | 'user' | 'guest'
export type WorkspaceRef = { id: string; name: string }

export type MeUser = {
  id: string
  username: string
  display_name: string
  role: Role
  must_change_password: boolean
}

/** Giới hạn của khách dùng thử (api/app/schemas.py, GuestInfo). */
export type GuestInfo = {
  retention_days: number
  max_stores: number
  max_files: number
  max_file_mb: number
}

/** Kho mẫu chỉ đọc khách hỏi được (api/app/schemas.py, DemoStoreOut). */
export type DemoStore = { display_name: string; documents: DocumentItem[] }

/**
 * `user` null = chưa đăng nhập. `daily_limit` null = không giới hạn.
 * `allow_guests`: chưa đăng nhập thì tự tạo khách dùng thử; `guest` chỉ có với khách.
 * `sample_questions`: câu gợi ý theo kho mẫu (khách và người thuộc cửa hàng mẫu).
 */
export type Me = {
  user: MeUser | null
  workspace: WorkspaceRef | null
  workspace_suspended: boolean
  csrf_token: string | null
  allow_registration: boolean
  password_min_length: number
  daily_used: number
  daily_limit: number | null
  allow_guests: boolean
  sample_questions: string[]
  guest: GuestInfo | null
}

export type UserItem = {
  id: string
  username: string
  display_name: string
  role: Role
  workspace: WorkspaceRef | null
  is_active: boolean
  must_change_password: boolean
  locked: boolean
  created_at: string
  last_login_at: string | null
}

export type UserUpdate = {
  display_name?: string
  is_active?: boolean
  workspace_id?: string
  remove_from_workspace?: boolean
  workspace_role?: 'admin' | 'member'
}

export type WorkspaceItem = {
  id: string
  name: string
  is_active: boolean
  /** Cửa hàng mẫu: khách dùng thử hỏi được các kho đang bật của nó (chỉ đọc) */
  is_demo: boolean
  member_count: number
  admin_count: number
  store_count: number
  document_count: number
  created_at: string
}

export type UnassignedStore = {
  id: string
  name: string
  display_name: string
  document_count: number
  created_at: string
}

export type AuditItem = {
  id: string
  created_at: string
  actor_name: string
  workspace_name: string | null
  action: string
  target: string | null
  detail: Record<string, unknown>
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

let csrfToken: string | null = null

/** Ghi mã chống CSRF của phiên hiện tại (đọc từ /api/auth/me hoặc kết quả đăng nhập). */
export function setCsrfToken(token: string | null) {
  csrfToken = token
}

/** Thêm X-CSRF-Token vào yêu cầu sửa dữ liệu. */
function withCsrf(init: RequestInit = {}): RequestInit {
  const method = (init.method ?? 'GET').toUpperCase()
  if (method === 'GET' || !csrfToken) return init
  const headers = new Headers(init.headers)
  headers.set('X-CSRF-Token', csrfToken)
  return { ...init, headers }
}

/**
 * Phiên hết hạn, bị thu hồi (401), hoặc mã chống CSRF không khớp vì tab khác đã đổi tài khoản
 * (403): báo cho lib/auth.ts đọc lại thông tin đăng nhập.
 */
export const SESSION_EXPIRED_EVENT = 'llm-gateway:session-expired'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, withCsrf(init))
  if ((resp.status === 401 || resp.status === 403) && !path.startsWith('/api/auth/')) {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }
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

  me: () => request<Me>('/api/auth/me'),
  login: (body: { username: string; password: string; remember: boolean }) =>
    request<Me>('/api/auth/login', { method: 'POST', ...json(body) }),
  register: (body: {
    username: string
    display_name: string
    password: string
    remember: boolean
  }) => request<Me>('/api/auth/register', { method: 'POST', ...json(body) }),
  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
  startGuest: () => request<Me>('/api/auth/guest', { method: 'POST' }),
  changePassword: (current_password: string, new_password: string) =>
    request<Me>('/api/auth/password', {
      method: 'POST',
      ...json({ current_password, new_password }),
    }),
  chooseWorkspace: (workspace_id: string | null) =>
    request<Me>('/api/auth/workspace', { method: 'PUT', ...json({ workspace_id }) }),

  users: (params: { q?: string; workspace_id?: string }) => {
    const query = new URLSearchParams()
    if (params.q?.trim()) query.set('q', params.q.trim())
    if (params.workspace_id) query.set('workspace_id', params.workspace_id)
    return request<UserItem[]>(`/api/admin/users?${query}`)
  },
  createUser: (body: {
    username: string
    display_name: string
    password: string
    workspace_id?: string | null
  }) => request<UserItem>('/api/admin/users', { method: 'POST', ...json(body) }),
  updateUser: (id: string, body: UserUpdate) =>
    request<UserItem>(`/api/admin/users/${id}`, { method: 'PATCH', ...json(body) }),
  resetPassword: (id: string, new_password: string) =>
    request<void>(`/api/admin/users/${id}/password`, { method: 'POST', ...json({ new_password }) }),
  deleteUser: (id: string) => request<void>(`/api/admin/users/${id}`, { method: 'DELETE' }),

  workspaces: () => request<WorkspaceItem[]>('/api/admin/workspaces'),
  createWorkspace: (name: string) =>
    request<WorkspaceItem>('/api/admin/workspaces', { method: 'POST', ...json({ name }) }),
  updateWorkspace: (id: string, body: { name?: string; is_active?: boolean; is_demo?: boolean }) =>
    request<WorkspaceItem>(`/api/admin/workspaces/${id}`, { method: 'PATCH', ...json(body) }),
  deleteWorkspace: (id: string, confirmName: string) =>
    request<void>(
      `/api/admin/workspaces/${id}?${new URLSearchParams({ confirm_name: confirmName })}`,
      { method: 'DELETE' },
    ),

  unassignedStores: () => request<UnassignedStore[]>('/api/admin/stores/unassigned'),
  assignStore: (id: string, workspace_id: string) =>
    request<void>(`/api/admin/stores/${id}/assign`, { method: 'POST', ...json({ workspace_id }) }),
  deleteUnassignedStore: (id: string) =>
    request<void>(`/api/admin/stores/${id}`, { method: 'DELETE' }),

  audit: () => request<AuditItem[]>('/api/admin/audit'),

  conversations: () => request<Conversation[]>('/api/conversations'),
  createConversation: () =>
    request<Conversation>('/api/conversations', { method: 'POST', ...json({}) }),
  renameConversation: (id: string, title: string) =>
    request<Conversation>(`/api/conversations/${id}`, { method: 'PATCH', ...json({ title }) }),
  deleteConversation: (id: string) =>
    request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),
  messages: (id: string) => request<Message[]>(`/api/conversations/${id}/messages`),

  documents: () => request<DocumentItem[]>('/api/documents'),
  demoDocuments: () => request<DemoStore[]>('/api/documents/demo'),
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
  const resp = await fetch(
    `/api/conversations/${conversationId}/messages`,
    withCsrf({ method: 'POST', signal, ...json(body) }),
  )
  if (resp.status === 401 || resp.status === 403) {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }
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
