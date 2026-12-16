/**
 * Một tin nhắn trong khung chat.
 * - Câu hỏi: bong bóng nền nhạt bên phải.
 * - Câu trả lời: chữ Markdown toàn bề ngang cột, trạng thái chờ, lỗi + Thử lại,
 *   tem nguồn, dòng thông số (model · mức suy luận · thời gian · token), nút Sao chép / Tạo lại.
 * Metadata (nguồn, token...) do lib/runtime.ts gắn vào `metadata.custom`.
 */
import { ActionBarPrimitive, MessagePrimitive, useAuiState } from '@assistant-ui/react'
import { Check, Copy, RotateCcw, TriangleAlert } from 'lucide-react'

import { MarkdownText } from '@/components/chat/MarkdownText'
import { SourceCards } from '@/components/chat/SourceCards'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { ErrorCode } from '@/lib/api'
import { formatNumber, formatSeconds, thinkingLabel } from '@/lib/format'
import { setPreferences } from '@/lib/preferences'
import type { AnswerMeta } from '@/lib/runtime'

export function UserMessage() {
  return (
    <MessagePrimitive.Root className="flex justify-end py-4">
      <div className="max-w-[85%] rounded-2xl rounded-br-md bg-secondary px-4 py-2.5 text-[0.9375rem] leading-relaxed break-words whitespace-pre-wrap text-secondary-foreground">
        <MessagePrimitive.Parts />
      </div>
    </MessagePrimitive.Root>
  )
}

/** Chấm nhấp nháy + câu trạng thái trong lúc chờ chữ đầu tiên. */
function Pending({ text }: { text: string }) {
  return (
    <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
      <span className="relative flex size-2">
        <span className="absolute inline-flex size-full animate-ping rounded-full bg-primary/60" />
        <span className="relative inline-flex size-2 rounded-full bg-primary" />
      </span>
      {text}
    </p>
  )
}

/**
 * Tạo lại / Thử lại chỉ có ở câu trả lời cuối: khối api luôn trả lời lại câu hỏi cuối cùng
 * (api/app/routers/conversations.py, prepare_turn), nên câu cũ hơn không có nút này.
 */
/**
 * Nút sửa nhanh cho lỗi đã biết cách xử lý: đổi lựa chọn trong ô nhập rồi hỏi lại ngay.
 * Bộ nối (lib/runtime.ts) đọc lựa chọn lúc gửi, nên đổi trước rồi Reload là đủ.
 */
const QUICK_FIX: Partial<Record<ErrorCode, { label: string; apply: () => void }>> = {
  web_search_quota: {
    label: 'Tắt Tìm web và thử lại',
    apply: () => setPreferences({ webSearch: false }),
  },
  model_quota: {
    label: 'Dùng model mặc định và thử lại',
    apply: () => setPreferences({ model: null, thinkingLevel: null }),
  },
}

function ErrorNotice({ message, code }: { message: string; code?: ErrorCode }) {
  const isLast = useAuiState((s) => s.message.isLast)
  const fix = code ? QUICK_FIX[code] : undefined
  return (
    <div
      role="alert"
      className="flex flex-col gap-3 rounded-lg bg-danger-soft px-4 py-3 text-sm sm:flex-row sm:items-center"
    >
      <div className="flex flex-1 items-start gap-2">
        <TriangleAlert className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
        <p className="text-foreground">{message}</p>
      </div>
      {isLast && (
        <div className="flex shrink-0 flex-wrap gap-2">
          {fix && (
            // Radix Slot chạy onClick của nút trước, rồi mới Reload: lựa chọn đã đổi khi gửi lại
            <ActionBarPrimitive.Reload asChild>
              <Button size="sm" onClick={fix.apply}>
                {fix.label}
              </Button>
            </ActionBarPrimitive.Reload>
          )}
          <ActionBarPrimitive.Reload asChild>
            <Button size="sm" variant="outline" className="border-destructive/20 bg-card">
              <RotateCcw aria-hidden />
              Thử lại
            </Button>
          </ActionBarPrimitive.Reload>
        </div>
      )}
    </div>
  )
}

/** Dòng thông số nhỏ: model · mức suy luận · thời gian · token. */
function Stats({ meta }: { meta: AnswerMeta }) {
  const parts: string[] = []
  if (meta.model) parts.push(meta.model)
  if (meta.thinkingLevel) parts.push(`suy luận ${thinkingLabel(meta.thinkingLevel).toLowerCase()}`)
  if (meta.latencyMs != null) parts.push(formatSeconds(meta.latencyMs))
  if (meta.inputTokens != null && meta.outputTokens != null) {
    let tokens = `${formatNumber(meta.inputTokens)} vào · ${formatNumber(meta.outputTokens)} ra`
    if (meta.thoughtTokens) tokens += ` · ${formatNumber(meta.thoughtTokens)} suy nghĩ`
    parts.push(`${tokens} token`)
  }
  if (parts.length === 0) return null
  return <p className="tabular font-mono text-[11px] text-muted-foreground">{parts.join(' · ')}</p>
}

function IconAction({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

function AnswerActions() {
  const isCopied = useAuiState((s) => s.message.isCopied)
  const isLast = useAuiState((s) => s.message.isLast)
  return (
    <ActionBarPrimitive.Root hideWhenRunning autohide="never" className="flex items-center gap-0.5">
      <IconAction label={isCopied ? 'Đã sao chép' : 'Sao chép câu trả lời'}>
        <ActionBarPrimitive.Copy asChild>
          <Button size="icon-sm" variant="ghost" aria-label="Sao chép câu trả lời">
            {isCopied ? <Check aria-hidden /> : <Copy aria-hidden />}
          </Button>
        </ActionBarPrimitive.Copy>
      </IconAction>
      {isLast && (
        <IconAction label="Tạo lại câu trả lời">
          <ActionBarPrimitive.Reload asChild>
            <Button size="icon-sm" variant="ghost" aria-label="Tạo lại câu trả lời">
              <RotateCcw aria-hidden />
            </Button>
          </ActionBarPrimitive.Reload>
        </IconAction>
      )}
    </ActionBarPrimitive.Root>
  )
}

export function AssistantMessage() {
  const meta = useAuiState((s) => s.message.metadata.custom) as AnswerMeta
  const status = useAuiState((s) => s.message.status)
  const hasText = useAuiState((s) =>
    s.message.content.some((p) => p.type === 'text' && p.text.length > 0),
  )
  const running = status?.type === 'running'
  const stopped = status?.type === 'incomplete' && status.reason === 'cancelled'

  return (
    <MessagePrimitive.Root className="flex flex-col gap-3 py-4">
      {running && !hasText && <Pending text={meta.status ?? 'Đang trả lời...'} />}
      {hasText && (
        <div>
          <MessagePrimitive.Parts components={{ Text: MarkdownText }} />
        </div>
      )}
      {meta.error && <ErrorNotice message={meta.error} code={meta.errorCode} />}
      {stopped && (
        <p className="text-xs text-muted-foreground">
          {hasText ? 'Đã dừng. Phần chữ trên đã được lưu.' : 'Đã dừng trước khi có câu trả lời.'}
        </p>
      )}
      {!running && (
        <>
          <SourceCards
            source={meta.source}
            files={meta.files}
            links={meta.links}
            searchSuggestions={meta.searchSuggestions}
          />
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
            <Stats meta={meta} />
            {!meta.error && <AnswerActions />}
          </div>
        </>
      )}
    </MessagePrimitive.Root>
  )
}
