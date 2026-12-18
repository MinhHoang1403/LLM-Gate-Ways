/**
 * Khối tài khoản ở cuối thanh bên (yêu cầu của chủ dự án).
 * - Chưa đăng nhập: nút Đăng nhập (đen) và Đăng ký (viền), mở hộp thoại AuthDialog.
 * - Khách dùng thử: số câu đã hỏi, dữ liệu tự xóa sau mấy ngày, nút Đăng nhập (không có menu:
 *   khách không đổi mật khẩu, không đăng xuất vì sẽ mất cửa hàng thử của mình).
 * - Đã đăng nhập: chữ cái đầu tên, tên, dòng phụ "cửa hàng · vai"; bấm mở menu:
 *   số câu đã hỏi trong 24 giờ (khi có giới hạn), Quản trị hệ thống (chỉ admin),
 *   Chọn workspace (chỉ admin chính), Đổi mật khẩu, Đăng xuất.
 * Đăng xuất, đổi workspace thì tải lại cả trang (lib/auth.ts, reloadApp).
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Building2, ChevronsUpDown, KeyRound, LogOut, ShieldCheck, UserRound } from 'lucide-react'
import { useNavigate } from 'react-router'
import { toast } from 'sonner'

import { ChangePasswordDialog } from '@/components/auth/ChangePasswordDialog'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { api, type Me } from '@/lib/api'
import { initials, isAdmin, reloadApp, ROLE_LABEL, setAuthDialog } from '@/lib/auth'

const NO_WORKSPACE = 'none'

function GuestButtons() {
  return (
    <div className="flex flex-col gap-2 border-t border-sidebar-border pt-4">
      <p className="px-1 text-xs text-sidebar-muted">
        Đăng nhập để trò chuyện và lưu lại các cuộc trò chuyện.
      </p>
      <Button className="h-9" onClick={() => setAuthDialog('login')}>
        Đăng nhập
      </Button>
      <Button variant="outline" className="h-9 bg-transparent" onClick={() => setAuthDialog('register')}>
        Đăng ký
      </Button>
    </div>
  )
}

function GuestAccount({ me }: { me: Me }) {
  return (
    <div className="flex flex-col gap-2.5 border-t border-sidebar-border pt-3">
      <div className="flex items-center gap-2.5 px-2">
        <span
          aria-hidden
          className="grid size-8 shrink-0 place-items-center rounded-full border border-sidebar-border text-sidebar-muted"
        >
          <UserRound className="size-4" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-sm font-medium">Khách dùng thử</span>
          {me.daily_limit !== null && (
            <span className="truncate text-xs text-sidebar-muted tabular-nums">
              Đã hỏi {me.daily_used}/{me.daily_limit} câu trong 24 giờ
            </span>
          )}
        </span>
      </div>
      {me.guest && (
        <p className="px-2 text-xs leading-relaxed text-sidebar-muted">
          Kho và tài liệu bạn nạp tự xóa sau {me.guest.retention_days} ngày không dùng.
        </p>
      )}
      <Button variant="outline" className="h-9 bg-transparent" onClick={() => setAuthDialog('login')}>
        Đăng nhập
      </Button>
    </div>
  )
}

/** Admin chính chọn cửa hàng để làm việc với kho, tài liệu (api: PUT /api/auth/workspace). */
function WorkspaceChooser({ me }: { me: Me }) {
  const workspaces = useQuery({ queryKey: ['admin', 'workspaces'], queryFn: api.workspaces })
  const choose = async (value: string) => {
    try {
      await api.chooseWorkspace(value === NO_WORKSPACE ? null : value)
      reloadApp()
    } catch (err) {
      toast.error(`Không đổi được workspace: ${(err as Error).message}`)
    }
  }
  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger>
        <Building2 aria-hidden />
        Workspace đang làm việc
      </DropdownMenuSubTrigger>
      <DropdownMenuSubContent className="max-h-80 w-60 overflow-y-auto">
        <DropdownMenuRadioGroup value={me.workspace?.id ?? NO_WORKSPACE} onValueChange={choose}>
          <DropdownMenuRadioItem value={NO_WORKSPACE}>Không chọn</DropdownMenuRadioItem>
          {workspaces.data?.map((w) => (
            <DropdownMenuRadioItem key={w.id} value={w.id}>
              <span className="truncate">{w.name}</span>
              {!w.is_active && <span className="text-xs text-muted-foreground">tạm dừng</span>}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
        {workspaces.isPending && (
          <p className="px-2 py-1.5 text-xs text-muted-foreground">Đang tải...</p>
        )}
      </DropdownMenuSubContent>
    </DropdownMenuSub>
  )
}

export function AccountMenu({ me, onNavigate }: { me: Me; onNavigate?: () => void }) {
  const navigate = useNavigate()
  const [changingPassword, setChangingPassword] = useState(false)
  const user = me.user
  if (!user) return <GuestButtons />
  if (user.role === 'guest') return <GuestAccount me={me} />

  const place = me.workspace?.name ?? (me.workspace_suspended ? 'Cửa hàng tạm dừng' : null)
  const subtitle = [place, ROLE_LABEL[user.role]].filter(Boolean).join(' · ')
  const logout = () => api.logout().finally(() => reloadApp('/'))

  return (
    <div className="border-t border-sidebar-border pt-3">
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button
            type="button"
            className="flex w-full items-center gap-2.5 rounded-lg px-2 py-2 text-left transition-colors outline-none hover:bg-sidebar-accent focus-visible:ring-2 focus-visible:ring-sidebar-ring data-[state=open]:bg-sidebar-accent"
          >
            <span
              aria-hidden
              className="grid size-8 shrink-0 place-items-center rounded-full bg-sidebar-primary text-xs font-semibold text-sidebar-primary-foreground"
            >
              {initials(user.display_name)}
            </span>
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-sm font-medium">{user.display_name}</span>
              <span className="truncate text-xs text-sidebar-muted">{subtitle}</span>
            </span>
            <ChevronsUpDown className="size-4 shrink-0 text-sidebar-muted" aria-hidden />
            <span className="sr-only">Mở menu tài khoản</span>
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent side="top" align="start" className="w-(--radix-dropdown-menu-trigger-width) min-w-60">
          <DropdownMenuLabel className="flex flex-col gap-0.5 font-normal">
            <span className="text-sm font-medium text-foreground">@{user.username}</span>
            {me.daily_limit !== null && (
              <span className="text-xs text-muted-foreground tabular-nums">
                Đã hỏi {me.daily_used}/{me.daily_limit} câu trong 24 giờ qua
              </span>
            )}
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          {isAdmin(me) || user.role === 'platform_admin' ? (
            <DropdownMenuItem
              onSelect={() => {
                onNavigate?.()
                navigate('/quan-tri')
              }}
            >
              <ShieldCheck aria-hidden />
              Quản trị hệ thống
            </DropdownMenuItem>
          ) : null}
          {user.role === 'platform_admin' && <WorkspaceChooser me={me} />}
          <DropdownMenuItem onSelect={() => setChangingPassword(true)}>
            <KeyRound aria-hidden />
            Đổi mật khẩu
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={logout}>
            <LogOut aria-hidden />
            Đăng xuất
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <ChangePasswordDialog
        open={changingPassword}
        onOpenChange={setChangingPassword}
        forced={false}
        minLength={me.password_min_length}
      />
    </div>
  )
}
