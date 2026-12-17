/**
 * Người đang đăng nhập và vài tiện ích quanh đăng nhập.
 *
 * - `useMe`: đọc `GET /api/auth/me` (user null = khách), ghi mã chống CSRF cho lib/api.ts.
 * - `reloadApp`: tải lại cả trang sau khi đăng nhập, đăng xuất, đổi workspace, để không còn dữ liệu
 *   của tài khoản trước trong bộ nhớ đệm (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3, lớp 5).
 * - `setAuthDialog`: mở hộp thoại Đăng nhập / Đăng ký từ bất kỳ đâu (thanh bên, màn hình chào).
 */
import { useEffect, useSyncExternalStore } from 'react'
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
  })
}

/** Phiên hết hạn hoặc bị admin thu hồi giữa chừng: đọc lại /me; thành khách thì tải lại trang. */
export function useSessionWatcher(me: Me | undefined) {
  const queryClient = useQueryClient()
  useEffect(() => {
    const onExpired = async () => {
      const fresh = await queryClient.fetchQuery({ queryKey: ME_KEY, queryFn: api.me })
      if (me?.user && !fresh.user) reloadApp('/')
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [me, queryClient])
}

export function reloadApp(path?: string) {
  window.location.assign(path ?? window.location.pathname)
}

export const ROLE_LABEL: Record<Role, string> = {
  platform_admin: 'Admin chính',
  workspace_admin: 'Admin cửa hàng',
  member: 'Nhân viên',
  user: 'Tài khoản thường',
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
