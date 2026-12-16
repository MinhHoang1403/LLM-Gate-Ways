/**
 * Khung ứng dụng: thanh bên + nội dung theo địa chỉ.
 * - `/`, `/c/:id`: trang chat
 * - `/tai-lieu`: trang Tài liệu
 * Màn hình rộng: thanh bên 272px, thu gọn được bằng nút ở góc phải hàng logo (lưu trong preferences).
 * Khi thu gọn, hiện thanh trên có nút mở lại và nút Cuộc trò chuyện mới.
 * Điện thoại: luôn có thanh trên; nút mở thanh bên mở ngăn kéo (Sheet).
 */
import { useState } from 'react'
import { Menu, PanelLeftOpen, SquarePen } from 'lucide-react'
import { Link, Navigate, Route, Routes } from 'react-router'

import { Sidebar } from '@/components/sidebar/Sidebar'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'
import { setPreferences, usePreferences } from '@/lib/preferences'
import { cn } from '@/lib/utils'
import { ChatPage } from '@/pages/ChatPage'
import { DocumentsPage } from '@/pages/DocumentsPage'

/** Cùng mốc `md` của Tailwind (48rem): từ đây trở lên thanh bên nằm cố định, dưới đó là ngăn kéo. */
const WIDE_SCREEN = '(min-width: 48rem)'

/** Chuyển focus sau khi giao diện đổi, để người dùng bàn phím không bị rơi focus về đầu trang. */
function focusLater(id: string) {
  requestAnimationFrame(() => document.getElementById(id)?.focus())
}

function TopBar({ visibleOnWide, onOpen }: { visibleOnWide: boolean; onOpen: () => void }) {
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
      <Button asChild size="icon" variant="ghost" className="ml-auto">
        <Link to="/" aria-label="Cuộc trò chuyện mới" title="Cuộc trò chuyện mới">
          <SquarePen aria-hidden />
        </Link>
      </Button>
    </header>
  )
}

export default function App() {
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
          <Sidebar onCollapse={collapse} collapseLabel="Thu gọn thanh bên" />
        </div>
      </aside>
      <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
        <SheetContent side="left" className="w-72 border-none p-0" showCloseButton={false}>
          <SheetTitle className="sr-only">Thanh bên</SheetTitle>
          <SheetDescription className="sr-only">Cuộc trò chuyện và tài liệu</SheetDescription>
          <Sidebar onNavigate={close} onCollapse={close} collapseLabel="Đóng thanh bên" />
        </SheetContent>
      </Sheet>
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar visibleOnWide={sidebarCollapsed} onOpen={open} />
        <main className="min-h-0 flex-1">
          <Routes>
            <Route path="/" element={<ChatPage />} />
            <Route path="/c/:id" element={<ChatPage />} />
            <Route path="/tai-lieu" element={<DocumentsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
