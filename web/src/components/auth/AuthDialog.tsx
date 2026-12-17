/**
 * Hộp thoại Đăng nhập / Đăng ký (một hộp, đổi qua lại bằng liên kết ở cuối).
 *
 * - Đăng ký xong là đăng nhập luôn (yêu cầu của chủ dự án), tài khoản thường, chưa thuộc cửa hàng.
 * - Thành công thì tải lại cả trang (lib/auth.ts, reloadApp) để không còn dữ liệu của khách.
 * - Lỗi: kiểm trước ở trình duyệt (tên đăng nhập, độ dài mật khẩu) và hiện ngay dưới ô; lỗi từ
 *   máy chủ hiện ở khung đầu form và khung này nhận focus (ui-ux-pro-max: Focusable Error Summary).
 * - Đăng nhập sai chỉ có một câu chung do api trả về, không nói sai tên hay sai mật khẩu (OWASP).
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Loader2 } from 'lucide-react'

import {
  ErrorSummary,
  Field,
  LengthHint,
  PasswordInput,
  TextInput,
} from '@/components/auth/FormField'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Label } from '@/components/ui/label'
import { api, ApiError, type Me } from '@/lib/api'
import {
  reloadApp,
  setAuthDialog,
  useAuthDialog,
  USERNAME_HINT,
  USERNAME_PATTERN,
} from '@/lib/auth'


type Errors = { username?: string; displayName?: string; password?: string; form?: string }

function validate(
  mode: 'login' | 'register',
  values: { username: string; displayName: string; password: string },
  minLength: number,
): Errors {
  const errors: Errors = {}
  if (!values.username.trim()) errors.username = 'Nhập tên đăng nhập.'
  else if (mode === 'register' && !USERNAME_PATTERN.test(values.username.trim()))
    errors.username = USERNAME_HINT
  if (mode === 'register' && !values.displayName.trim()) errors.displayName = 'Nhập tên hiển thị.'
  if (!values.password) errors.password = 'Nhập mật khẩu.'
  else if (mode === 'register' && [...values.password.normalize('NFC')].length < minLength)
    errors.password = `Mật khẩu cần ít nhất ${minLength} ký tự.`
  return errors
}

/** Lỗi máy chủ: gắn vào đúng ô khi biết là ô nào, còn lại lên khung đầu form. */
function serverErrors(mode: 'login' | 'register', err: unknown): Errors {
  const message = err instanceof Error ? err.message : 'Không kết nối được máy chủ.'
  if (mode === 'register' && err instanceof ApiError) {
    if (err.status === 409) return { username: message }
    if (err.status === 400 && message.startsWith('Mật khẩu')) return { password: message }
  }
  return { form: message }
}

function AuthForm({ mode, me }: { mode: 'login' | 'register'; me: Me }) {
  const [username, setUsername] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [remember, setRemember] = useState(false)
  const [errors, setErrors] = useState<Errors>({})
  const [submitting, setSubmitting] = useState(false)
  const summaryRef = useRef<HTMLDivElement>(null)
  const isRegister = mode === 'register'
  const minLength = me.password_min_length

  // Lỗi mới từ máy chủ: chuyển focus vào khung lỗi để người dùng biết ngay
  useEffect(() => {
    if (errors.form) summaryRef.current?.focus()
  }, [errors.form])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    const found = validate(mode, { username, displayName, password }, minLength)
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
      const body = { username: username.trim(), password, remember }
      await (isRegister
        ? api.register({ ...body, display_name: displayName.trim() })
        : api.login(body))
      reloadApp()
    } catch (err) {
      setErrors(serverErrors(mode, err))
      setSubmitting(false)
    }
  }

  return (
    <form noValidate onSubmit={submit} className="flex flex-col gap-4">
      <ErrorSummary ref={summaryRef} message={errors.form ?? null} />
      {isRegister && (
        <Field label="Tên hiển thị" error={errors.displayName}>
          {({ id, describedBy, invalid }) => (
            <TextInput
              id={id}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              autoComplete="name"
              maxLength={100}
              aria-invalid={invalid}
              aria-describedby={describedBy}
              autoFocus
            />
          )}
        </Field>
      )}
      <Field
        label="Tên đăng nhập"
        error={errors.username}
        hint={isRegister && !errors.username ? USERNAME_HINT : undefined}
      >
        {({ id, describedBy, invalid }) => (
          <TextInput
            id={id}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            maxLength={32}
            aria-invalid={invalid}
            aria-describedby={describedBy}
            autoFocus={!isRegister}
          />
        )}
      </Field>
      <Field
        label="Mật khẩu"
        error={errors.password}
        hint={isRegister ? <LengthHint value={password} min={minLength} /> : undefined}
      >
        {({ id, describedBy, invalid }) => (
          <PasswordInput
            id={id}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={isRegister ? 'new-password' : 'current-password'}
            maxLength={128}
            aria-invalid={invalid}
            aria-describedby={describedBy}
          />
        )}
      </Field>
      <div className="flex items-center gap-2">
        <Checkbox
          id="remember"
          checked={remember}
          onCheckedChange={(value) => setRemember(value === true)}
        />
        <Label htmlFor="remember" className="font-normal">
          Ghi nhớ đăng nhập trên máy này (30 ngày)
        </Label>
      </div>
      <Button type="submit" className="h-10" disabled={submitting}>
        {submitting && <Loader2 className="animate-spin" aria-hidden />}
        {isRegister ? 'Tạo tài khoản' : 'Đăng nhập'}
      </Button>
    </form>
  )
}

export function AuthDialog({ me }: { me: Me }) {
  const mode = useAuthDialog()
  const isRegister = mode === 'register'
  return (
    <Dialog open={mode !== null} onOpenChange={(open) => !open && setAuthDialog(null)}>
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-xl font-semibold tracking-tight">
            {isRegister ? 'Tạo tài khoản' : 'Đăng nhập'}
          </DialogTitle>
          <DialogDescription>
            {isRegister
              ? 'Tài khoản mới dùng được Chat tự do. Muốn hỏi tài liệu của cửa hàng, nhờ admin thêm bạn vào cửa hàng.'
              : 'Đăng nhập để trò chuyện và xem lại các cuộc trò chuyện của bạn.'}
          </DialogDescription>
        </DialogHeader>
        {/* key: đổi dạng thì form mới, không giữ lỗi của dạng trước */}
        {mode && <AuthForm key={mode} mode={mode} me={me} />}
        {me.allow_registration && (
          <p className="text-center text-sm text-muted-foreground">
            {isRegister ? 'Đã có tài khoản? ' : 'Chưa có tài khoản? '}
            <button
              type="button"
              onClick={() => setAuthDialog(isRegister ? 'login' : 'register')}
              className="font-medium text-foreground underline underline-offset-4 outline-none hover:no-underline focus-visible:ring-2 focus-visible:ring-ring rounded-sm"
            >
              {isRegister ? 'Đăng nhập' : 'Đăng ký'}
            </button>
          </p>
        )}
      </DialogContent>
    </Dialog>
  )
}
