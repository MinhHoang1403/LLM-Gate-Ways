/**
 * Hộp thoại Đổi mật khẩu.
 * - `forced`: tài khoản do admin tạo hoặc vừa được đặt lại mật khẩu (`must_change_password`):
 *   không đóng được, phải đổi xong mới dùng tiếp (api cũng chặn mọi route khác, app/auth.py).
 * - Mở từ menu tài khoản: đóng được.
 * Phải nhập mật khẩu hiện tại (OWASP Authentication). Đổi xong thì các máy khác bị đăng xuất,
 * trang tải lại với phiên mới.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'

import {
  ErrorSummary,
  Field,
  LengthHint,
  PasswordInput,
} from '@/components/auth/FormField'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { api, ApiError } from '@/lib/api'
import { reloadApp } from '@/lib/auth'

type Errors = { current?: string; next?: string; confirm?: string; form?: string }

function ChangePasswordForm({ minLength, forced }: { minLength: number; forced: boolean }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [submitting, setSubmitting] = useState(false)
  const summaryRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (errors.form) summaryRef.current?.focus()
  }, [errors.form])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const found: Errors = {}
    if (!current) found.current = 'Nhập mật khẩu hiện tại.'
    if ([...next.normalize('NFC')].length < minLength)
      found.next = `Mật khẩu mới cần ít nhất ${minLength} ký tự.`
    else if (next === current) found.next = 'Mật khẩu mới phải khác mật khẩu hiện tại.'
    if (confirm !== next) found.confirm = 'Hai lần nhập chưa khớp.'
    setErrors(found)
    if (Object.keys(found).length) {
      // Tìm ô sai sau khi React vẽ lại (lúc này các ô chưa có aria-invalid); giữ form lại vì
      // event.currentTarget thành null khi sự kiện xử lý xong
      const form = event.currentTarget as HTMLFormElement
      requestAnimationFrame(() =>
        form.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(),
      )
      return
    }
    setSubmitting(true)
    try {
      await api.changePassword(current, next)
      reloadApp()
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Không kết nối được máy chủ.'
      const isCurrent = err instanceof ApiError && message.includes('hiện tại')
      const isNew = err instanceof ApiError && message.startsWith('Mật khẩu') && !isCurrent
      setErrors(isCurrent ? { current: message } : isNew ? { next: message } : { form: message })
      setSubmitting(false)
    }
  }

  return (
    <form noValidate onSubmit={submit} className="flex flex-col gap-4">
      <ErrorSummary ref={summaryRef} message={errors.form ?? null} />
      <Field label={forced ? 'Mật khẩu tạm admin đưa cho bạn' : 'Mật khẩu hiện tại'} error={errors.current}>
        {({ id, describedBy, invalid }) => (
          <PasswordInput
            id={id}
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            autoComplete="current-password"
            aria-invalid={invalid}
            aria-describedby={describedBy}
            autoFocus
          />
        )}
      </Field>
      <Field
        label="Mật khẩu mới"
        error={errors.next}
        hint={<LengthHint value={next} min={minLength} />}
      >
        {({ id, describedBy, invalid }) => (
          <PasswordInput
            id={id}
            value={next}
            onChange={(e) => setNext(e.target.value)}
            autoComplete="new-password"
            maxLength={128}
            aria-invalid={invalid}
            aria-describedby={describedBy}
          />
        )}
      </Field>
      <Field label="Nhập lại mật khẩu mới" error={errors.confirm}>
        {({ id, describedBy, invalid }) => (
          <PasswordInput
            id={id}
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            autoComplete="new-password"
            maxLength={128}
            aria-invalid={invalid}
            aria-describedby={describedBy}
          />
        )}
      </Field>
      <Button type="submit" className="h-10" disabled={submitting}>
        {submitting && <Loader2 className="animate-spin" aria-hidden />}
        Đổi mật khẩu
      </Button>
    </form>
  )
}

export function ChangePasswordDialog({
  open,
  onOpenChange,
  forced,
  minLength,
}: {
  open: boolean
  onOpenChange?: (open: boolean) => void
  forced: boolean
  minLength: number
}) {
  const block = (event: Event) => forced && event.preventDefault()
  return (
    <Dialog open={open} onOpenChange={forced ? undefined : onOpenChange}>
      <DialogContent
        className="gap-5 p-6 sm:max-w-md"
        showCloseButton={!forced}
        onEscapeKeyDown={block}
        onPointerDownOutside={block}
        onInteractOutside={block}
      >
        <DialogHeader>
          <DialogTitle className="text-xl font-semibold tracking-tight">
            {forced ? 'Đặt mật khẩu của bạn' : 'Đổi mật khẩu'}
          </DialogTitle>
          <DialogDescription>
            {forced
              ? 'Tài khoản đang dùng mật khẩu tạm do admin đặt. Đặt mật khẩu riêng để tiếp tục.'
              : 'Đổi xong, các máy khác đang đăng nhập tài khoản này sẽ bị đăng xuất.'}
          </DialogDescription>
        </DialogHeader>
        {open && <ChangePasswordForm minLength={minLength} forced={forced} />}
        {forced && (
          <Button
            variant="ghost"
            className="text-muted-foreground"
            onClick={() => api.logout().finally(() => reloadApp('/'))}
          >
            Đăng xuất
          </Button>
        )}
      </DialogContent>
    </Dialog>
  )
}
