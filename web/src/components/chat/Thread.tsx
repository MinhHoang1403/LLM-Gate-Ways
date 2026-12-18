/**
 * Khung chat: danh sách tin nhắn tự cuộn theo chữ mới, màn hình chào khi chưa có tin nhắn,
 * ô nhập dính dưới đáy. Dựng từ các primitive của assistant-ui:
 * https://www.assistant-ui.com/docs/ui/thread
 */
import { AuiIf, ThreadPrimitive } from '@assistant-ui/react'
import { ArrowDown } from 'lucide-react'

import { Composer } from '@/components/chat/Composer'
import { AssistantMessage, UserMessage } from '@/components/chat/Message'
import { Button } from '@/components/ui/button'
import { useMe } from '@/lib/auth'
import { usePreferences } from '@/lib/preferences'

/** Câu hỏi mẫu lấy từ tài liệu mẫu trong tai-lieu-shop/. */
const SAMPLE_QUESTIONS = [
  'Mua hàng bao lâu thì còn được đổi trả?',
  'Đơn bao nhiêu tiền thì được miễn phí giao hàng?',
  'Cao 1m65, nặng 55kg thì mặc size áo nào?',
  'Áo giảm giá 30% có đổi được không?',
]

/** Lời giới thiệu theo người dùng và chế độ. */
function intro(isGuest: boolean, docsAvailable: boolean, mode: string): string {
  if (!docsAvailable)
    return 'Bạn đang dùng Chat tự do: trò chuyện trực tiếp với Gemini. Muốn hỏi tài liệu của cửa hàng, nhờ admin thêm tài khoản vào cửa hàng.'
  if (mode !== 'docs') return 'Chế độ Chat tự do: trò chuyện trực tiếp với Gemini, không dùng tài liệu.'
  if (isGuest)
    return 'Bạn đang dùng thử chế độ Tài liệu: hỏi bộ tài liệu mẫu có sẵn, hoặc nạp tệp của bạn (PDF, Word, Excel…) ở trang Tài liệu rồi hỏi. Câu trả lời ghi rõ tệp làm nguồn.'
  return 'Chế độ Tài liệu: trả lời từ tài liệu đã nạp và ghi rõ nguồn. Không có trong tài liệu thì nói không có.'
}

function Welcome() {
  const { mode } = usePreferences()
  const me = useMe().data
  const docsAvailable = !!me?.workspace
  const isGuest = me?.user?.role === 'guest'
  // Khách hỏi kho mẫu nên dùng câu gợi ý theo kho mẫu (GUEST_SAMPLE_QUESTIONS trong .env)
  const questions = isGuest ? (me?.sample_questions ?? []) : SAMPLE_QUESTIONS
  return (
    <div className="flex flex-1 flex-col justify-center gap-8 pb-12">
      <div className="flex flex-col gap-2">
        <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight text-balance">
          Hôm nay bạn muốn hỏi gì?
        </h1>
        <p className="max-w-prose text-[0.9375rem] leading-relaxed text-muted-foreground">
          {intro(isGuest, docsAvailable, mode)}
        </p>
      </div>
      {docsAvailable && mode === 'docs' && (
        <div className="grid gap-3 sm:grid-cols-2">
          {questions.map((q) => (
            <ThreadPrimitive.Suggestion
              key={q}
              prompt={q}
              send
              className="rounded-xl bg-muted/70 px-4 py-3.5 text-left text-sm leading-snug transition-colors hover:bg-accent hover:text-accent-foreground"
            >
              {q}
            </ThreadPrimitive.Suggestion>
          ))}
        </div>
      )}
    </div>
  )
}

export function Thread() {
  return (
    <ThreadPrimitive.Root className="flex h-full min-h-0 flex-col">
      <ThreadPrimitive.Viewport className="flex flex-1 flex-col overflow-y-auto px-4 sm:px-6 [scrollbar-gutter:stable]">
        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col pt-8">
          <AuiIf condition={(s) => s.thread.isEmpty}>
            <Welcome />
          </AuiIf>
          <ThreadPrimitive.Messages components={{ UserMessage, AssistantMessage }} />
          <div className="min-h-8 flex-1" />
        </div>
        <ThreadPrimitive.ViewportFooter className="sticky bottom-0 mx-auto w-full max-w-3xl bg-gradient-to-t from-background from-70% pb-4">
          <div className="relative">
            <ThreadPrimitive.ScrollToBottom asChild>
              <Button
                size="icon-sm"
                variant="outline"
                aria-label="Cuộn xuống cuối"
                className="absolute -top-10 left-1/2 -translate-x-1/2 rounded-full border-border bg-card shadow-sm disabled:invisible"
              >
                <ArrowDown aria-hidden />
              </Button>
            </ThreadPrimitive.ScrollToBottom>
            <Composer />
          </div>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  )
}
