/**
 * Ô nhập câu hỏi (kế hoạch mục 9.2): tự giãn; Enter gửi, Shift+Enter xuống dòng;
 * chọn chế độ Tài liệu / Chat tự do, model, mức suy luận, công tắc Tìm web; nút Gửi / Dừng;
 * dòng nhắc cố định bên dưới.
 * Tài khoản chưa thuộc cửa hàng nào (không có workspace) chỉ có Chat tự do: ẩn nút chọn chế độ
 * (lib/preferences.ts tạm dùng chế độ chat; api cũng từ chối chế độ Tài liệu).
 */
import { AuiIf, ComposerPrimitive } from '@assistant-ui/react'
import { ArrowUp, FileText, Globe, MessageSquare, Square } from 'lucide-react'

import { ModelPicker } from '@/components/chat/ModelPicker'
import { Button } from '@/components/ui/button'
import { Switch } from '@/components/ui/switch'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { Mode } from '@/lib/api'
import { useMe } from '@/lib/auth'
import { setPreferences, usePreferences } from '@/lib/preferences'

const PLACEHOLDER: Record<Mode, string> = {
  docs: 'Hỏi về tài liệu của cửa hàng...',
  chat: 'Hỏi bất cứ điều gì...',
}

const WEB_HINT: Record<Mode, string> = {
  docs: 'Không tìm thấy trong tài liệu thì tìm trên web',
  chat: 'Cho phép tìm thông tin mới trên web',
}

function ModeSwitch() {
  const { mode } = usePreferences()
  return (
    <ToggleGroup
      type="single"
      size="sm"
      value={mode}
      onValueChange={(value) => value && setPreferences({ mode: value as Mode })}
      aria-label="Chế độ trả lời"
    >
      <ToggleGroupItem value="docs" className="gap-1.5 rounded-md px-2.5 text-muted-foreground hover:bg-muted data-[state=on]:bg-accent data-[state=on]:text-accent-foreground">
        <FileText aria-hidden />
        Tài liệu
      </ToggleGroupItem>
      <ToggleGroupItem value="chat" className="gap-1.5 rounded-md px-2.5 text-muted-foreground hover:bg-muted data-[state=on]:bg-accent data-[state=on]:text-accent-foreground">
        <MessageSquare aria-hidden />
        Chat tự do
      </ToggleGroupItem>
    </ToggleGroup>
  )
}

function WebSearchSwitch() {
  const { mode, webSearch } = usePreferences()
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <label className="flex h-7 cursor-pointer items-center gap-2 rounded-md px-2 text-sm hover:bg-muted">
          <Globe className="size-3.5 text-src-web" aria-hidden />
          <span>Tìm web</span>
          <Switch
            size="sm"
            checked={webSearch}
            onCheckedChange={(checked) => setPreferences({ webSearch: checked })}
            // Radix Switch kèm một input ẩn nên thẻ label bao ngoài không đặt được tên cho nút; ghi tên trực tiếp
            aria-label="Tìm web"
            aria-describedby="web-search-hint"
          />
        </label>
      </TooltipTrigger>
      <TooltipContent id="web-search-hint">{WEB_HINT[mode]}</TooltipContent>
    </Tooltip>
  )
}

export function Composer() {
  const { mode } = usePreferences()
  const docsAvailable = !!useMe().data?.workspace
  return (
    <div className="flex flex-col gap-2">
      <ComposerPrimitive.Root className="rounded-2xl border border-border bg-card shadow-[0_2px_12px_oklch(0_0_0/0.05)] transition-shadow focus-within:border-ring/40 focus-within:shadow-[0_2px_16px_oklch(0_0_0/0.09)]">
        <ComposerPrimitive.Input
          rows={1}
          autoFocus
          placeholder={PLACEHOLDER[mode]}
          aria-label="Câu hỏi"
          className="block max-h-52 min-h-14 w-full resize-none bg-transparent px-4 pt-4 pb-1 text-[0.9375rem] leading-relaxed outline-none placeholder:text-muted-foreground"
        />
        <div className="flex flex-wrap items-center gap-1.5 px-3 pt-1 pb-3">
          {docsAvailable && <ModeSwitch />}
          <WebSearchSwitch />
          <div className="ml-auto flex min-w-0 items-center gap-1.5">
            <ModelPicker />
            <AuiIf condition={(s) => !s.thread.isRunning}>
              <ComposerPrimitive.Send asChild>
                <Button size="icon" className="rounded-lg" aria-label="Gửi">
                  <ArrowUp aria-hidden />
                </Button>
              </ComposerPrimitive.Send>
            </AuiIf>
            <AuiIf condition={(s) => s.thread.isRunning}>
              <ComposerPrimitive.Cancel asChild>
                <Button size="icon" variant="secondary" className="rounded-lg" aria-label="Dừng trả lời">
                  <Square className="fill-current" aria-hidden />
                </Button>
              </ComposerPrimitive.Cancel>
            </AuiIf>
          </div>
        </div>
      </ComposerPrimitive.Root>
      <p className="text-center text-xs text-muted-foreground">
        AI có thể sai. Hãy kiểm tra thông tin quan trọng. Nội dung được xử lý bởi Google Gemini.
      </p>
    </div>
  )
}
