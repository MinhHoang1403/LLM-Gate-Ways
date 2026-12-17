/**
 * Phần dùng chung của các form đăng nhập, đăng ký, đổi mật khẩu, tạo tài khoản:
 * - `Field`: nhãn + ô nhập + gợi ý + lỗi ngay dưới ô, nối bằng `aria-describedby`;
 * - `PasswordInput`: ô mật khẩu có nút Hiện/Ẩn, cho dán và trình quản lý mật khẩu điền
 *   (WCAG 2.2 Accessible Authentication, ui-ux-pro-max: Password Visibility);
 * - `ErrorSummary`: khung lỗi đầu form, nhận focus khi gửi lỗi để người dùng bàn phím và trình
 *   đọc màn hình biết ngay (ui-ux-pro-max: Focusable Error Summary).
 */
import { useId, useState, type ComponentProps, type ReactNode, type Ref } from 'react'
import { CircleAlert, Eye, EyeOff } from 'lucide-react'

import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'

export type FieldProps = {
  label: string
  error?: string
  hint?: ReactNode
  children: (ids: { id: string; describedBy: string | undefined; invalid: boolean }) => ReactNode
}

export function Field({ label, error, hint, children }: FieldProps) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(' ')
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children({ id, describedBy: describedBy || undefined, invalid: !!error })}
      {hint && (
        <p id={hintId} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="flex items-start gap-1.5 text-xs text-destructive">
          <CircleAlert className="mt-px size-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      )}
    </div>
  )
}

export function TextInput({ className, ...props }: ComponentProps<typeof Input>) {
  return <Input className={cn('h-10', className)} {...props} />
}

export function PasswordInput({ className, ...props }: ComponentProps<typeof Input>) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="relative">
      <Input
        {...props}
        type={visible ? 'text' : 'password'}
        spellCheck={false}
        autoCapitalize="none"
        className={cn('h-10 pr-11', className)}
      />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
        aria-pressed={visible}
        title={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
        className="absolute inset-y-0 right-0 grid w-10 place-items-center rounded-r-lg text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring"
      >
        {visible ? (
          <EyeOff className="size-4" aria-hidden />
        ) : (
          <Eye className="size-4" aria-hidden />
        )}
      </button>
    </div>
  )
}

/** "12/15 ký tự": đếm theo ký tự Unicode như máy chủ (chữ có dấu tính là một). */
export function LengthHint({ value, min }: { value: string; min: number }) {
  const length = [...value.normalize('NFC')].length
  const enough = length >= min
  return (
    <span className="flex justify-between gap-3">
      <span>Ít nhất {min} ký tự. Nên dùng một cụm từ dễ nhớ.</span>
      <span className={cn('shrink-0 tabular-nums', enough && 'text-foreground')}>
        {length}/{min}
      </span>
    </span>
  )
}

export function ErrorSummary({
  message,
  ref,
}: {
  message: string | null
  ref?: Ref<HTMLDivElement>
}) {
  if (!message) return null
  return (
    <div
      ref={ref}
      role="alert"
      tabIndex={-1}
      className="flex items-start gap-2 rounded-lg bg-danger-soft px-3 py-2.5 text-sm text-destructive outline-none focus-visible:ring-2 focus-visible:ring-destructive/40"
    >
      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>{message}</span>
    </div>
  )
}
