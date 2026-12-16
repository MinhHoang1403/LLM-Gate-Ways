/**
 * Chọn model và mức suy luận (kế hoạch mục 9.2: mức suy luận đổi theo model).
 * Danh sách lấy từ `GET /api/models` (lõi đọc core/config.toml), không viết cứng ở đây.
 * Lựa chọn lưu ở lib/preferences.ts; null nghĩa là dùng mặc định của lõi.
 */
import { useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { api, type ModelsResponse } from '@/lib/api'
import { thinkingLabel } from '@/lib/format'
import { setPreferences, usePreferences } from '@/lib/preferences'
import { MODELS_KEY } from '@/lib/queryKeys'

/** Model và mức suy luận thực sự dùng khi gửi (giống cách lõi chọn ở core/src/answer.rs). */
function effectiveChoice(data: ModelsResponse, model: string | null, level: string | null) {
  const current = data.models.find((m) => m.id === model) ?? data.models.find((m) => m.id === data.default_model)
  const levels = current?.thinking_levels ?? []
  const fallback = levels.includes(data.default_thinking_level)
    ? data.default_thinking_level
    : levels[0]
  return {
    model: current,
    level: level && levels.includes(level) ? level : fallback,
  }
}

export function ModelPicker({ disabled }: { disabled?: boolean }) {
  const prefs = usePreferences()
  const models = useQuery({ queryKey: MODELS_KEY, queryFn: api.models, staleTime: Infinity })

  // Model đã lưu không còn trong config.toml: quay về mặc định để lõi không báo lỗi.
  const known = models.data?.models.some((m) => m.id === prefs.model) ?? true
  useEffect(() => {
    if (prefs.model && !known) setPreferences({ model: null, thinkingLevel: null })
  }, [prefs.model, known])

  if (models.isPending) {
    return <span className="text-xs text-muted-foreground">Đang tải model...</span>
  }
  if (models.isError) {
    return (
      <button
        type="button"
        onClick={() => models.refetch()}
        className="text-xs text-destructive underline underline-offset-2"
      >
        Không tải được danh sách model. Thử lại
      </button>
    )
  }

  const { model, level } = effectiveChoice(models.data, prefs.model, prefs.thinkingLevel)
  const levels = model?.thinking_levels ?? []

  return (
    <div className="flex min-w-0 items-center gap-1.5">
      <Select
        value={model?.id}
        disabled={disabled}
        onValueChange={(id) => {
          const next = models.data.models.find((m) => m.id === id)
          // Mức đang chọn không có ở model mới: để lõi tự chọn mức mặc định.
          const keepLevel = prefs.thinkingLevel && next?.thinking_levels.includes(prefs.thinkingLevel)
          setPreferences({ model: id, thinkingLevel: keepLevel ? prefs.thinkingLevel : null })
        }}
      >
        <SelectTrigger size="sm" aria-label="Model" className="max-w-48 min-w-0 border-transparent shadow-none hover:bg-muted">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {models.data.models.map((m) => (
            <SelectItem key={m.id} value={m.id}>
              {m.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {levels.length > 0 && (
        <Select
          value={level}
          disabled={disabled}
          onValueChange={(value) => setPreferences({ thinkingLevel: value })}
        >
          <SelectTrigger size="sm" aria-label="Mức suy luận" className="border-transparent shadow-none hover:bg-muted">
            <span className="hidden text-muted-foreground sm:inline">Suy luận</span>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {levels.map((l) => (
              <SelectItem key={l} value={l}>
                {thinkingLabel(l)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )}
    </div>
  )
}
