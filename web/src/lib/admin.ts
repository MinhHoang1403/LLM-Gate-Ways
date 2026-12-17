/**
 * Hằng và hàm dùng chung của trang Quản trị hệ thống (component dùng chung ở
 * components/admin/shared.tsx):
 * - `ADMIN_KEY`: tiền tố khóa bộ nhớ đệm của mọi dữ liệu quản trị;
 * - `useAdminMutation`: gọi api, xong thì làm mới mọi dữ liệu quản trị và báo bằng toast;
 * - `temporaryPassword`: mật khẩu tạm dạng cụm từ, sinh bằng crypto.getRandomValues
 *   (đủ 15 ký tự theo quy tắc của api; người nhận phải đổi ở lần đăng nhập đầu).
 */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ME_KEY } from '@/lib/auth'

export const ADMIN_KEY = ['admin']

export const listClass = 'divide-y divide-border rounded-xl border border-border bg-card'

export function useAdminMutation<T>(
  fn: (value: T) => Promise<unknown>,
  messages: { success?: string; error: string },
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ADMIN_KEY })
      queryClient.invalidateQueries({ queryKey: ME_KEY })
      if (messages.success) toast.success(messages.success)
    },
    onError: (err) => toast.error(`${messages.error}: ${err.message}`),
  })
}

const WORDS = [
  'may', 'xanh', 'lua', 'bien', 'gio', 'nang', 'hoa', 'sen', 'tre', 'mua',
  'sao', 'trang', 'doi', 'song', 'nui', 'cay', 'la', 'chim', 'nhac', 'tra',
]

/**
 * Ví dụ "sen gio nui tra 4821": 20⁴ × 9000 ≈ 1,4 tỉ khả năng (khoảng 30 bit). Đủ cho mật khẩu
 * dùng một lần: phải đổi ngay ở lần đăng nhập đầu, và api khóa tạm sau 10 lần sai liên tiếp.
 */
export function temporaryPassword(): string {
  const values = crypto.getRandomValues(new Uint32Array(5))
  const words = Array.from(values.slice(0, 4), (v) => WORDS[v % WORDS.length])
  return `${words.join(' ')} ${1000 + (values[4] % 9000)}`
}
