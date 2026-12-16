/**
 * Khung ứng dụng: thanh bên + nội dung theo địa chỉ.
 * - `/`, `/c/:id`: trang chat
 * - `/tai-lieu`: trang Tài liệu
 * Màn hình rộng: thanh bên cố định 272px. Điện thoại: thanh trên có nút mở thanh bên dạng ngăn kéo.
 */
import { useState } from 'react'
import { Menu } from 'lucide-react'
import { Link, Navigate, Route, Routes } from 'react-router'

import { Sidebar } from '@/components/sidebar/Sidebar'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'
import { ChatPage } from '@/pages/ChatPage'
import { DocumentsPage } from '@/pages/DocumentsPage'

function MobileBar({ onOpen }: { onOpen: () => void }) {
  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-2 md:hidden">
      <Button size="icon" variant="ghost" aria-label="Mở thanh bên" onClick={onOpen}>
        <Menu aria-hidden />
      </Button>
      <Link to="/" className="font-semibold tracking-tight">
        LLM Gateway
      </Link>
    </header>
  )
}

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const close = () => setDrawerOpen(false)

  return (
    <div className="flex h-dvh overflow-hidden">
      <aside className="hidden w-68 shrink-0 border-r border-sidebar-border md:block">
        <Sidebar />
      </aside>
      <Sheet open={drawerOpen} onOpenChange={setDrawerOpen}>
        <SheetContent side="left" className="w-72 border-none p-0" showCloseButton={false}>
          <SheetTitle className="sr-only">Thanh bên</SheetTitle>
          <SheetDescription className="sr-only">Cuộc trò chuyện và tài liệu</SheetDescription>
          <Sidebar onNavigate={close} />
        </SheetContent>
      </Sheet>
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileBar onOpen={() => setDrawerOpen(true)} />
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
