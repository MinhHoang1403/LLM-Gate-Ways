/**
 * Điểm vào của giao diện: gắn các provider dùng chung rồi vẽ App.
 * - TanStack Query: lấy và làm mới hội thoại, tài liệu, model
 * - React Router: địa chỉ trang
 * - Tooltip, Toaster (thông báo nổi) của shadcn/ui
 */
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'

import App from '@/App'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'
import '@/index.css'

const queryClient = new QueryClient({
  defaultOptions: {
    // Lỗi 4xx (không tìm thấy, sai dữ liệu) thì không thử lại; lỗi mạng/5xx thử lại 1 lần.
    queries: {
      retry: (count, error) => !('status' in error && Number(error.status) < 500) && count < 1,
      refetchOnWindowFocus: false,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      {/*
        useTransitions={false}: đổi địa chỉ là đổi giao diện ngay. Mặc định React Router bọc việc đổi
        địa chỉ trong startTransition, React giữ giao diện cũ tới khi giao diện mới dựng xong; trong
        lúc đó ô nhập của cuộc trò chuyện cũ vẫn nhận chữ và gửi nhầm vào cuộc cũ.
        Nguồn: node_modules/react-router/dist/development/lib/dom/lib.js (BrowserRouter).
      */}
      <BrowserRouter useTransitions={false}>
        <TooltipProvider delayDuration={300}>
          <App />
          <Toaster position="top-center" />
        </TooltipProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
