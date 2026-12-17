/**
 * Component dùng chung của trang Quản trị hệ thống (pages/AdminPage.tsx); hằng và hàm ở lib/admin.ts:
 * - `ConfirmDialog`: hộp xác nhận cho thao tác khó hoàn tác (ui-ux-pro-max: Confirmation Dialogs);
 * - `QueryState`: khung đang tải / lỗi kèm Thử lại / rỗng, giống trang Tài liệu.
 */
import type { ReactNode } from 'react'
import type { UseQueryResult } from '@tanstack/react-query'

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
import { Skeleton } from '@/components/ui/skeleton'

export function ConfirmDialog({
  open,
  onOpenChange,
  title,
  children,
  confirmLabel,
  destructive = true,
  onConfirm,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  children: ReactNode
  confirmLabel: string
  destructive?: boolean
  onConfirm: () => void
}) {
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2">{children}</div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Hủy</AlertDialogCancel>
          <AlertDialogAction variant={destructive ? 'destructive' : 'default'} onClick={onConfirm}>
            {confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export function QueryState<T>({
  query,
  label,
  empty,
  children,
}: {
  query: UseQueryResult<T[]>
  label: string
  empty: ReactNode
  children: (data: T[]) => ReactNode
}) {
  if (query.isPending) {
    return (
      <div className="flex flex-col gap-2" aria-label={`Đang tải ${label}`}>
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-14 w-full rounded-lg" />
        ))}
      </div>
    )
  }
  if (query.isError) {
    return (
      <div
        role="alert"
        className="flex items-center justify-between gap-3 rounded-xl bg-danger-soft px-4 py-3 text-sm"
      >
        <span>
          Không tải được {label}: {query.error.message}
        </span>
        <Button size="sm" variant="outline" onClick={() => query.refetch()}>
          Thử lại
        </Button>
      </div>
    )
  }
  if (query.data.length === 0) {
    return <div className="rounded-xl bg-muted/50 px-6 py-10 text-center text-sm">{empty}</div>
  }
  return <>{children(query.data)}</>
}
