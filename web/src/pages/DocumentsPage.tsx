/**
 * Trang Tài liệu (kế hoạch mục 9.2): quản lý kho (StoreManager), kéo thả tải tệp lên File Search,
 * chọn chủ đề, bảng tài liệu với trạng thái (đang nạp / sẵn sàng / lỗi), nút xóa.
 * Có từ hai kho trở lên thì hiện ô chọn kho khi nạp và tên kho dưới tên tệp;
 * một kho thì giữ giao diện gọn; chưa có kho thì ẩn vùng tải lên (phải tạo kho trước).
 * Tệp đang nạp thì tự làm mới bảng mỗi 3 giây cho tới khi xong.
 * Kho và tài liệu là của cửa hàng (workspace) đang làm việc; tên cửa hàng hiện ở tiêu đề.
 * Chưa có workspace (admin chính chưa chọn) thì hướng dẫn chọn ở menu tài khoản.
 * Khách dùng thử: tiêu đề "Tài liệu của bạn", báo giới hạn (số kho, số tệp, dung lượng, tự xóa)
 * và mục "Tài liệu mẫu" chỉ đọc (kho của cửa hàng mẫu mà khách hỏi được, api GET /api/documents/demo).
 */
import { useRef, useState, type DragEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleAlert, CircleCheck, FileText, FileUp, Loader2, Trash2 } from 'lucide-react'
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
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { StoreManager } from '@/components/documents/StoreManager'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { api, type DocumentItem, type DocumentStatus, type GuestInfo, type StoreItem } from '@/lib/api'
import { useMe } from '@/lib/auth'
import { formatBytes, formatDateTime } from '@/lib/format'
import { DOCUMENTS_KEY, STORES_KEY } from '@/lib/queryKeys'
import { cn } from '@/lib/utils'

/** Giới hạn của khối api (api/app/routers/documents.py); khách dùng thử nhỏ hơn (Me.guest) */
const MAX_MB = 100

function StatusBadge({ status }: { status: DocumentStatus }) {
  const styles = {
    processing: { label: 'Đang nạp', icon: Loader2, tone: 'bg-src-chat-soft text-src-chat', spin: true },
    ready: { label: 'Sẵn sàng', icon: CircleCheck, tone: 'bg-src-docs-soft text-src-docs', spin: false },
    failed: { label: 'Lỗi', icon: CircleAlert, tone: 'bg-danger-soft text-destructive', spin: false },
  }[status]
  const Icon = styles.icon
  return (
    <span className={cn('inline-flex h-6 items-center gap-1.5 rounded-md px-2 text-xs font-medium', styles.tone)}>
      <Icon className={cn('size-3.5', styles.spin && 'animate-spin')} aria-hidden />
      {styles.label}
    </span>
  )
}

/** Tên hiển thị của kho; kho không còn trong bảng thì hiện phần cuối tên trên Google. */
function storeLabel(stores: StoreItem[], name: string | null): string {
  if (!name) return '–'
  return stores.find((s) => s.name === name)?.display_name ?? name.replace('fileSearchStores/', '')
}

function UploadZone({ stores, maxMb }: { stores: StoreItem[]; maxMb: number }) {
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [topic, setTopic] = useState('')
  // null = kho tạo đầu tiên; chỉ cho chọn khi có từ hai kho. Kho đã chọn bị xóa thì về kho đầu.
  const [store, setStore] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const chosenStore = stores.some((s) => s.name === store) ? store : (stores[0]?.name ?? null)

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadDocument(file, topic, chosenStore),
    onSuccess: (doc) => {
      toast.success(`Đang nạp "${doc.display_name}". Thường mất dưới một phút.`)
      queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY })
      queryClient.invalidateQueries({ queryKey: STORES_KEY })
    },
    onError: (err, file) => toast.error(`Không tải lên được "${file.name}": ${err.message}`),
  })

  const send = (files: FileList | null) => {
    for (const file of Array.from(files ?? [])) {
      if (file.size === 0) toast.error(`"${file.name}" là tệp rỗng.`)
      else if (file.size > maxMb * 1024 * 1024) toast.error(`"${file.name}" lớn hơn ${maxMb} MB.`)
      else upload.mutate(file)
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    send(e.dataTransfer.files)
  }

  return (
    <section aria-labelledby="upload-title" className="flex flex-col gap-3">
      <h2 id="upload-title" className="text-base font-semibold">
        Tải tài liệu lên
      </h2>
      {/* Ô Kho và Chủ đề đặt trước vùng thả: tệp được tải lên ngay khi chọn nên phải chọn trước */}
      <div className="flex flex-col gap-3 sm:flex-row">
        {stores.length > 1 && (
          <div className="flex flex-col gap-1.5 sm:w-64">
            <label id="store-label" className="text-sm font-medium">
              Kho
            </label>
            <Select value={chosenStore ?? undefined} onValueChange={setStore}>
              <SelectTrigger aria-labelledby="store-label" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {stores.map((s) => (
                  <SelectItem key={s.name} value={s.name}>
                    {s.display_name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}
        <div className="flex flex-col gap-1.5 sm:w-64">
          <label htmlFor="topic" className="text-sm font-medium">
            Chủ đề <span className="font-normal text-muted-foreground">(tùy chọn)</span>
          </label>
          <Input
            id="topic"
            value={topic}
            maxLength={100}
            placeholder="Ví dụ: doi-tra"
            onChange={(e) => setTopic(e.target.value)}
          />
        </div>
      </div>
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cn(
          'flex flex-col items-center gap-3 rounded-xl border border-dashed px-6 py-8 text-center transition-colors',
          dragging ? 'border-primary/60 bg-accent/60' : 'border-border bg-muted/40',
        )}
      >
        <FileUp className="size-6 text-primary" aria-hidden />
        <div className="flex flex-col gap-1">
          <p className="font-medium">Kéo thả tệp vào đây</p>
          <p className="text-sm text-muted-foreground">PDF, Word, Excel, CSV, Markdown, TXT… tối đa {maxMb} MB mỗi tệp</p>
        </div>
        <Button variant="outline" onClick={() => inputRef.current?.click()} disabled={upload.isPending}>
          {upload.isPending && <Loader2 className="animate-spin" aria-hidden />}
          Chọn tệp
        </Button>
        <input
          ref={inputRef}
          type="file"
          multiple
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(e) => {
            send(e.target.files)
            e.target.value = ''
          }}
        />
      </div>
    </section>
  )
}

function DocumentsTable({ documents, stores }: { documents: DocumentItem[]; stores: StoreItem[] }) {
  const showStore = stores.length > 1
  const queryClient = useQueryClient()
  const [deleting, setDeleting] = useState<DocumentItem | null>(null)
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY })
      queryClient.invalidateQueries({ queryKey: STORES_KEY })
    },
    onError: (err) => toast.error(`Không xóa được: ${err.message}`),
  })

  return (
    <>
      {/* Điện thoại chỉ giữ Tên tệp, Trạng thái, Xóa; các cột phụ hiện từ màn hình sm/md trở lên */}
      <div className="overflow-x-auto rounded-xl border border-border bg-card">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="pl-4">Tên tệp</TableHead>
              <TableHead className="hidden sm:table-cell">Chủ đề</TableHead>
              <TableHead className="hidden text-right sm:table-cell">Dung lượng</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="hidden md:table-cell">Ngày thêm</TableHead>
              <TableHead className="w-12 pr-4">
                <span className="sr-only">Thao tác</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {documents.map((doc) => (
              <TableRow key={doc.id}>
                {/* Tên kho là dòng phụ dưới tên tệp, không thành cột riêng: thêm cột làm bảng tràn
                    khi thanh bên đang mở, và điện thoại vẫn thấy được tài liệu ở kho nào */}
                <TableCell className="pl-4 whitespace-normal sm:max-w-72" title={doc.display_name}>
                  <span className="block font-medium [overflow-wrap:anywhere] sm:truncate">{doc.display_name}</span>
                  {showStore && (
                    <span className="block truncate text-xs text-muted-foreground">
                      <span className="sr-only">Kho: </span>
                      {storeLabel(stores, doc.store)}
                    </span>
                  )}
                </TableCell>
                <TableCell className="hidden text-muted-foreground sm:table-cell">{doc.topic ?? '–'}</TableCell>
                <TableCell className="tabular hidden text-right text-muted-foreground sm:table-cell">
                  {formatBytes(doc.size_bytes)}
                </TableCell>
                <TableCell>
                  <StatusBadge status={doc.status} />
                </TableCell>
                <TableCell className="tabular hidden text-muted-foreground md:table-cell">
                  {formatDateTime(doc.created_at)}
                </TableCell>
                <TableCell className="pr-4">
                  <Button
                    size="icon-sm"
                    variant="ghost"
                    aria-label={`Xóa ${doc.display_name}`}
                    onClick={() => setDeleting(doc)}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <AlertDialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Xóa tài liệu?</AlertDialogTitle>
            <AlertDialogDescription>
              "{deleting?.display_name}" sẽ bị xóa khỏi kho trên File Search. Chế độ Tài liệu sẽ không
              còn trả lời từ tệp này.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Hủy</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() => deleting && remove.mutate(deleting.id)}
            >
              Xóa
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

function DocumentsSection({ stores }: { stores: StoreItem[] }) {
  const documents = useQuery({
    queryKey: DOCUMENTS_KEY,
    queryFn: api.documents,
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.status === 'processing') ? 3000 : false,
  })

  if (documents.isPending) {
    return (
      <div className="flex flex-col gap-2" aria-label="Đang tải">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-11 w-full rounded-lg" />
        ))}
      </div>
    )
  }
  if (documents.isError) {
    return (
      <div role="alert" className="flex items-center justify-between gap-3 rounded-xl bg-danger-soft px-4 py-3 text-sm">
        <span>Không tải được danh sách tài liệu: {documents.error.message}</span>
        <Button size="sm" variant="outline" onClick={() => documents.refetch()}>
          Thử lại
        </Button>
      </div>
    )
  }
  if (documents.data.length === 0) {
    return (
      <div className="rounded-xl bg-muted/50 px-6 py-10 text-center">
        <p className="font-medium">Chưa có tài liệu nào</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Tạo kho rồi tải tệp lên ở trên. Khi tệp sẵn sàng, chế độ Tài liệu sẽ trả lời từ tệp đó.
        </p>
      </div>
    )
  }
  return <DocumentsTable documents={documents.data} stores={stores} />
}

function StoresSection({ stores }: { stores: ReturnType<typeof useStores> }) {
  if (stores.isPending) return <Skeleton className="h-28 w-full rounded-xl" aria-label="Đang tải kho" />
  if (stores.isError) {
    return (
      <div role="alert" className="flex items-center justify-between gap-3 rounded-xl bg-danger-soft px-4 py-3 text-sm">
        <span>Không tải được danh sách kho: {stores.error.message}</span>
        <Button size="sm" variant="outline" onClick={() => stores.refetch()}>
          Thử lại
        </Button>
      </div>
    )
  }
  return <StoreManager stores={stores.data} />
}

function useStores() {
  return useQuery({ queryKey: STORES_KEY, queryFn: api.stores })
}

/** Admin chính chưa chọn workspace: chưa có kho nào để quản lý. */
function NoWorkspace() {
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-4 px-4 py-10 sm:px-8">
        <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight">Tài liệu</h1>
        <div className="rounded-xl bg-muted/50 px-6 py-10 text-center">
          <p className="font-medium">Chưa chọn cửa hàng</p>
          <p className="mx-auto mt-1 max-w-prose text-sm text-muted-foreground">
            Kho và tài liệu thuộc từng cửa hàng. Mở menu tài khoản ở cuối thanh bên, chọn
            Workspace đang làm việc rồi quay lại trang này.
          </p>
        </div>
      </div>
    </div>
  )
}

/** Tài liệu mẫu khách hỏi được: chỉ xem danh sách, không sửa, không xóa. */
function DemoSection() {
  const demo = useQuery({ queryKey: [...DOCUMENTS_KEY, 'demo'], queryFn: api.demoDocuments })
  if (demo.isPending) return <Skeleton className="h-28 w-full rounded-xl" aria-label="Đang tải tài liệu mẫu" />
  if (demo.isError || demo.data.length === 0) return null
  return (
    <section aria-labelledby="demo-title" className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <h2 id="demo-title" className="flex items-center gap-2 text-base font-semibold">
          Tài liệu mẫu
          <span className="rounded-md bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground">
            Chỉ đọc
          </span>
        </h2>
        <p className="max-w-prose text-sm text-muted-foreground">
          Bộ tài liệu của một cửa hàng giả lập, có sẵn để bạn hỏi thử ở chế độ Tài liệu cùng với tệp
          của bạn.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {demo.data.map((store) => (
          <div key={store.display_name} className="min-w-0 rounded-xl border border-border px-4 py-3">
            <p className="font-medium">{store.display_name}</p>
            <ul className="mt-2 flex flex-col gap-1 text-sm text-muted-foreground">
              {store.documents.map((doc) => (
                <li key={doc.id} className="flex items-center gap-2">
                  <FileText className="size-3.5 shrink-0" aria-hidden />
                  <span className="truncate" title={doc.display_name}>
                    {doc.display_name}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}

export function DocumentsPage() {
  const me = useMe().data
  if (!me?.workspace) return <NoWorkspace />
  return <WorkspaceDocuments workspaceName={me.workspace.name} guest={me.guest} />
}

/** Lời giới thiệu cho khách: tệp của khách ở đâu, giới hạn bao nhiêu, bao giờ tự xóa. */
function guestIntro(g: GuestInfo): string {
  return (
    `Tối đa ${g.max_stores} kho, ${g.max_files} tệp, mỗi tệp ${g.max_file_mb} MB. ` +
    `Chỉ bạn thấy và hỏi được các tệp này; kho và tệp tự xóa sau ${g.retention_days} ngày ` +
    'không dùng. Không nạp tài liệu thật hay thông tin cá nhân.'
  )
}

function WorkspaceDocuments({ workspaceName, guest }: { workspaceName: string; guest: GuestInfo | null }) {
  const stores = useStores()
  const storeList = stores.data ?? []
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-10 px-4 py-10 sm:px-8">
        <header className="flex flex-col gap-2">
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight text-balance">
            {guest ? 'Tài liệu của bạn' : `Tài liệu · ${workspaceName}`}
          </h1>
          <p className="max-w-prose text-[0.9375rem] leading-relaxed text-muted-foreground">
            Tệp được lưu trên File Search của Google. Chế độ Tài liệu tìm trong các kho đang bật,
            chỉ trả lời từ các tệp đã sẵn sàng và ghi rõ tên tệp làm nguồn.{' '}
            {guest
              ? guestIntro(guest)
              : 'Cửa hàng khác không thấy và không hỏi được các tệp này.'}
          </p>
        </header>
        <StoresSection stores={stores} />
        {storeList.length > 0 && <UploadZone stores={storeList} maxMb={guest?.max_file_mb ?? MAX_MB} />}
        <section aria-labelledby="list-title" className="flex flex-col gap-3">
          <h2 id="list-title" className="text-base font-semibold">
            Đã nạp
          </h2>
          <DocumentsSection stores={storeList} />
        </section>
        {guest && <DemoSection />}
      </div>
    </div>
  )
}
