/**
 * Định dạng số, thời gian, dung lượng theo kiểu Việt Nam để hiển thị.
 */

const number = new Intl.NumberFormat('vi-VN')

export function formatNumber(n: number): string {
  return number.format(n)
}

/** 2710 ms → "2,7 giây" */
export function formatSeconds(ms: number): string {
  return `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 }).format(ms / 1000)} giây`
}

/** 1536 → "1,5 KB" */
export function formatBytes(bytes: number): string {
  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  const digits = unit === 0 ? 0 : 1
  return `${new Intl.NumberFormat('vi-VN', { maximumFractionDigits: digits }).format(value)} ${units[unit]}`
}

const pad = (n: number) => String(n).padStart(2, '0')

/** "16/12 14:05" theo giờ máy người dùng. */
export function formatDateTime(iso: string): string {
  const d = new Date(iso)
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

/** Tên hiển thị của mức suy luận */
export const THINKING_LABELS: Record<string, string> = {
  minimal: 'Tối thiểu',
  low: 'Thấp',
  medium: 'Vừa',
  high: 'Cao',
  xhigh: 'Rất cao',
}

export function thinkingLabel(level: string): string {
  return THINKING_LABELS[level] ?? level
}
