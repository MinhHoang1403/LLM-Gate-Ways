/**
 * Lựa chọn của người dùng: ô nhập (chế độ, model, mức suy luận, Tìm web) và thanh bên thu gọn hay không.
 * Lưu trong localStorage để mở lại trang vẫn giữ. Đọc bằng useSyncExternalStore để
 * bộ nối assistant-ui (lib/runtime.ts) lấy giá trị mới nhất lúc gửi mà không cần render lại.
 */
import { useSyncExternalStore } from 'react'

import type { Mode } from '@/lib/api'

export type Preferences = {
  mode: Mode
  /** null: dùng model mặc định của lõi (core/config.toml) */
  model: string | null
  thinkingLevel: string | null
  /** Bật sẵn (rules.md 3.1) */
  webSearch: boolean
  /** Màn hình rộng: thanh bên đang thu gọn (điện thoại dùng ngăn kéo, không dùng giá trị này) */
  sidebarCollapsed: boolean
}

const STORAGE_KEY = 'llm-gateway:preferences'

function load(): Preferences {
  const fallback: Preferences = {
    mode: 'docs',
    model: null,
    thinkingLevel: null,
    webSearch: true,
    sidebarCollapsed: false,
  }
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}') as Partial<Preferences>
    return { ...fallback, ...saved }
  } catch {
    return fallback
  }
}

/** Lựa chọn đã lưu (đúng như người dùng chọn) */
let saved = load()
/**
 * Tài khoản chưa thuộc cửa hàng nào chỉ có Chat tự do. Chỉ đổi giá trị đọc ra, không ghi đè lựa
 * chọn đã lưu: người khác đăng nhập trên cùng máy vẫn giữ chế độ của họ.
 */
let docsAvailable = true
let current = saved
const listeners = new Set<() => void>()

function refresh() {
  current = docsAvailable || saved.mode === 'chat' ? saved : { ...saved, mode: 'chat' }
  listeners.forEach((l) => l())
}

/** Lựa chọn đang có hiệu lực (đọc lúc gửi trong lib/runtime.ts và trong giao diện). */
export function getPreferences(): Preferences {
  return current
}

export function setPreferences(patch: Partial<Preferences>) {
  saved = { ...saved, ...patch }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(saved))
  refresh()
}

/** App.tsx gọi khi biết người đang đăng nhập có thuộc cửa hàng nào không. */
export function setDocsAvailable(value: boolean) {
  if (value === docsAvailable) return
  docsAvailable = value
  refresh()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function usePreferences(): Preferences {
  return useSyncExternalStore(subscribe, getPreferences)
}
