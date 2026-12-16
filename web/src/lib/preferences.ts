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

let current = load()
const listeners = new Set<() => void>()

export function getPreferences(): Preferences {
  return current
}

export function setPreferences(patch: Partial<Preferences>) {
  current = { ...current, ...patch }
  localStorage.setItem(STORAGE_KEY, JSON.stringify(current))
  listeners.forEach((l) => l())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function usePreferences(): Preferences {
  return useSyncExternalStore(subscribe, getPreferences)
}
