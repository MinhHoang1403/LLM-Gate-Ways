/**
 * Thanh bên trái (kế hoạch mục 9.2): tên ứng dụng, nút Cuộc trò chuyện mới, danh sách hội thoại,
 * mục Tài liệu. Nền sáng, cùng tông với khung chat (web/DESIGN.md).
 * Trên điện thoại nằm trong ngăn kéo (Sheet) mở bằng nút menu, xem App.tsx.
 */
import { FolderOpen, SquarePen } from 'lucide-react'
import { Link, NavLink } from 'react-router'

import { ConversationList } from '@/components/sidebar/ConversationList'
import { cn } from '@/lib/utils'

const navItem =
  'flex h-9 items-center gap-2.5 rounded-md px-2.5 text-sm font-medium transition-colors'

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav
      aria-label="Thanh bên"
      className="flex h-full flex-col gap-5 bg-sidebar px-3 py-5 text-sidebar-foreground"
    >
      <Link to="/" onClick={onNavigate} className="flex items-center gap-2.5 px-2.5">
        <span
          aria-hidden
          className="grid size-6 place-items-center rounded-md bg-sidebar-primary text-[11px] font-bold text-sidebar-primary-foreground"
        >
          LG
        </span>
        <span className="font-semibold tracking-tight">LLM Gateway</span>
      </Link>

      <div className="flex flex-col gap-0.5">
        <Link
          to="/"
          onClick={onNavigate}
          className={cn(navItem, 'text-sidebar-accent-foreground hover:bg-sidebar-accent')}
        >
          <SquarePen className="size-4 text-sidebar-primary" aria-hidden />
          Cuộc trò chuyện mới
        </Link>
        <NavLink
          to="/tai-lieu"
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              navItem,
              isActive
                ? 'bg-sidebar-accent text-sidebar-accent-foreground'
                : 'text-sidebar-foreground/85 hover:bg-sidebar-accent/60',
            )
          }
        >
          <FolderOpen className="size-4" aria-hidden />
          Tài liệu
        </NavLink>
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-1.5">
        <h2 className="px-2.5 text-xs font-medium text-sidebar-muted">Gần đây</h2>
        <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1 [scrollbar-color:var(--sidebar-accent)_transparent]">
          <ConversationList onNavigate={onNavigate} />
        </div>
      </div>
    </nav>
  )
}
