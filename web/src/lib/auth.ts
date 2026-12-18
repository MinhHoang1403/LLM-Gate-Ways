/**
 * Người đang đăng nhập và vài tiện ích quanh đăng nhập.
 *
 * - `useMe`: đọc `GET /api/auth/me` (user null = khách), ghi mã chống CSRF cho lib/api.ts.
 * - `reloadApp`: tải lại cả trang sau khi đăng nhập, đăng xuất, đổi workspace, để không còn dữ liệu
 *   của tài khoản trước trong bộ nhớ đệm (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3, lớp 5).
 * - `useGuestStart`: chưa đăng nhập thì tự tạo khách dùng thử.
 * - `setAuthDialog`: mở hộp thoại Đăng nhập / Đăng ký từ bất kỳ đâu (thanh bên, màn hình chào).
 */
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'

import { api, SESSION_EXPIRED_EVENT, setCsrfToken, type Me, type Role } from '@/lib/api'

export const ME_KEY = ['me']

export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async (): Promise<Me> => {
      const me = await api.me()
      setCsrfToken(me.csrf_token)
      return me
    },
    staleTime: 60_000,
    // Quay lại tab thì luôn đọc lại: tab khác có thể đã đăng xuất hay đăng nhập tài khoản khác
    refetchOnWindowFocus: 'always',
  })
}

/**
 * Tải lại trang khi người đăng nhập hoặc cửa hàng của phiên đổi mà trang này không tự làm:
 * phiên hết hạn, admin thu hồi, hay tab khác cùng trình duyệt đăng nhập tài khoản khác (cookie
 * dùng chung). Không tải lại thì trang hiện tên người cũ nhưng nạp dữ liệu của người mới.
 * Yêu cầu bị 401/403 (lib/api.ts) thì đọc lại /me ngay để phát hiện sớm.
 */
export function useSessionWatcher(me: Me | undefined) {
  const queryClient = useQueryClient()
  const identity = useRef<string | null>(null)

  useEffect(() => {
    // Chưa đăng nhập mà sắp thành khách dùng thử (useGuestStart): chưa ghi nhận, kẻo tải lại trang
    if (!me || (!me.user && me.allow_guests)) return
    const current = `${me.user?.id ?? ''}|${me.workspace?.id ?? ''}`
    if (identity.current === null) identity.current = current
    else if (identity.current !== current) reloadApp(me.user ? undefined : '/')
  }, [me])

  useEffect(() => {
    const onExpired = () => queryClient.invalidateQueries({ queryKey: ME_KEY })
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [queryClient])
}

/**
 * Người chưa đăng nhập vào trang thì tự thành khách dùng thử (POST /api/auth/guest): có cửa hàng
 * riêng để nạp tài liệu và chat ngay, không cần đăng ký. Lỗi (quá nhiều khách từ một IP, chế độ
 * dùng thử bị tắt) thì trả lời lỗi để màn hình chào hiện nút Đăng nhập như cũ.
 */
export function useGuestStart(me: Me | undefined): { pending: boolean; error: string | null } {
  const queryClient = useQueryClient()
  const started = useRef(false)
  const [error, setError] = useState<string | null>(null)
  const needed = !!me && !me.user && me.allow_guests && error === null
  const hasUser = !!me?.user

  // Đang là người dùng (kể cả khách vừa tạo): cho tạo khách mới nếu phiên này mất sau đó
  // (khách bị dọn, phiên hết hạn). Không mở lại thì trang quay vòng "đang tải" mãi.
  useEffect(() => {
    if (hasUser) started.current = false
  }, [hasUser])

  useEffect(() => {
    if (!needed || started.current) return
    started.current = true
    api
      .startGuest()
      .then((guest) => {
        setCsrfToken(guest.csrf_token)
        queryClient.setQueryData(ME_KEY, guest)
      })
      .catch((err: Error) => setError(err.message))
  }, [needed, queryClient])

  return { pending: needed, error }
}

export function reloadApp(path?: string) {
  window.location.assign(path ?? window.location.pathname)
}

export const ROLE_LABEL: Record<Role, string> = {
  platform_admin: 'Admin chính',
  workspace_admin: 'Admin cửa hàng',
  member: 'Nhân viên',
  user: 'Tài khoản thường',
  guest: 'Khách dùng thử',
}

export function isAdmin(me: Me | undefined): boolean {
  const role = me?.user?.role
  return role === 'platform_admin' || (role === 'workspace_admin' && !!me?.workspace)
}

/** Chữ cái đầu của hai từ cuối tên ("Nguyễn Văn An" → "VA"), làm ảnh đại diện. */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  return (
    words
      .slice(-2)
      .map((w) => w[0])
      .join('')
      .toLocaleUpperCase('vi') || '?'
  )
}

// --- Hộp thoại Đăng nhập / Đăng ký (một hộp, hai dạng) ---

export type AuthDialogMode = 'login' | 'register' | null
let dialogMode: AuthDialogMode = null
const listeners = new Set<() => void>()

/** Mở hộp thoại ở dạng `login` / `register`; null để đóng. */
export function setAuthDialog(mode: AuthDialogMode) {
  dialogMode = mode
  listeners.forEach((l) => l())
}

export function useAuthDialog(): AuthDialogMode {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    () => dialogMode,
  )
}

/** Quy tắc tên đăng nhập, giống USERNAME_PATTERN ở api/app/schemas.py */
export const USERNAME_PATTERN = /^[A-Za-z0-9._-]{3,32}$/
export const USERNAME_HINT = '3–32 ký tự: chữ không dấu, số, dấu chấm, gạch dưới, gạch ngang.'
