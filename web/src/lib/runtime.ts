/**
 * Nối assistant-ui với khối api.
 *
 * `ChatModelAdapter` là một hàm assistant-ui gọi mỗi khi cần câu trả lời (gửi mới hoặc Tạo lại);
 * ở đây nó gọi `POST /api/conversations/{id}/messages`, đọc SSE và trả dần chữ + metadata
 * (nguồn, token, trạng thái) cho giao diện. Tài liệu:
 * https://www.assistant-ui.com/docs/runtimes/custom/local
 * Tin nhắn cũ nạp vào bằng `initialMessages` của `useLocalRuntime` (đã kiểm ở assistant-ui 0.15).
 */
import type { ChatModelAdapter, ThreadMessageLike } from '@assistant-ui/react'

import { getPreferences } from '@/lib/preferences'
import {
  streamMessage,
  type ErrorCode,
  type FileRef,
  type LinkRef,
  type Message,
  type Source,
} from '@/lib/api'

/** Thông tin kèm theo mỗi câu trả lời, đọc ở components/chat. */
export type AnswerMeta = {
  /** "Đang tìm trong tài liệu..." trong lúc chờ chữ đầu tiên */
  status?: string
  source?: Source
  files?: FileRef[]
  links?: LinkRef[]
  searchSuggestions?: string | null
  model?: string
  thinkingLevel?: string
  inputTokens?: number
  outputTokens?: number
  thoughtTokens?: number
  latencyMs?: number
  error?: string
  /** Mã lỗi khi đang trả lời, để hiện nút sửa nhanh (ví dụ tắt Tìm web) */
  errorCode?: ErrorCode
}

type AdapterOptions = {
  /** Trả id hội thoại; hội thoại mới thì tạo ở lần gửi đầu tiên. */
  getConversationId: () => Promise<string>
  /** Id các câu hỏi đã gửi lên api: gửi lại một id đã có nghĩa là bấm Tạo lại. */
  sentIds: Set<string>
  /** Gọi khi một lượt trả lời kết thúc (để làm mới danh sách hội thoại). */
  onSettled: () => void
}

const ERROR_FALLBACK = 'Không nhận được câu trả lời. Kiểm tra các container đang chạy rồi thử lại.'

export function createChatAdapter({
  getConversationId,
  sentIds,
  onSettled,
}: AdapterOptions): ChatModelAdapter {
  return {
    async *run({ messages, abortSignal }) {
      const question = messages.at(-1)
      if (!question || question.role !== 'user') return
      const text = question.content
        .map((part) => (part.type === 'text' ? part.text : ''))
        .join('\n')
        .trim()
      const regenerate = sentIds.has(question.id)
      sentIds.add(question.id)

      const prefs = getPreferences()
      let answer = ''
      const meta: AnswerMeta = {}
      const snapshot = () => ({
        content: [{ type: 'text' as const, text: answer }],
        metadata: { custom: { ...meta } },
      })

      try {
        const conversationId = await getConversationId()
        const events = streamMessage(
          conversationId,
          {
            message: text,
            mode: prefs.mode,
            model: prefs.model,
            thinking_level: prefs.thinkingLevel,
            web_search: prefs.webSearch,
            regenerate,
          },
          abortSignal,
        )
        for await (const ev of events) {
          switch (ev.event) {
            case 'status':
              meta.status = ev.data.text
              break
            case 'text':
              answer += ev.data.text
              meta.status = undefined
              break
            case 'sources':
              meta.source = ev.data.source
              meta.files = ev.data.files
              meta.links = ev.data.links
              meta.searchSuggestions = ev.data.search_suggestions
              break
            case 'usage':
              meta.model = ev.data.model
              meta.thinkingLevel = ev.data.thinking_level
              meta.inputTokens = ev.data.input
              meta.outputTokens = ev.data.output
              meta.thoughtTokens = ev.data.thought
              break
            case 'done':
              meta.latencyMs = ev.data.latency_ms
              break
            case 'error':
              meta.status = undefined
              meta.error = ev.data.message
              meta.errorCode = ev.data.code
              break
            case 'start':
              break
          }
          yield snapshot()
        }
      } catch (err) {
        // Bấm Dừng: assistant-ui tự đánh dấu câu trả lời là đã hủy.
        if (abortSignal.aborted) return
        meta.status = undefined
        meta.error = err instanceof Error && err.message ? err.message : ERROR_FALLBACK
      } finally {
        onSettled()
      }

      if (meta.error) {
        yield {
          ...snapshot(),
          status: { type: 'incomplete', reason: 'error', error: meta.error },
        }
      }
    },
  }
}

/** Đổi tin nhắn đã lưu trong Postgres sang dạng assistant-ui hiển thị được. */
export function toThreadMessage(msg: Message): ThreadMessageLike {
  const createdAt = new Date(msg.created_at)
  if (msg.role === 'user') {
    return { id: msg.id, role: 'user', content: msg.content, createdAt }
  }
  const meta: AnswerMeta = {
    source: msg.source ?? undefined,
    files: msg.files,
    links: msg.links,
    searchSuggestions: msg.search_suggestions,
    model: msg.model ?? undefined,
    thinkingLevel: msg.thinking_level ?? undefined,
    inputTokens: msg.input_tokens ?? undefined,
    outputTokens: msg.output_tokens ?? undefined,
    thoughtTokens: msg.thought_tokens ?? undefined,
    latencyMs: msg.latency_ms ?? undefined,
    error:
      msg.status === 'error'
        ? (msg.error ?? 'Lần trả lời này bị lỗi. Bấm Thử lại để hỏi lại.')
        : undefined,
  }
  const status: ThreadMessageLike['status'] =
    msg.status === 'done'
      ? { type: 'complete', reason: 'stop' }
      : msg.status === 'stopped'
        ? { type: 'incomplete', reason: 'cancelled' }
        : { type: 'incomplete', reason: 'error', error: meta.error }
  return {
    id: msg.id,
    role: 'assistant',
    content: [{ type: 'text', text: msg.content }],
    createdAt,
    status,
    metadata: { custom: meta },
  }
}
