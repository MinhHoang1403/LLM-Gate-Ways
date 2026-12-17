/**
 * Mục Kho chưa gán của trang Quản trị, chỉ admin chính thấy.
 * Kho có trên Google (cùng API key) mà chưa thuộc cửa hàng nào, ví dụ kho tạo trước khi có đăng
 * nhập hoặc tạo thẳng trên Google. Lúc khởi động api đưa các kho này vào đây thay vì tự gán cho
 * một cửa hàng, để tài liệu của cửa hàng này không lọt sang cửa hàng khác
 * (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3, lớp 4). Admin chính gán cho đúng cửa hàng, hoặc xóa.
 */
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'

import { ConfirmDialog, QueryState } from '@/components/admin/shared'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ADMIN_KEY, listClass, useAdminMutation } from '@/lib/admin'
import { api, type UnassignedStore, type WorkspaceItem } from '@/lib/api'

function StoreRow({
  store,
  workspaces,
  onDelete,
}: {
  store: UnassignedStore
  workspaces: WorkspaceItem[]
  onDelete: () => void
}) {
  const [target, setTarget] = useState('')
  const assign = useAdminMutation(
    (workspaceId: string) => api.assignStore(store.id, workspaceId),
    { success: `Đã gán kho "${store.display_name}".`, error: 'Không gán được kho' },
  )
  return (
    <li className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium">{store.display_name}</p>
        <p className="truncate text-xs text-muted-foreground">
          {store.document_count} tài liệu · <span className="font-mono">{store.name}</span>
        </p>
      </div>
      <div className="flex items-center gap-2">
        <Select value={target} onValueChange={setTarget}>
          <SelectTrigger className="h-9 w-full sm:w-52" aria-label={`Cửa hàng nhận kho "${store.display_name}"`}>
            <SelectValue placeholder="Chọn cửa hàng" />
          </SelectTrigger>
          <SelectContent>
            {workspaces.map((w) => (
              <SelectItem key={w.id} value={w.id}>
                {w.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Button
          variant="outline"
          disabled={!target || assign.isPending}
          onClick={() => assign.mutate(target)}
        >
          Gán
        </Button>
        <Button
          size="icon-sm"
          variant="ghost"
          aria-label={`Xóa kho "${store.display_name}"`}
          title="Xóa kho"
          onClick={onDelete}
        >
          <Trash2 aria-hidden />
        </Button>
      </div>
    </li>
  )
}

export function UnassignedStoresPanel() {
  const stores = useQuery({ queryKey: [...ADMIN_KEY, 'unassigned'], queryFn: api.unassignedStores })
  const workspaces = useQuery({ queryKey: [...ADMIN_KEY, 'workspaces'], queryFn: api.workspaces })
  const [deleting, setDeleting] = useState<UnassignedStore | null>(null)
  const destroy = useAdminMutation(api.deleteUnassignedStore, {
    success: 'Đã xóa kho.',
    error: 'Không xóa được kho',
  })
  return (
    <section aria-labelledby="unassigned-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="unassigned-title" className="text-base font-semibold">
          Kho chưa gán
        </h2>
        <p className="text-sm text-muted-foreground">
          Kho có trên Google nhưng chưa thuộc cửa hàng nào, nên chưa ai hỏi được. Gán cho đúng cửa
          hàng để nhân viên ở đó dùng.
        </p>
      </div>
      <QueryState query={stores} label="kho chưa gán" empty="Không có kho nào chưa gán.">
        {(rows) => (
          <ul className={listClass}>
            {rows.map((s) => (
              <StoreRow
                key={s.id}
                store={s}
                workspaces={workspaces.data ?? []}
                onDelete={() => setDeleting(s)}
              />
            ))}
          </ul>
        )}
      </QueryState>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Xóa kho "${deleting?.display_name}"?`}
        confirmLabel="Xóa kho"
        onConfirm={() => deleting && destroy.mutate(deleting.id)}
      >
        <p>
          Kho và {deleting?.document_count ?? 0} tài liệu bên trong bị xóa vĩnh viễn trên Google,
          không khôi phục được.
        </p>
      </ConfirmDialog>
    </section>
  )
}
