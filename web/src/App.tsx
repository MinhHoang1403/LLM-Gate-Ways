/**
 * Khung ứng dụng: thanh bên + nội dung theo địa chỉ.
 * - `/`, `/c/:id`: trang chat. Chưa đăng nhập thì tự thành khách dùng thử (lib/auth.ts,
 *   useGuestStart); không tạo được khách thì màn hình chào có nút Đăng nhập / Đăng ký.
 * - `/tai-lieu`: trang Tài liệu (người thuộc cửa hàng, admin chính)
 * - `/quan-tri`: trang Quản trị hệ thống (chỉ admin; tài khoản thường không thấy mục này)
 * Trang chỉ ẩn/hiện cho dễ dùng; quyền thật do api kiểm ở mọi route (app/auth.py).
 * Tài khoản phải đổi mật khẩu tạm thì hiện hộp thoại Đổi mật khẩu không đóng được.
 * Màn hình rộng: thanh bên 272px, thu gọn được bằng nút ở góc phải hàng logo (lưu trong preferences).
 * Khi thu gọn, hiện thanh trên có nút mở lại và nút Cuộc trò chuyện mới.
 * Điện thoại: luôn có thanh trên; nút mở thanh bên mở ngăn kéo (Sheet).
 */
import { useEffect, useState } from 'react'
import { Loader2, Menu, PanelLeftOpen, SquarePen } from 'lucide-react'
import { Link, Navigate, Route, Routes } from 'react-router'

import { AuthDialog } from '@/components/auth/AuthDialog'
import { ChangePasswordDialog } from '@/components/auth/ChangePasswordDialog'
import { GuestWelcome } from '@/components/auth/GuestWelcome'
import { Sidebar } from '@/components/sidebar/Sidebar'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'
import type { Me } from '@/lib/api'
import { isAdmin, useGuestStart, useMe, useSessionWatcher } from '@/lib/auth'
import { setDocsAvailable, setPreferences, usePreferences } from '@/lib/preferences'
import { cn } from '@/lib/utils'
import { AdminPage } from '@/pages/AdminPage'
import { ChatPage } from '@/pages/ChatPage'
import { DocumentsPage } from '@/pages/DocumentsPage'

/** Cùng mốc `md` của Tailwind (48rem): từ đây trở lên thanh bên nằm cố định, dưới đó là ngăn kéo. */
const WIDE_SCREEN = '(min-width: 48rem)'

/** Chuyển focus sau khi giao diện đổi, để người dùng bàn phím không bị rơi focus về đầu trang. */
function focusLater(id: string) {
  requestAnimationFrame(() => document.getElementById(id)?.focus())
}

function TopBar({
  visibleOnWide,
  showNewChat,
  onOpen,
}: {
  visibleOnWide: boolean
  showNewChat: boolean
  onOpen: () => void
}) {
  return (
    <header
      className={cn(
        'flex h-12 shrink-0 items-center gap-2 border-b border-border px-2',
        !visibleOnWide && 'md:hidden',
      )}
    >
      {/* `title` thay cho Tooltip: focus được chuyển vào nút này sau khi thu gọn, Tooltip sẽ tự bật che tên */}
      <Button
        id="sidebar-open"
        size="icon"
        variant="ghost"
        aria-label="Mở thanh bên"
        title="Mở thanh bên"
        onClick={onOpen}
      >
        <Menu className="md:hidden" aria-hidden />
        <PanelLeftOpen className="hidden md:block" aria-hidden />
      </Button>
      <Link to="/" className="font-semibold tracking-tight">
        LLM Gateway
      </Link>
      {showNewChat && (
        <Button asChild size="icon" variant="ghost" className="ml-auto">
          <Link to="/" aria-label="Cuộc trò chuyện mới" title="Cuộc trò chuyện mới">
            <SquarePen aria-hidden />
          </Link>
        </Button>
      )}
    </header>
  )
}

/** Các trang theo vai. Khách chỉ có màn hình chào; trang không được phép thì về trang chính. */
function AppRoutes({ me, guestError }: { me: Me; guestError: string | null }) {
  if (!me.user) {
    return (
      <Routes>
        <Route
          path="/"
          element={<GuestWelcome allowRegistration={me.allow_registration} guestError={guestError} />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    )
  }
  const canDocuments = !!me.workspace || me.user.role === 'platform_admin'
  const canAdmin = isAdmin(me) || me.user.role === 'platform_admin'
  return (
    <Routes>
      <Route path="/" element={<ChatPage />} />
      <Route path="/c/:id" element={<ChatPage />} />
      {canDocuments && <Route path="/tai-lieu" element={<DocumentsPage />} />}
      {canAdmin && <Route path="/quan-tri" element={<AdminPage me={me} />} />}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

/** Chưa đọc được /api/auth/me (api chưa chạy, mất mạng): báo rõ và cho thử lại. */
function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="grid h-dvh place-items-center px-4">
      <div role="alert" className="flex max-w-md flex-col items-center gap-3 text-center">
        <h1 className="text-lg font-semibold">Không kết nối được máy chủ</h1>
        <p className="text-sm text-muted-foreground">{message}</p>
        <Button variant="outline" onClick={onRetry}>
          Thử lại
        </Button>
      </div>
    </div>
  )
}

export default function App() {
  const me = useMe()
  useSessionWatcher(me.data)
  const guest = useGuestStart(me.data)

  // Chưa thuộc cửa hàng nào thì không có chế độ Tài liệu: tạm dùng Chat tự do (lib/preferences.ts)
  const docsAvailable = !!me.data?.workspace
  useEffect(() => setDocsAvailable(docsAvailable), [docsAvailable])

  if (me.isPending || guest.pending) {
    return (
      <div className="grid h-dvh place-items-center" aria-label="Đang tải">
        <Loader2 className="size-5 animate-spin text-muted-foreground" aria-hidden />
      </div>
    )
  }
  if (me.isError) return <LoadError message={me.error.message} onRetry={() => me.refetch()} />
  // Mật khẩu tạm: api từ chối mọi route khác (403) tới khi đổi xong, nên chưa dựng thanh bên và
  // trang (chúng sẽ báo lỗi tải phía sau hộp thoại). Đổi xong thì hộp thoại tải lại trang.
  if (me.data.user?.must_change_password) {
    return (
      <div className="h-dvh bg-background">
        <ChangePasswordDialog open forced minLength={me.data.password_min_length} />
      </div>
    )
  }
  return <Shell me={me.data} guestError={guest.error} />
}

function Shell({ me, guestError }: { me: Me; guestError: string | null }) {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const { sidebarCollapsed } = usePreferences()
  const close = () => setDrawerOpen(false)

  const collapse = () => {
    setPreferences({ sidebarCollapsed: true })
    focusLater('sidebar-open')
  }
  // Một nút "Mở thanh bên" cho cả hai cỡ màn hình: rộng thì bung thanh bên, hẹp thì mở ngăn kéo
  const open = () => {
    if (window.matchMedia(WIDE_SCREEN).matches) {
      setPreferences({ sidebarCollapsed: false })
      focusLater('sidebar-collapse')
    } else {
      setDrawerOpen(true)
    }
  }

  return (
    <div className="flex h-dvh overflow-hidden">
      {/* Co chiều rộng về 0 thay vì gỡ khỏi trang để có chuyển động; `inert` bỏ phần bị ẩn khỏi phím Tab và trình đọc màn hình */}
      <aside
        inert={sidebarCollapsed}
        className={cn(
          'hidden shrink-0 overflow-hidden border-sidebar-border transition-[width] duration-200 ease-out md:block',
          sidebarCollapsed ? 'w-0' : 'w-68 border-r',
        )}
      >
        <div className="h-full w-68">
          <Sidebar me={me} onCollapse={collapse} collapseLabel="Thu gọn thanh bên" />
        </div>
      </aside>
      <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
        <SheetContent side="left" className="w-72 border-none p-0" showCloseButton={false}>
          <SheetTitle className="sr-only">Thanh bên</SheetTitle>
          <SheetDescription className="sr-only">Cuộc trò chuyện và tài liệu</SheetDescription>
          <Sidebar me={me} onNavigate={close} onCollapse={close} collapseLabel="Đóng thanh bên" />
        </SheetContent>
      </Sheet>
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar visibleOnWide={sidebarCollapsed} showNewChat={!!me.user} onOpen={open} />
        <main className="min-h-0 flex-1">
          <AppRoutes me={me} guestError={guestError} />
        </main>
      </div>
      <AuthDialog me={me} />
    </div>
  )
}
