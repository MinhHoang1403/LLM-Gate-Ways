/**
 * Trang chat: `/` là cuộc trò chuyện mới, `/c/:id` là cuộc trò chuyện đã có.
 *
 * Mỗi cuộc trò chuyện có một runtime assistant-ui riêng (đổi `key` thì tạo lại).
 * Cuộc mới chỉ được tạo trên api ở lần gửi đầu tiên; lúc đó địa chỉ đổi sang `/c/:id`
 * nhưng giữ nguyên runtime để câu trả lời đang chạy không bị ngắt.
 */
import { useMemo, useState } from 'react'
import { AssistantRuntimeProvider, useLocalRuntime } from '@assistant-ui/react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'

import { Thread } from '@/components/chat/Thread'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type Message } from '@/lib/api'
import { ME_KEY } from '@/lib/auth'
import { CONVERSATIONS_KEY } from '@/lib/queryKeys'
import { createChatAdapter, toThreadMessage } from '@/lib/runtime'

type ChatRuntimeProps = {
  conversationId: string | undefined
  history: Message[]
  onCreated: (id: string) => void
}

function ChatRuntime({ conversationId, history, onCreated }: ChatRuntimeProps) {
  const queryClient = useQueryClient()
  // Adapter tạo một lần cho mỗi cuộc trò chuyện; id giữ trong closure,
  // cuộc mới thì tạo trên api ở lần gửi đầu tiên rồi nhớ lại.
  const [adapter] = useState(() => {
    let currentId = conversationId
    return createChatAdapter({
      getConversationId: async () => {
        if (currentId) return currentId
        const created = await api.createConversation()
        currentId = created.id
        onCreated(created.id)
        return created.id
      },
      sentIds: new Set(history.filter((m) => m.role === 'user').map((m) => m.id)),
      onSettled: () => {
        queryClient.invalidateQueries({ queryKey: CONVERSATIONS_KEY })
        // Số câu đã hỏi trong 24 giờ (menu tài khoản) vừa tăng
        queryClient.invalidateQueries({ queryKey: ME_KEY })
      },
    })
  })
  const initialMessages = useMemo(() => history.map(toThreadMessage), [history])
  const runtime = useLocalRuntime(adapter, { initialMessages })

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread />
    </AssistantRuntimeProvider>
  )
}

/** Nạp tin nhắn cũ rồi mới dựng runtime (initialMessages chỉ đọc lúc tạo). */
function ConversationView({ conversationId, onCreated }: Omit<ChatRuntimeProps, 'history'>) {
  // Id lúc mở: cuộc mới được tạo giữa chừng thì không nạp lại.
  const [openedId] = useState(conversationId)
  const messages = useQuery({
    queryKey: ['messages', openedId],
    queryFn: () => api.messages(openedId!),
    enabled: openedId !== undefined,
    staleTime: Infinity,
    gcTime: 0,
  })

  if (openedId === undefined) {
    return <ChatRuntime conversationId={undefined} history={[]} onCreated={onCreated} />
  }
  if (messages.isPending) {
    return (
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 pt-10" aria-label="Đang tải">
        <Skeleton className="ml-auto h-10 w-2/5 rounded-2xl" />
        <Skeleton className="h-4 w-4/5" />
        <Skeleton className="h-4 w-3/5" />
      </div>
    )
  }
  if (messages.isError) {
    const notFound = 'status' in messages.error && messages.error.status === 404
    return (
      <div className="mx-auto flex max-w-md flex-col items-center gap-3 px-4 pt-24 text-center">
        <h1 className="text-lg font-semibold">
          {notFound ? 'Không tìm thấy cuộc trò chuyện' : 'Không tải được tin nhắn'}
        </h1>
        <p className="text-sm text-muted-foreground">
          {notFound ? 'Cuộc trò chuyện này có thể đã bị xóa.' : messages.error.message}
        </p>
        {!notFound && (
          <Button variant="outline" onClick={() => messages.refetch()}>
            Thử lại
          </Button>
        )}
      </div>
    )
  }
  return <ChatRuntime conversationId={openedId} history={messages.data} onCreated={onCreated} />
}

export function ChatPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [createdId, setCreatedId] = useState<string | null>(null)
  const [view, setView] = useState({ key: id ?? 'new', conversationId: id })

  // Đổi địa chỉ: cuộc vừa tạo ở đây thì giữ runtime; còn lại mở runtime mới.
  // (Điều chỉnh state ngay khi render: https://react.dev/learn/you-might-not-need-an-effect)
  if (id !== view.conversationId) {
    setView(
      id !== undefined && id === createdId
        ? { key: view.key, conversationId: id }
        : { key: id ?? `new:${view.key}`, conversationId: id },
    )
  }

  const onCreated = (newId: string) => {
    setCreatedId(newId)
    navigate(`/c/${newId}`, { replace: true })
  }

  return <ConversationView key={view.key} conversationId={view.conversationId} onCreated={onCreated} />
}
