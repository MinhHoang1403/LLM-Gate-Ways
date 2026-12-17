/**
 * Trang Quản trị hệ thống `/quan-tri` (chỉ admin; App.tsx không mở trang này cho người khác).
 *
 * - Admin chính: Tài khoản (mọi tài khoản), Cửa hàng, Kho chưa gán, Nhật ký.
 * - Admin cửa hàng: Tài khoản (nhân viên của cửa hàng mình), Nhật ký của cửa hàng.
 * Thẻ (tab) đang mở ghi vào địa chỉ (`?muc=`) để tải lại trang vẫn đúng chỗ.
 * Quyền thật do api kiểm (app/routers/admin.py); giao diện chỉ ẩn những gì không được làm.
 */
import { useSearchParams } from 'react-router'

import { AuditPanel } from '@/components/admin/AuditPanel'
import { UnassignedStoresPanel } from '@/components/admin/UnassignedStoresPanel'
import { UsersPanel } from '@/components/admin/UsersPanel'
import { WorkspacesPanel } from '@/components/admin/WorkspacesPanel'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { Me } from '@/lib/api'

type Section = { id: string; label: string; platformOnly?: boolean }

const SECTIONS: Section[] = [
  { id: 'tai-khoan', label: 'Tài khoản' },
  { id: 'cua-hang', label: 'Cửa hàng', platformOnly: true },
  { id: 'kho-chua-gan', label: 'Kho chưa gán', platformOnly: true },
  { id: 'nhat-ky', label: 'Nhật ký' },
]

export function AdminPage({ me }: { me: Me }) {
  const isPlatform = me.user?.role === 'platform_admin'
  const sections = SECTIONS.filter((s) => isPlatform || !s.platformOnly)
  const [params, setParams] = useSearchParams()
  const current = sections.find((s) => s.id === params.get('muc'))?.id ?? sections[0].id

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-8 px-4 py-10 sm:px-8">
        <header className="flex flex-col gap-2">
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight text-balance">
            Quản trị hệ thống
          </h1>
          <p className="max-w-prose text-[0.9375rem] leading-relaxed text-muted-foreground">
            {isPlatform
              ? 'Bạn là admin chính: quản lý mọi cửa hàng và tài khoản. Mỗi cửa hàng chỉ thấy dữ liệu của mình.'
              : `Bạn là admin của ${me.workspace?.name}: quản lý tài khoản nhân viên của cửa hàng.`}
          </p>
        </header>
        <Tabs
          value={current}
          onValueChange={(value) => setParams({ muc: value }, { replace: true })}
          className="gap-6"
        >
          {/* Màn hình hẹp: lưới 2 cột để mọi tab đều thấy (cuộn ngang thì tab đang chọn có thể bị che) */}
          <TabsList className="grid w-full grid-cols-2 group-data-horizontal/tabs:h-auto sm:flex sm:w-fit sm:group-data-horizontal/tabs:h-8">
            {sections.map((s) => (
              <TabsTrigger key={s.id} value={s.id} className="h-8 px-3 sm:h-[calc(100%-1px)] sm:flex-none">
                {s.label}
              </TabsTrigger>
            ))}
          </TabsList>
          <TabsContent value="tai-khoan">
            <UsersPanel me={me} />
          </TabsContent>
          {isPlatform && (
            <>
              <TabsContent value="cua-hang">
                <WorkspacesPanel />
              </TabsContent>
              <TabsContent value="kho-chua-gan">
                <UnassignedStoresPanel />
              </TabsContent>
            </>
          )}
          <TabsContent value="nhat-ky">
            <AuditPanel me={me} />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  )
}
