/**
 * Hiển thị chữ của câu trả lời dạng Markdown: bảng (remark-gfm), code tô màu (rehype-highlight)
 * kèm nút sao chép, liên kết mở tab mới.
 * Dùng MarkdownTextPrimitive của assistant-ui để chữ chạy dần mượt khi stream:
 * https://www.assistant-ui.com/docs/ui/markdown
 */
import { memo, useState, type ComponentProps } from 'react'
import {
  MarkdownTextPrimitive,
  type CodeHeaderProps,
} from '@assistant-ui/react-markdown'
import { Check, Copy } from 'lucide-react'
import rehypeHighlight from 'rehype-highlight'
import remarkGfm from 'remark-gfm'

/** Thanh trên khối code: tên ngôn ngữ + nút sao chép. */
function CodeHeader({ language, code }: CodeHeaderProps) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(code)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <div className="mt-3 flex items-center justify-between rounded-t-lg border-b border-border bg-[var(--code-bg)] px-3 py-1.5 text-xs text-muted-foreground">
      <span className="font-mono">{language || 'code'}</span>
      <button
        type="button"
        onClick={copy}
        className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-background/60 hover:text-foreground"
        aria-label={copied ? 'Đã sao chép code' : 'Sao chép code'}
      >
        {copied ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
        {copied ? 'Đã chép' : 'Sao chép'}
      </button>
    </div>
  )
}

/** Liên kết trong câu trả lời luôn mở tab mới, không để trang đích điều khiển tab này. */
function Anchor(props: ComponentProps<'a'>) {
  return <a {...props} target="_blank" rel="noopener noreferrer" />
}

function MarkdownTextImpl() {
  return (
    <MarkdownTextPrimitive
      className="prose-chat"
      remarkPlugins={[remarkGfm]}
      rehypePlugins={[[rehypeHighlight, { detect: true, ignoreMissing: true }]]}
      components={{ CodeHeader, a: Anchor }}
    />
  )
}

export const MarkdownText = memo(MarkdownTextImpl)
