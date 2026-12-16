/**
 * "Tem nguồn" dưới mỗi câu trả lời (kế hoạch mục 9.2): câu trả lời lấy từ đâu.
 * - Tài liệu: tên file (+ trang), màu teal
 * - Web: tiêu đề trang (mở tab mới) + Search Suggestions của Google, màu chàm
 * - Không có / cần hỏi lại: màu hổ phách; Đã chặn: màu đỏ; Chat tự do: màu trung tính
 * Màu luôn đi cùng chữ và icon, không dùng màu là dấu hiệu duy nhất.
 */
import {
  CircleHelp,
  FileText,
  Globe,
  MessageSquare,
  SearchX,
  ShieldAlert,
  type LucideIcon,
} from 'lucide-react'

import type { FileRef, LinkRef, Source } from '@/lib/api'
import { cn } from '@/lib/utils'

const STAMPS: Record<Source, { label: string; icon: LucideIcon; tone: string }> = {
  docs: { label: 'Từ tài liệu', icon: FileText, tone: 'bg-src-docs-soft text-src-docs' },
  web: { label: 'Từ web', icon: Globe, tone: 'bg-src-web-soft text-src-web' },
  chat: { label: 'Chat tự do', icon: MessageSquare, tone: 'bg-src-chat-soft text-src-chat' },
  none: { label: 'Không có trong tài liệu', icon: SearchX, tone: 'bg-src-warn-soft text-src-warn' },
  clarify: { label: 'Cần hỏi lại', icon: CircleHelp, tone: 'bg-src-warn-soft text-src-warn' },
  blocked: { label: 'Đã chặn', icon: ShieldAlert, tone: 'bg-danger-soft text-destructive' },
}

export function SourceStamp({ source }: { source: Source }) {
  const stamp = STAMPS[source]
  const Icon = stamp.icon
  return (
    <span
      className={cn(
        'inline-flex h-6 items-center gap-1.5 rounded-md px-2 text-xs font-medium',
        stamp.tone,
      )}
    >
      <Icon className="size-3.5" aria-hidden />
      {stamp.label}
    </span>
  )
}

function FileChip({ file }: { file: FileRef }) {
  return (
    <li className="inline-flex h-7 max-w-full items-center gap-1.5 rounded-md bg-muted px-2 text-xs">
      <FileText className="size-3.5 shrink-0 text-src-docs" aria-hidden />
      <span className="truncate">{file.name}</span>
      {file.page != null && (
        <span className="tabular shrink-0 text-muted-foreground">· tr.{file.page}</span>
      )}
    </li>
  )
}

function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

function LinkChip({ link }: { link: LinkRef }) {
  const title = link.title || hostOf(link.url)
  return (
    <li className="max-w-full">
      <a
        href={link.url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex h-7 max-w-full items-center gap-1.5 rounded-md bg-muted px-2 text-xs transition-colors hover:bg-src-web-soft hover:text-src-web"
      >
        <Globe className="size-3.5 shrink-0 text-src-web" aria-hidden />
        <span className="truncate">{title}</span>
      </a>
    </li>
  )
}

/**
 * Search Suggestions: Google yêu cầu hiển thị nguyên văn khi dùng Grounding with Google Search
 * (https://ai.google.dev/gemini-api/docs/google-search#search-suggestions).
 * Đặt trong iframe sandbox để CSS của Google không ảnh hưởng trang và script không chạy.
 */
function SearchSuggestions({ html }: { html: string }) {
  return (
    <iframe
      title="Gợi ý tìm kiếm của Google"
      sandbox="allow-popups allow-popups-to-escape-sandbox"
      srcDoc={`<base target="_blank">${html}`}
      className="h-16 w-full rounded-md bg-white"
    />
  )
}

type SourceCardsProps = {
  source?: Source
  files?: FileRef[]
  links?: LinkRef[]
  searchSuggestions?: string | null
}

export function SourceCards({ source, files = [], links = [], searchSuggestions }: SourceCardsProps) {
  if (!source) return null
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2">
        <SourceStamp source={source} />
        {files.length > 0 && (
          <ul className="flex min-w-0 flex-wrap gap-1.5" aria-label="Tài liệu đã dùng">
            {files.map((f) => (
              <FileChip key={`${f.name}-${f.page ?? ''}`} file={f} />
            ))}
          </ul>
        )}
      </div>
      {links.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="Trang web đã dùng">
          {links.map((l) => (
            <LinkChip key={l.url} link={l} />
          ))}
        </ul>
      )}
      {searchSuggestions && <SearchSuggestions html={searchSuggestions} />}
    </div>
  )
}
