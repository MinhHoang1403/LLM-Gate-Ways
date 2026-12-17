/**
 * Mục "Kho tài liệu" trên trang Tài liệu: tạo kho, đổi tên, bật/tắt, xóa kho.
 *
 * Kho lưu trong bảng `stores` của api (api/app/routers/stores.py), không còn trong .env:
 * tạo kho xong là nạp tài liệu và hỏi được ngay, không phải sửa cấu hình hay khởi động lại.
 * Chế độ Tài liệu tìm trong mọi kho đang bật; tắt một kho để tạm không dùng mà không mất tài liệu.
 * Kho thuộc cửa hàng (workspace) đang làm việc. Nhân viên tạo, đổi tên, bật/tắt được; xóa cả kho
 * chỉ admin (chủ dự án chọn, api cũng chặn: routers/stores.py).
 */
import { useRef, useState, type FormEvent, type Ref } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Loader2, MoreHorizontal, Pencil, Plus, Trash2 } from 'lucide-react'
import { toast } from 'sonner'

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { api, type StoreItem } from '@/lib/api'
import { isAdmin, useMe } from '@/lib/auth'
import { DOCUMENTS_KEY, STORES_KEY } from '@/lib/queryKeys'

/** Giới hạn tên kho của api (schemas.StoreCreate) */
const MAX_NAME = 100

function useRefreshStores() {
  const queryClient = useQueryClient()
  return () => {
    queryClient.invalidateQueries({ queryKey: STORES_KEY })
    queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY })
  }
}

function CreateStoreForm({ autoFocus }: { autoFocus?: boolean }) {
  const refresh = useRefreshStores()
  const [name, setName] = useState('')
  const create = useMutation({
    mutationFn: (displayName: string) => api.createStore(displayName),
    onSuccess: (store) => {
      toast.success(`Đã tạo kho "${store.display_name}". Giờ có thể nạp tài liệu vào kho này.`)
      setName('')
      refresh()
    },
    onError: (err) => toast.error(err.message),
  })
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (name.trim()) create.mutate(name.trim())
  }
  return (
    <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
      <label htmlFor="new-store" className="sr-only">
        Tên kho mới
      </label>
      <Input
        id="new-store"
        value={name}
        maxLength={MAX_NAME}
        autoFocus={autoFocus}
        placeholder="Tên kho mới, ví dụ: Chính sách cửa hàng"
        onChange={(e) => setName(e.target.value)}
        className="sm:max-w-sm"
      />
      <Button type="submit" disabled={!name.trim() || create.isPending}>
        {create.isPending ? <Loader2 className="animate-spin" aria-hidden /> : <Plus aria-hidden />}
        Tạo kho
      </Button>
    </form>
  )
}

function RenameInput({
  store,
  onDone,
  inputRef,
}: {
  store: StoreItem
  onDone: () => void
  inputRef: Ref<HTMLInputElement>
}) {
  const refresh = useRefreshStores()
  const [name, setName] = useState(store.display_name)
  const rename = useMutation({
    mutationFn: (displayName: string) => api.updateStore(store.id, { display_name: displayName }),
    onSuccess: refresh,
    onError: (err) => toast.error(`Không đổi được tên: ${err.message}`),
  })
  const save = () => {
    const value = name.trim()
    if (value && value !== store.display_name) rename.mutate(value)
    onDone()
  }
  return (
    <Input
      ref={inputRef}
      value={name}
      maxLength={MAX_NAME}
      aria-label="Tên kho"
      onChange={(e) => setName(e.target.value)}
      onFocus={(e) => e.target.select()}
      onBlur={save}
      onKeyDown={(e) => {
        if (e.key === 'Enter') save()
        if (e.key === 'Escape') onDone()
      }}
      className="h-8"
    />
  )
}

function StoreRow({
  store,
  onDelete,
}: {
  store: StoreItem
  onDelete: () => void
}) {
  const refresh = useRefreshStores()
  const canDelete = isAdmin(useMe().data)
  const [editing, setEditing] = useState(false)
  // Ô đổi tên hiện ra lúc menu còn mở (menu giữ con trỏ nên autoFocus không ăn), và menu của Radix
  // khi đóng tự trả con trỏ về nút "…". Chọn Đổi tên thì chặn việc trả đó và đặt con trỏ vào ô nhập.
  const renaming = useRef(false)
  const inputRef = useRef<HTMLInputElement>(null)
  const toggle = useMutation({
    mutationFn: (enabled: boolean) => api.updateStore(store.id, { enabled }),
    onSuccess: refresh,
    onError: (err) => toast.error(`Không đổi được: ${err.message}`),
  })
  // Hiện ngay trạng thái đang đổi, không chờ api trả về
  const enabled = toggle.isPending ? toggle.variables : store.enabled
  const switchId = `store-enabled-${store.id}`

  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <div className="min-w-0 flex-1">
        {editing ? (
          <RenameInput store={store} onDone={() => setEditing(false)} inputRef={inputRef} />
        ) : (
          <p className="truncate font-medium" title={store.display_name}>
            {store.display_name}
          </p>
        )}
        <p className="text-xs text-muted-foreground">
          {store.document_count} tài liệu
          {!enabled && ' · đang tắt, chế độ Tài liệu không tìm trong kho này'}
        </p>
      </div>
      <label htmlFor={switchId} className="hidden text-sm text-muted-foreground sm:block">
        Dùng khi trả lời
      </label>
      <Switch
        id={switchId}
        checked={enabled}
        onCheckedChange={(checked) => toggle.mutate(checked)}
        aria-label={`Dùng kho "${store.display_name}" khi trả lời`}
      />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button size="icon-sm" variant="ghost" aria-label={`Tùy chọn cho kho "${store.display_name}"`}>
            <MoreHorizontal aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="end"
          onCloseAutoFocus={(e) => {
            if (renaming.current) {
              e.preventDefault()
              inputRef.current?.focus()
              inputRef.current?.select()
            }
            renaming.current = false
          }}
        >
          <DropdownMenuItem
            onSelect={() => {
              renaming.current = true
              setEditing(true)
            }}
          >
            <Pencil aria-hidden />
            Đổi tên
          </DropdownMenuItem>
          {canDelete && (
            <DropdownMenuItem variant="destructive" onSelect={onDelete}>
              <Trash2 aria-hidden />
              Xóa kho
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
    </li>
  )
}

export function StoreManager({ stores }: { stores: StoreItem[] }) {
  const refresh = useRefreshStores()
  const [deleting, setDeleting] = useState<StoreItem | null>(null)
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteStore(id),
    onSuccess: () => {
      toast.success('Đã xóa kho.')
      refresh()
    },
    onError: (err) => toast.error(`Không xóa được kho: ${err.message}`),
  })

  return (
    <section aria-labelledby="stores-title" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2 id="stores-title" className="text-base font-semibold">
          Kho tài liệu
        </h2>
        <p className="text-sm text-muted-foreground">
          Mỗi kho là một nhóm tài liệu, ví dụ chính sách cửa hàng hay hướng dẫn sản phẩm. Chế độ Tài
          liệu tìm trong tất cả các kho đang bật.
        </p>
      </div>
      {stores.length === 0 ? (
        <div className="flex flex-col gap-3 rounded-xl bg-muted/50 px-5 py-6">
          <p className="font-medium">Chưa có kho nào. Tạo kho đầu tiên để bắt đầu nạp tài liệu.</p>
          <CreateStoreForm autoFocus />
        </div>
      ) : (
        <>
          <ul className="divide-y divide-border rounded-xl border border-border bg-card">
            {stores.map((s) => (
              <StoreRow key={s.id} store={s} onDelete={() => setDeleting(s)} />
            ))}
          </ul>
          <CreateStoreForm />
        </>
      )}
      <AlertDialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Xóa kho "{deleting?.display_name}"?</AlertDialogTitle>
            <AlertDialogDescription>
              Kho và {deleting?.document_count ?? 0} tài liệu bên trong sẽ bị xóa vĩnh viễn trên File
              Search của Google, không khôi phục được. Muốn tạm ngừng dùng kho thì tắt "Dùng khi trả
              lời" thay vì xóa.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Hủy</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() => deleting && remove.mutate(deleting.id)}
            >
              Xóa kho
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  )
}
