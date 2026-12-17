/**
 * Thanh bên trái (kế hoạch mục 9.2): tên ứng dụng, nút Cuộc trò chuyện mới, danh sách hội thoại,
 * mục Tài liệu. Nền sáng, cùng tông với khung chat (web/DESIGN.md).
 * Nút ở góc phải hàng logo: màn hình rộng thì thu gọn thanh bên, trên điện thoại thì đóng ngăn kéo (xem App.tsx).
 * Cuối thanh bên là khối tài khoản (AccountMenu). Khách không thấy danh sách hội thoại; mục Tài liệu
 * chỉ hiện với người thuộc một cửa hàng (và admin chính, để chọn workspace rồi quản lý kho).
 */
import { FolderOpen, PanelLeftClose, SquarePen } from 'lucide-react'
import { Link, NavLink } from 'react-router'

import { AccountMenu } from '@/components/sidebar/AccountMenu'
import { ConversationList } from '@/components/sidebar/ConversationList'
import { Button } from '@/components/ui/button'
import type { Me } from '@/lib/api'
import { cn } from '@/lib/utils'

const navItem =
  'flex h-9 items-center gap-2.5 rounded-md px-2.5 text-sm font-medium transition-colors'

export function Sidebar({
  me,
  onNavigate,
  onCollapse,
  collapseLabel,
}: {
  me: Me
  onNavigate?: () => void
  onCollapse: () => void
  collapseLabel: string
}) {
  const showDocuments = !!me.workspace || me.user?.role === 'platform_admin'
  return (
    <nav
      aria-label="Thanh bên"
      className="flex h-full flex-col gap-5 bg-sidebar px-3 py-5 text-sidebar-foreground"
    >
      <div className="flex items-center justify-between gap-2">
        <Link to="/" onClick={onNavigate} className="flex items-center gap-2.5 px-2.5">
          <span
            aria-hidden
            className="grid size-6 place-items-center rounded-md bg-sidebar-primary text-[11px] font-bold text-sidebar-primary-foreground"
          >
            LG
          </span>
          <span className="font-semibold tracking-tight">LLM Gateway</span>
        </Link>
        {/* `title` thay cho Tooltip: Tooltip của Radix tự mở khi nút nhận focus (lúc mở ngăn kéo) và che tên ứng dụng */}
        <Button
          id="sidebar-collapse"
          size="icon-sm"
          variant="ghost"
          aria-label={collapseLabel}
          title={collapseLabel}
          onClick={onCollapse}
          className="text-sidebar-muted hover:bg-sidebar-accent hover:text-sidebar-foreground"
        >
          <PanelLeftClose aria-hidden />
        </Button>
      </div>

      <div className="flex flex-col gap-0.5">
        {/* Khách không chat được nên không có nút này */}
        {me.user && (
          <Link
            to="/"
            onClick={onNavigate}
            className={cn(navItem, 'text-sidebar-accent-foreground hover:bg-sidebar-accent')}
          >
            <SquarePen className="size-4 text-sidebar-primary" aria-hidden />
            Cuộc trò chuyện mới
          </Link>
        )}
        {showDocuments && (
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
        )}
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-1.5">
        {me.user && (
          <>
            <h2 className="px-2.5 text-xs font-medium text-sidebar-muted">Gần đây</h2>
            <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1 [scrollbar-color:var(--sidebar-accent)_transparent]">
              <ConversationList onNavigate={onNavigate} />
            </div>
          </>
        )}
      </div>

      <AccountMenu me={me} onNavigate={onNavigate} />
    </nav>
  )
}
