/**
 * Trang Tài liệu (kế hoạch mục 9.2): kéo thả tải tệp lên File Search store, chọn chủ đề,
 * bảng tài liệu với trạng thái (đang nạp / sẵn sàng / lỗi), nút xóa.
 * Tệp đang nạp thì tự làm mới bảng mỗi 3 giây cho tới khi xong.
 */
import { useRef, useState, type DragEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CircleAlert, CircleCheck, FileUp, Loader2, Trash2 } from 'lucide-react'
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
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { api, type DocumentItem, type DocumentStatus } from '@/lib/api'
import { formatBytes, formatDateTime } from '@/lib/format'
import { DOCUMENTS_KEY } from '@/lib/queryKeys'
import { cn } from '@/lib/utils'

/** Giới hạn của khối api (api/app/routers/documents.py) */
const MAX_BYTES = 100 * 1024 * 1024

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

function UploadZone() {
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [topic, setTopic] = useState('')
  const [dragging, setDragging] = useState(false)

  const upload = useMutation({
    mutationFn: (file: File) => api.uploadDocument(file, topic),
    onSuccess: (doc) => {
      toast.success(`Đang nạp "${doc.display_name}". Thường mất dưới một phút.`)
      queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY })
    },
    onError: (err, file) => toast.error(`Không tải lên được "${file.name}": ${err.message}`),
  })

  const send = (files: FileList | null) => {
    for (const file of Array.from(files ?? [])) {
      if (file.size === 0) toast.error(`"${file.name}" là tệp rỗng.`)
      else if (file.size > MAX_BYTES) toast.error(`"${file.name}" lớn hơn 100 MB.`)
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
      <h2 id="upload-title" className="sr-only">
        Tải tài liệu lên
      </h2>
      {/* Ô Chủ đề đặt trước vùng thả: tệp được tải lên ngay khi chọn, chủ đề phải nhập trước */}
      <div className="flex flex-col gap-1.5 sm:max-w-xs">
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
          <p className="text-sm text-muted-foreground">PDF, Word, Markdown, TXT, CSV, JSON… tối đa 100 MB mỗi tệp</p>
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

function DocumentsTable({ documents }: { documents: DocumentItem[] }) {
  const queryClient = useQueryClient()
  const [deleting, setDeleting] = useState<DocumentItem | null>(null)
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteDocument(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: DOCUMENTS_KEY }),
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
                <TableCell className="pl-4 font-medium whitespace-normal [overflow-wrap:anywhere] sm:max-w-72 sm:truncate sm:whitespace-nowrap" title={doc.display_name}>
                  {doc.display_name}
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
              "{deleting?.display_name}" sẽ bị xóa khỏi File Search store. Chế độ Tài liệu sẽ không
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

function DocumentsSection() {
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
          Tải tệp lên ở trên. Khi tệp sẵn sàng, chế độ Tài liệu sẽ trả lời từ tệp đó.
        </p>
      </div>
    )
  }
  return <DocumentsTable documents={documents.data} />
}

export function DocumentsPage() {
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-10 px-4 py-10 sm:px-8">
        <header className="flex flex-col gap-2">
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight">Tài liệu</h1>
          <p className="max-w-prose text-[0.9375rem] leading-relaxed text-muted-foreground">
            Tệp được lưu trên File Search của Google. Chế độ Tài liệu chỉ trả lời từ các tệp đã sẵn
            sàng và ghi rõ tên tệp làm nguồn.
          </p>
        </header>
        <UploadZone />
        <section aria-labelledby="list-title" className="flex flex-col gap-3">
          <h2 id="list-title" className="text-base font-semibold">
            Đã nạp
          </h2>
          <DocumentsSection />
        </section>
      </div>
    </div>
  )
}
