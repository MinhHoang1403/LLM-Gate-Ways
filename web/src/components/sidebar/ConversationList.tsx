/**
 * Danh sách hội thoại ở thanh bên (kế hoạch mục 9.2): mở, đổi tên, xóa.
 * Dữ liệu từ `GET /api/conversations` (mới nhất trước), làm mới sau mỗi câu trả lời.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MoreHorizontal, Pencil, Trash2 } from 'lucide-react'
import { NavLink, useMatch, useNavigate } from 'react-router'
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type Conversation } from '@/lib/api'
import { CONVERSATIONS_KEY } from '@/lib/queryKeys'
import { cn } from '@/lib/utils'

function RenameInput({ conversation, onDone }: { conversation: Conversation; onDone: () => void }) {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState(conversation.title)
  const rename = useMutation({
    mutationFn: (value: string) => api.renameConversation(conversation.id, value),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY }),
    onError: (err) => toast.error(`Không đổi được tên: ${err.message}`),
  })
  const save = () => {
    const value = title.trim()
    if (value && value !== conversation.title) rename.mutate(value)
    onDone()
  }
  return (
    <input
      autoFocus
      value={title}
      maxLength={200}
      aria-label="Tên cuộc trò chuyện"
      onChange={(e) => setTitle(e.target.value)}
      onFocus={(e) => e.target.select()}
      onBlur={save}
      onKeyDown={(e) => {
        if (e.key === 'Enter') save()
        if (e.key === 'Escape') onDone()
      }}
      className="h-8 w-full rounded-md border border-sidebar-ring/60 bg-sidebar-accent px-2 text-sm text-sidebar-accent-foreground outline-none"
    />
  )
}

function ConversationItem({
  conversation,
  onNavigate,
  onRename,
  onDelete,
}: {
  conversation: Conversation
  onNavigate?: () => void
  onRename: () => void
  onDelete: () => void
}) {
  return (
    <li className="group/item relative">
      <NavLink
        to={`/c/${conversation.id}`}
        onClick={onNavigate}
        className={({ isActive }) =>
          cn(
            'flex h-8 items-center rounded-md pr-8 pl-2.5 text-sm transition-colors',
            isActive
              ? 'bg-sidebar-accent text-sidebar-accent-foreground'
              : 'text-sidebar-foreground/85 hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground',
          )
        }
      >
        <span className="truncate">{conversation.title}</span>
      </NavLink>
      {/* Nút tùy chọn hiện khi rê chuột; máy cảm ứng không rê chuột được (hover:none) nên luôn hiện */}
      <DropdownMenu>
        <DropdownMenuTrigger
          aria-label={`Tùy chọn cho "${conversation.title}"`}
          className="absolute top-1 right-1 flex size-6 items-center justify-center rounded text-sidebar-muted opacity-0 group-hover/item:opacity-100 hover:text-sidebar-foreground focus-visible:opacity-100 aria-expanded:opacity-100 [@media(hover:none)]:opacity-100"
        >
          <MoreHorizontal className="size-4" aria-hidden />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" side="right">
          <DropdownMenuItem onSelect={onRename}>
            <Pencil aria-hidden />
            Đổi tên
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onSelect={onDelete}>
            <Trash2 aria-hidden />
            Xóa
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </li>
  )
}

export function ConversationList({ onNavigate }: { onNavigate?: () => void }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const activeId = useMatch('/c/:id')?.params.id
  const [editingId, setEditingId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<Conversation | null>(null)

  const conversations = useQuery({ queryKey: CONVERSATIONS_KEY, queryFn: api.conversations })
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteConversation(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY })
      if (id === activeId) navigate('/')
    },
    onError: (err) => toast.error(`Không xóa được: ${err.message}`),
  })

  if (conversations.isPending) {
    return (
      <div className="flex flex-col gap-2 px-2.5 py-1" aria-label="Đang tải">
        {[70, 85, 60].map((w) => (
          <Skeleton key={w} className="h-4 bg-sidebar-accent" style={{ width: `${w}%` }} />
        ))}
      </div>
    )
  }
  if (conversations.isError) {
    return (
      <p className="px-2.5 text-sm text-sidebar-muted">
        Không tải được danh sách.{' '}
        <button type="button" className="underline" onClick={() => conversations.refetch()}>
          Thử lại
        </button>
      </p>
    )
  }
  if (conversations.data.length === 0) {
    return <p className="px-2.5 text-sm text-sidebar-muted">Chưa có cuộc trò chuyện nào.</p>
  }

  return (
    <>
      <ul className="flex flex-col gap-0.5">
        {conversations.data.map((c) =>
          editingId === c.id ? (
            <li key={c.id}>
              <RenameInput conversation={c} onDone={() => setEditingId(null)} />
            </li>
          ) : (
            <ConversationItem
              key={c.id}
              conversation={c}
              onNavigate={onNavigate}
              onRename={() => setEditingId(c.id)}
              onDelete={() => setDeleting(c)}
            />
          ),
        )}
      </ul>
      <AlertDialog open={deleting !== null} onOpenChange={(open) => !open && setDeleting(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Xóa cuộc trò chuyện?</AlertDialogTitle>
            <AlertDialogDescription>
              "{deleting?.title}" và toàn bộ tin nhắn trong đó sẽ bị xóa, không khôi phục được.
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
