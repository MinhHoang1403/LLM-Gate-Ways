/**
 * Mục Cửa hàng (workspace) của trang Quản trị, chỉ admin chính thấy.
 * Mỗi cửa hàng là một vùng dữ liệu riêng: kho, tài liệu, nhân viên, cuộc trò chuyện
 * (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3). Tạo, đổi tên, tạm dừng / mở lại, đặt làm kho mẫu
 * cho khách dùng thử (khách hỏi được các kho đang bật của nó, chỉ đọc), xóa.
 * Xóa phải gõ đúng tên cửa hàng: xóa luôn kho trên Google, tài liệu, cuộc trò chuyện; nhân viên
 * thành tài khoản thường (api kiểm lại `confirm_name`).
 */
import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { FlaskConical, Loader2, MoreHorizontal, Pause, Pencil, Play, Plus, Trash2 } from 'lucide-react'
import { toast } from 'sonner'

import { QueryState } from '@/components/admin/shared'
import { Field, TextInput } from '@/components/auth/FormField'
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
import { ADMIN_KEY, listClass, useAdminMutation } from '@/lib/admin'
import { api, type WorkspaceItem } from '@/lib/api'

function CreateWorkspaceForm() {
  const [name, setName] = useState('')
  const create = useAdminMutation(api.createWorkspace, { error: 'Không tạo được cửa hàng' })
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!name.trim()) return
    create.mutate(name.trim(), {
      onSuccess: () => {
        toast.success(`Đã tạo cửa hàng "${name.trim()}".`)
        setName('')
      },
    })
  }
  return (
    <form onSubmit={submit} className="flex gap-2">
      <Input
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="Tên cửa hàng mới, ví dụ: Cửa hàng Quận 1"
        aria-label="Tên cửa hàng mới"
        maxLength={100}
        className="h-10"
      />
      <Button type="submit" variant="outline" className="h-10" disabled={!name.trim() || create.isPending}>
        {create.isPending ? <Loader2 className="animate-spin" aria-hidden /> : <Plus aria-hidden />}
        Tạo cửa hàng
      </Button>
    </form>
  )
}

function RenameDialog({ workspace, onClose }: { workspace: WorkspaceItem | null; onClose: () => void }) {
  // `key` ở nơi gọi đổi theo cửa hàng nên state khởi tạo lại bằng tên hiện tại
  const [name, setName] = useState(workspace?.name ?? '')
  const rename = useAdminMutation(
    (value: { id: string; name: string }) => api.updateWorkspace(value.id, { name: value.name }),
    { success: 'Đã đổi tên cửa hàng.', error: 'Không đổi được tên' },
  )
  return (
    <Dialog
      open={workspace !== null}
      onOpenChange={(open) => !open && onClose()}
    >
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-semibold">Đổi tên cửa hàng</DialogTitle>
          <DialogDescription>Tên mới hiện ngay với mọi tài khoản của cửa hàng.</DialogDescription>
        </DialogHeader>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (workspace && name.trim())
              rename.mutate({ id: workspace.id, name: name.trim() }, { onSuccess: onClose })
          }}
          className="flex flex-col gap-4"
        >
          <Field label="Tên cửa hàng">
            {({ id }) => (
              <TextInput
                id={id}
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={100}
                autoFocus
              />
            )}
          </Field>
          <DialogFooter className="mx-0 mb-0 border-0 bg-transparent p-0">
            <Button type="button" variant="outline" onClick={onClose}>
              Hủy
            </Button>
            <Button type="submit" disabled={rename.isPending}>
              Lưu
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

/** Xóa cửa hàng: phải gõ đúng tên (thao tác không hoàn tác được, xóa cả dữ liệu trên Google). */
function DeleteDialog({ workspace, onClose }: { workspace: WorkspaceItem | null; onClose: () => void }) {
  const [typed, setTyped] = useState('')
  const destroy = useAdminMutation(
    (value: { id: string; name: string }) => api.deleteWorkspace(value.id, value.name),
    { success: 'Đã xóa cửa hàng.', error: 'Không xóa được cửa hàng' },
  )
  const matches = typed.trim() === workspace?.name
  const close = () => {
    setTyped('')
    onClose()
  }
  return (
    <Dialog open={workspace !== null} onOpenChange={(open) => !open && close()}>
      <DialogContent className="gap-5 p-6 sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="text-lg font-semibold">Xóa cửa hàng "{workspace?.name}"?</DialogTitle>
          <DialogDescription asChild>
            <div className="flex flex-col gap-2">
              <p>Không khôi phục được. Sẽ xóa vĩnh viễn:</p>
              <ul className="list-disc pl-5">
                <li>{workspace?.store_count} kho và {workspace?.document_count} tài liệu trên Google</li>
                <li>mọi cuộc trò chuyện trong cửa hàng</li>
              </ul>
              <p>
                {workspace?.member_count} tài khoản của cửa hàng thành tài khoản thường. Muốn tạm
                ngừng thì chọn Tạm dừng thay vì xóa.
              </p>
            </div>
          </DialogDescription>
        </DialogHeader>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (workspace && matches)
              destroy.mutate({ id: workspace.id, name: typed.trim() }, { onSuccess: close })
          }}
          className="flex flex-col gap-4"
        >
          <Field label={`Gõ "${workspace?.name}" để xác nhận`}>
            {({ id }) => (
              <TextInput
                id={id}
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                autoComplete="off"
                autoFocus
              />
            )}
          </Field>
          <DialogFooter className="mx-0 mb-0 border-0 bg-transparent p-0">
            <Button type="button" variant="outline" onClick={close}>
              Hủy
            </Button>
            <Button type="submit" variant="destructive" disabled={!matches || destroy.isPending}>
              {destroy.isPending && <Loader2 className="animate-spin" aria-hidden />}
              Xóa cửa hàng
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function WorkspaceRow({
  workspace,
  onRename,
  onDelete,
}: {
  workspace: WorkspaceItem
  onRename: () => void
  onDelete: () => void
}) {
  const toggle = useAdminMutation(
    (is_active: boolean) => api.updateWorkspace(workspace.id, { is_active }),
    { error: 'Không đổi được trạng thái' },
  )
  const toggleDemo = useAdminMutation(
    (is_demo: boolean) => api.updateWorkspace(workspace.id, { is_demo }),
    { error: 'Không đổi được kho mẫu' },
  )
  const w = workspace
  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-2">
          <span className="truncate font-medium">{w.name}</span>
          {!w.is_active && (
            <span className="rounded-md bg-src-warn-soft px-1.5 py-0.5 text-[11px] font-medium text-src-warn">
              Tạm dừng
            </span>
          )}
          {w.is_demo && (
            <span className="rounded-md bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground">
              Kho mẫu cho khách
            </span>
          )}
        </p>
        <p className="text-xs text-muted-foreground tabular-nums">
          {w.member_count} tài khoản ({w.admin_count} admin) · {w.store_count} kho ·{' '}
          {w.document_count} tài liệu
          {!w.is_active && ' · nhân viên không dùng được kho, tài liệu'}
        </p>
      </div>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button size="icon-sm" variant="ghost" aria-label={`Thao tác với cửa hàng "${w.name}"`}>
            <MoreHorizontal aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={onRename}>
            <Pencil aria-hidden />
            Đổi tên
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => toggle.mutate(!w.is_active)}>
            {w.is_active ? <Pause aria-hidden /> : <Play aria-hidden />}
            {w.is_active ? 'Tạm dừng' : 'Mở lại'}
          </DropdownMenuItem>
          <DropdownMenuItem onSelect={() => toggleDemo.mutate(!w.is_demo)}>
            <FlaskConical aria-hidden />
            {w.is_demo ? 'Bỏ làm kho mẫu cho khách' : 'Dùng làm kho mẫu cho khách'}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem variant="destructive" onSelect={onDelete}>
            <Trash2 aria-hidden />
            Xóa cửa hàng
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </li>
  )
}

export function WorkspacesPanel() {
  const workspaces = useQuery({ queryKey: [...ADMIN_KEY, 'workspaces'], queryFn: api.workspaces })
  const [renaming, setRenaming] = useState<WorkspaceItem | null>(null)
  const [deleting, setDeleting] = useState<WorkspaceItem | null>(null)
  return (
    <section aria-labelledby="workspaces-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="workspaces-title" className="text-base font-semibold">
          Cửa hàng
        </h2>
        <p className="text-sm text-muted-foreground">
          Mỗi cửa hàng có kho, tài liệu và nhân viên riêng; cửa hàng này không thấy dữ liệu của cửa
          hàng khác. Tạo cửa hàng, rồi ở mục Tài khoản thêm chủ cửa hàng vào và cấp quyền admin.
        </p>
      </div>
      <QueryState
        query={workspaces}
        label="danh sách cửa hàng"
        empty="Chưa có cửa hàng nào. Tạo cửa hàng đầu tiên ở dưới."
      >
        {(rows) => (
          <ul className={listClass}>
            {rows.map((w) => (
              <WorkspaceRow
                key={w.id}
                workspace={w}
                onRename={() => setRenaming(w)}
                onDelete={() => setDeleting(w)}
              />
            ))}
          </ul>
        )}
      </QueryState>
      <CreateWorkspaceForm />
      <RenameDialog key={renaming?.id ?? 'none'} workspace={renaming} onClose={() => setRenaming(null)} />
      <DeleteDialog workspace={deleting} onClose={() => setDeleting(null)} />
    </section>
  )
}
