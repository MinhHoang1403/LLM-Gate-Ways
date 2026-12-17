/**
 * Mục Tài khoản của trang Quản trị hệ thống.
 *
 * Admin chính thấy mọi tài khoản (lọc theo cửa hàng, tìm theo tên); admin cửa hàng chỉ thấy người
 * trong cửa hàng mình (api lọc, app/routers/admin.py). Menu thao tác của mỗi dòng chỉ hiện những
 * việc người xem được làm, theo đúng quy tắc của api (`canManage` dưới đây chép từ `can_manage`):
 * - không ai sửa admin chính hay chính mình ở đây;
 * - admin cửa hàng chỉ quản lý nhân viên: tạo, đặt lại mật khẩu, khóa/mở, đưa ra khỏi cửa hàng;
 * - chỉ admin chính cấp/bỏ quyền admin, chuyển cửa hàng, xóa tài khoản.
 * Tài khoản mới và tài khoản được đặt lại mật khẩu nhận mật khẩu tạm, phải đổi ở lần đăng nhập đầu.
 */
import { useDeferredValue, useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowRightLeft,
  Copy,
  KeyRound,
  Loader2,
  Lock,
  LogOut,
  MoreHorizontal,
  RefreshCw,
  Search,
  ShieldCheck,
  ShieldOff,
  Trash2,
  Unlock,
  UserPlus,
} from 'lucide-react'
import { toast } from 'sonner'

import { ConfirmDialog, QueryState } from '@/components/admin/shared'
import { ErrorSummary, Field, TextInput } from '@/components/auth/FormField'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ADMIN_KEY, listClass, temporaryPassword, useAdminMutation } from '@/lib/admin'
import { api, type Me, type UserItem, type WorkspaceItem } from '@/lib/api'
import { initials, ROLE_LABEL, USERNAME_HINT, USERNAME_PATTERN } from '@/lib/auth'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

const ALL = 'all'
const NONE = 'none'

/** Chép quy tắc `can_manage` của api để chỉ hiện thao tác được phép (api vẫn kiểm lại). */
function canManage(me: Me, target: UserItem): boolean {
  if (target.role === 'platform_admin' || target.id === me.user?.id) return false
  if (me.user?.role === 'platform_admin') return true
  return target.role === 'member'
}

function useWorkspaces(enabled: boolean) {
  return useQuery({
    queryKey: [...ADMIN_KEY, 'workspaces'],
    queryFn: api.workspaces,
    enabled,
  })
}

// --- Mật khẩu tạm ---

function TemporaryPasswordField({
  value,
  onChange,
  error,
}: {
  value: string
  onChange: (value: string) => void
  error?: string
}) {
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value)
      toast.success('Đã chép mật khẩu tạm.')
    } catch {
      toast.error('Trình duyệt không cho chép. Hãy chọn và chép bằng tay.')
    }
  }
  return (
    <Field
      label="Mật khẩu tạm"
      error={error}
      hint="Đưa mật khẩu này cho người dùng. Họ phải đổi ở lần đăng nhập đầu."
    >
      {({ id, describedBy, invalid }) => (
        <div className="flex gap-2">
          <TextInput
            id={id}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            autoComplete="off"
            spellCheck={false}
            aria-invalid={invalid}
            aria-describedby={describedBy}
            className="font-mono"
          />
          <Button
            type="button"
            variant="outline"
            size="icon"
            className="size-10"
            aria-label="Tạo mật khẩu ngẫu nhiên khác"
            title="Tạo mật khẩu ngẫu nhiên khác"
            onClick={() => onChange(temporaryPassword())}
          >
            <RefreshCw aria-hidden />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="icon"
            className="size-10"
            aria-label="Chép mật khẩu"
            title="Chép mật khẩu"
            onClick={copy}
          >
            <Copy aria-hidden />
          </Button>
        </div>
      )}
    </Field>
  )
}

// --- Tạo tài khoản ---

function CreateUserDialog({
  me,
  open,
  onOpenChange,
}: {
  me: Me
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const isPlatform = me.user?.role === 'platform_admin'
  const workspaces = useWorkspaces(isPlatform && open)
  const [username, setUsername] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState(temporaryPassword)
  const [workspaceId, setWorkspaceId] = useState(me.workspace?.id ?? NONE)
  const [error, setError] = useState<string | null>(null)
  const create = useAdminMutation(api.createUser, { error: 'Không tạo được tài khoản' })

  const reset = () => {
    setUsername('')
    setDisplayName('')
    setPassword(temporaryPassword())
    setError(null)
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!USERNAME_PATTERN.test(username.trim())) {
      setError(`Tên đăng nhập: ${USERNAME_HINT}`)
      return
    }
    if (!displayName.trim()) {
      setError('Nhập tên hiển thị.')
      return
    }
    create.mutate(
      {
        username: username.trim(),
        display_name: displayName.trim(),
        password,
        workspace_id: isPlatform && workspaceId !== NONE ? workspaceId : null,
      },
      {
        onSuccess: (user) => {
          toast.success(`Đã tạo tài khoản @${(user as UserItem).username}.`)
          reset()
          onOpenChange(false)
        },
        onError: (err) => setError(err.message),
      },
    )
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-semibold">Tạo tài khoản</DialogTitle>
          <DialogDescription>
            {isPlatform
              ? 'Chọn cửa hàng để tạo tài khoản nhân viên, hoặc để trống để tạo tài khoản thường.'
              : `Tài khoản nhân viên của ${me.workspace?.name}.`}
          </DialogDescription>
        </DialogHeader>
        <form noValidate onSubmit={submit} className="flex flex-col gap-4">
          <ErrorSummary message={error} />
          <Field label="Tên hiển thị">
            {({ id }) => (
              <TextInput
                id={id}
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                maxLength={100}
                autoFocus
              />
            )}
          </Field>
          <Field label="Tên đăng nhập" hint={USERNAME_HINT}>
            {({ id, describedBy }) => (
              <TextInput
                id={id}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="off"
                autoCapitalize="none"
                spellCheck={false}
                maxLength={32}
                aria-describedby={describedBy}
              />
            )}
          </Field>
          {isPlatform && (
            <Field label="Cửa hàng">
              {({ id }) => (
                <Select value={workspaceId} onValueChange={setWorkspaceId}>
                  <SelectTrigger id={id} className="h-10 w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>Không thuộc cửa hàng (tài khoản thường)</SelectItem>
                    {workspaces.data?.map((w) => (
                      <SelectItem key={w.id} value={w.id}>
                        {w.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            </Field>
          )}
          <TemporaryPasswordField value={password} onChange={setPassword} />
          <DialogFooter className="mx-0 mb-0 border-0 bg-transparent p-0">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Hủy
            </Button>
            <Button type="submit" disabled={create.isPending}>
              {create.isPending && <Loader2 className="animate-spin" aria-hidden />}
              Tạo tài khoản
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Đặt lại mật khẩu ---

function ResetPasswordDialog({ user, onClose }: { user: UserItem | null; onClose: () => void }) {
  const [password, setPassword] = useState(temporaryPassword)
  const [error, setError] = useState<string | null>(null)
  const reset = useAdminMutation(
    (value: { id: string; password: string }) => api.resetPassword(value.id, value.password),
    { error: 'Không đặt lại được mật khẩu' },
  )
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!user) return
    reset.mutate(
      { id: user.id, password },
      {
        onSuccess: () => {
          toast.success(`Đã đặt mật khẩu tạm cho @${user.username}.`)
          setPassword(temporaryPassword())
          setError(null)
          onClose()
        },
        onError: (err) => setError(err.message),
      },
    )
  }
  return (
    <Dialog open={user !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-semibold">Đặt lại mật khẩu</DialogTitle>
          <DialogDescription>
            @{user?.username} sẽ bị đăng xuất trên mọi máy và phải đổi mật khẩu tạm này ở lần
            đăng nhập sau.
          </DialogDescription>
        </DialogHeader>
        <form noValidate onSubmit={submit} className="flex flex-col gap-4">
          <ErrorSummary message={error} />
          <TemporaryPasswordField value={password} onChange={setPassword} />
          <DialogFooter className="mx-0 mb-0 border-0 bg-transparent p-0">
            <Button type="button" variant="outline" onClick={onClose}>
              Hủy
            </Button>
            <Button type="submit" disabled={reset.isPending}>
              {reset.isPending && <Loader2 className="animate-spin" aria-hidden />}
              Đặt lại mật khẩu
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

// --- Chuyển cửa hàng (chỉ admin chính) ---

function MoveUserDialog({ user, onClose }: { user: UserItem | null; onClose: () => void }) {
  const workspaces = useWorkspaces(user !== null)
  const [target, setTarget] = useState('')
  const move = useAdminMutation(
    (value: { id: string; workspace_id: string }) =>
      api.updateUser(value.id, { workspace_id: value.workspace_id }),
    { success: 'Đã chuyển cửa hàng.', error: 'Không chuyển được' },
  )
  const choices = (workspaces.data ?? []).filter((w) => w.id !== user?.workspace?.id)
  return (
    <Dialog open={user !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-semibold">Chuyển @{user?.username} sang cửa hàng khác</DialogTitle>
          <DialogDescription>
            {user?.workspace
              ? `Các cuộc trò chuyện của người này ở ${user.workspace.name} sẽ bị xóa (có dữ liệu của cửa hàng cũ). `
              : ''}
            Người này thành nhân viên ở cửa hàng mới và bị đăng xuất trên mọi máy.
          </DialogDescription>
        </DialogHeader>
        <Select value={target} onValueChange={setTarget}>
          <SelectTrigger className="h-10 w-full" aria-label="Cửa hàng mới">
            <SelectValue placeholder="Chọn cửa hàng" />
          </SelectTrigger>
          <SelectContent>
            {choices.map((w) => (
              <SelectItem key={w.id} value={w.id}>
                {w.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <DialogFooter className="mx-0 mb-0 border-0 bg-transparent p-0">
          <Button variant="outline" onClick={onClose}>
            Hủy
          </Button>
          <Button
            disabled={!target || move.isPending}
            onClick={() =>
              user &&
              move.mutate(
                { id: user.id, workspace_id: target },
                {
                  onSuccess: () => {
                    setTarget('')
                    onClose()
                  },
                },
              )
            }
          >
            {move.isPending && <Loader2 className="animate-spin" aria-hidden />}
            Chuyển
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

// --- Danh sách ---

type Pending =
  | { kind: 'reset' | 'move' | 'remove' | 'delete' | 'revoke'; user: UserItem }
  | null

function StatusTags({ user }: { user: UserItem }) {
  const tags: { label: string; tone: 'danger' | 'warn' }[] = []
  if (!user.is_active) tags.push({ label: 'Đã khóa', tone: 'danger' })
  else if (user.locked) tags.push({ label: 'Tạm khóa do nhập sai', tone: 'warn' })
  if (user.must_change_password) tags.push({ label: 'Chờ đổi mật khẩu', tone: 'warn' })
  return tags.map((t) => (
    <span
      key={t.label}
      className={cn(
        'rounded-md px-1.5 py-0.5 text-[11px] font-medium',
        t.tone === 'danger' ? 'bg-danger-soft text-destructive' : 'bg-src-warn-soft text-src-warn',
      )}
    >
      {t.label}
    </span>
  ))
}

function UserRow({
  me,
  user,
  onPending,
}: {
  me: Me
  user: UserItem
  onPending: (p: Pending) => void
}) {
  const isPlatform = me.user?.role === 'platform_admin'
  const manageable = canManage(me, user)
  const update = useAdminMutation(
    (body: Parameters<typeof api.updateUser>[1]) => api.updateUser(user.id, body),
    { success: 'Đã cập nhật tài khoản.', error: 'Không cập nhật được' },
  )
  const place = user.workspace?.name ?? 'Không thuộc cửa hàng'
  const isYou = user.id === me.user?.id

  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <span
        aria-hidden
        className={cn(
          'grid size-9 shrink-0 place-items-center rounded-full text-xs font-semibold',
          user.is_active ? 'bg-secondary text-secondary-foreground' : 'bg-muted text-muted-foreground',
        )}
      >
        {initials(user.display_name)}
      </span>
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="truncate font-medium">{user.display_name}</span>
          <span className="truncate text-sm text-muted-foreground">@{user.username}</span>
          {isYou && <span className="text-xs text-muted-foreground">(bạn)</span>}
          <StatusTags user={user} />
        </p>
        <p className="truncate text-xs text-muted-foreground">
          {ROLE_LABEL[user.role]}
          {user.role !== 'platform_admin' && isPlatform && ` · ${place}`}
          {' · '}
          {user.last_login_at
            ? `đăng nhập ${formatDateTime(user.last_login_at)}`
            : 'chưa đăng nhập lần nào'}
        </p>
      </div>
      {manageable && (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button size="icon-sm" variant="ghost" aria-label={`Thao tác với @${user.username}`}>
              <MoreHorizontal aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-60">
            <DropdownMenuItem onSelect={() => onPending({ kind: 'reset', user })}>
              <KeyRound aria-hidden />
              Đặt lại mật khẩu
            </DropdownMenuItem>
            {user.is_active ? (
              <DropdownMenuItem onSelect={() => update.mutate({ is_active: false })}>
                <Lock aria-hidden />
                Khóa tài khoản
              </DropdownMenuItem>
            ) : (
              <DropdownMenuItem onSelect={() => update.mutate({ is_active: true })}>
                <Unlock aria-hidden />
                Mở khóa tài khoản
              </DropdownMenuItem>
            )}
            {isPlatform && user.workspace && user.role === 'member' && (
              <DropdownMenuItem onSelect={() => update.mutate({ workspace_role: 'admin' })}>
                <ShieldCheck aria-hidden />
                Cấp quyền admin cửa hàng
              </DropdownMenuItem>
            )}
            {isPlatform && user.role === 'workspace_admin' && (
              <DropdownMenuItem onSelect={() => onPending({ kind: 'revoke', user })}>
                <ShieldOff aria-hidden />
                Bỏ quyền admin cửa hàng
              </DropdownMenuItem>
            )}
            {isPlatform && (
              <DropdownMenuItem onSelect={() => onPending({ kind: 'move', user })}>
                <ArrowRightLeft aria-hidden />
                {user.workspace ? 'Chuyển sang cửa hàng khác' : 'Thêm vào cửa hàng'}
              </DropdownMenuItem>
            )}
            {user.workspace && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem variant="destructive" onSelect={() => onPending({ kind: 'remove', user })}>
                  <LogOut aria-hidden />
                  Đưa ra khỏi cửa hàng
                </DropdownMenuItem>
              </>
            )}
            {isPlatform && (
              <DropdownMenuItem variant="destructive" onSelect={() => onPending({ kind: 'delete', user })}>
                <Trash2 aria-hidden />
                Xóa tài khoản
              </DropdownMenuItem>
            )}
          </DropdownMenuContent>
        </DropdownMenu>
      )}
    </li>
  )
}

export function UsersPanel({ me }: { me: Me }) {
  const isPlatform = me.user?.role === 'platform_admin'
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState(ALL)
  const [creating, setCreating] = useState(false)
  const [pending, setPending] = useState<Pending>(null)
  const q = useDeferredValue(search)
  const workspaceId = isPlatform && filter !== ALL ? filter : undefined
  const workspaces = useWorkspaces(isPlatform)
  const users = useQuery({
    queryKey: [...ADMIN_KEY, 'users', q, workspaceId ?? ''],
    queryFn: () => api.users({ q, workspace_id: workspaceId }),
    placeholderData: (previous) => previous,
  })
  const remove = useAdminMutation((id: string) => api.updateUser(id, { remove_from_workspace: true }), {
    success: 'Đã đưa ra khỏi cửa hàng.',
    error: 'Không thực hiện được',
  })
  const revoke = useAdminMutation((id: string) => api.updateUser(id, { workspace_role: 'member' }), {
    success: 'Đã bỏ quyền admin.',
    error: 'Không thực hiện được',
  })
  const destroy = useAdminMutation(api.deleteUser, {
    success: 'Đã xóa tài khoản.',
    error: 'Không xóa được',
  })
  const close = () => setPending(null)
  const target = pending?.user

  return (
    <section aria-labelledby="users-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 id="users-title" className="text-base font-semibold">
            Tài khoản
          </h2>
          <p className="text-sm text-muted-foreground">
            {isPlatform
              ? 'Mọi tài khoản trong hệ thống. Cấp quyền admin cho chủ cửa hàng để họ tự quản lý nhân viên.'
              : `Nhân viên của ${me.workspace?.name}. Bạn tạo tài khoản, đặt lại mật khẩu, khóa hoặc đưa nhân viên ra khỏi cửa hàng.`}
          </p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <UserPlus aria-hidden />
          Tạo tài khoản
        </Button>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden
          />
          <Input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm theo tên hoặc tên đăng nhập"
            aria-label="Tìm tài khoản"
            className="h-10 pl-9"
          />
        </div>
        {isPlatform && (
          <Select value={filter} onValueChange={setFilter}>
            <SelectTrigger className="h-10 w-full sm:w-60" aria-label="Lọc theo cửa hàng">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>Mọi cửa hàng</SelectItem>
              {workspaces.data?.map((w: WorkspaceItem) => (
                <SelectItem key={w.id} value={w.id}>
                  {w.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      </div>
      <QueryState
        query={users}
        label="danh sách tài khoản"
        empty={search ? 'Không có tài khoản nào khớp.' : 'Chưa có tài khoản nào.'}
      >
        {(rows) => (
          <ul className={listClass} aria-busy={users.isFetching}>
            {rows.map((u) => (
              <UserRow key={u.id} me={me} user={u} onPending={setPending} />
            ))}
          </ul>
        )}
      </QueryState>

      <CreateUserDialog me={me} open={creating} onOpenChange={setCreating} />
      <ResetPasswordDialog user={pending?.kind === 'reset' ? pending.user : null} onClose={close} />
      <MoveUserDialog user={pending?.kind === 'move' ? pending.user : null} onClose={close} />
      <ConfirmDialog
        open={pending?.kind === 'remove'}
        onOpenChange={(open) => !open && close()}
        title={`Đưa @${target?.username} ra khỏi ${target?.workspace?.name}?`}
        confirmLabel="Đưa ra khỏi cửa hàng"
        onConfirm={() => target && remove.mutate(target.id)}
      >
        <p>
          Người này thành tài khoản thường, không còn xem được kho và tài liệu của cửa hàng. Các
          cuộc trò chuyện của họ trong cửa hàng sẽ bị xóa, không khôi phục được.
        </p>
      </ConfirmDialog>
      <ConfirmDialog
        open={pending?.kind === 'revoke'}
        onOpenChange={(open) => !open && close()}
        title={`Bỏ quyền admin của @${target?.username}?`}
        confirmLabel="Bỏ quyền admin"
        onConfirm={() => target && revoke.mutate(target.id)}
      >
        <p>Người này vẫn là nhân viên của {target?.workspace?.name}, nhưng không quản lý tài khoản được nữa.</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={pending?.kind === 'delete'}
        onOpenChange={(open) => !open && close()}
        title={`Xóa tài khoản @${target?.username}?`}
        confirmLabel="Xóa tài khoản"
        onConfirm={() => target && destroy.mutate(target.id)}
      >
        <p>
          Tài khoản và mọi cuộc trò chuyện của người này bị xóa vĩnh viễn. Muốn tạm ngừng thì khóa
          tài khoản thay vì xóa.
        </p>
      </ConfirmDialog>
    </section>
  )
}
