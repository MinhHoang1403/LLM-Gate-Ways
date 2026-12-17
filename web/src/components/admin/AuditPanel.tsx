/**
 * Mục Nhật ký của trang Quản trị: ai đã làm gì, lúc nào, ở cửa hàng nào (200 dòng mới nhất).
 * Admin chính thấy tất cả; admin cửa hàng chỉ thấy cửa hàng mình (api lọc).
 * Mã thao tác do api ghi (app/routers/*.py, hàm `audit`); tên tiếng Việt để hiển thị ở đây.
 */
import { useQuery } from '@tanstack/react-query'

import { QueryState } from '@/components/admin/shared'
import { ADMIN_KEY, listClass } from '@/lib/admin'
import { api, type Me } from '@/lib/api'
import { formatDateTime } from '@/lib/format'

const ACTION_LABEL: Record<string, string> = {
  tao_tai_khoan: 'Tạo tài khoản',
  khoa_tai_khoan: 'Khóa tài khoản',
  mo_khoa_tai_khoan: 'Mở khóa tài khoản',
  khoa_tam_dang_nhap: 'Tạm khóa do nhập sai mật khẩu',
  dat_lai_mat_khau: 'Đặt lại mật khẩu',
  doi_mat_khau: 'Đổi mật khẩu',
  cap_quyen_admin: 'Cấp quyền admin',
  bo_quyen_admin: 'Bỏ quyền admin',
  dua_vao_workspace: 'Đưa vào cửa hàng',
  dua_ra_khoi_workspace: 'Đưa ra khỏi cửa hàng',
  xoa_tai_khoan: 'Xóa tài khoản',
  tao_workspace: 'Tạo cửa hàng',
  doi_ten_workspace: 'Đổi tên cửa hàng',
  tam_dung_workspace: 'Tạm dừng cửa hàng',
  mo_workspace: 'Mở lại cửa hàng',
  xoa_workspace: 'Xóa cửa hàng',
  gan_kho: 'Gán kho cho cửa hàng',
  xoa_kho_chua_gan: 'Xóa kho chưa gán',
  tao_kho: 'Tạo kho',
  bat_kho: 'Bật kho',
  tat_kho: 'Tắt kho',
  xoa_kho: 'Xóa kho',
  nap_tai_lieu: 'Nạp tài liệu',
  xoa_tai_lieu: 'Xóa tài liệu',
}

export function AuditPanel({ me }: { me: Me }) {
  const isPlatform = me.user?.role === 'platform_admin'
  const entries = useQuery({ queryKey: [...ADMIN_KEY, 'audit'], queryFn: api.audit })
  return (
    <section aria-labelledby="audit-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="audit-title" className="text-base font-semibold">
          Nhật ký
        </h2>
        <p className="text-sm text-muted-foreground">
          {isPlatform
            ? 'Các thao tác quản trị, kho và tài liệu trong mọi cửa hàng, mới nhất ở trên.'
            : `Các thao tác quản trị, kho và tài liệu ở ${me.workspace?.name}, mới nhất ở trên.`}
        </p>
      </div>
      <QueryState query={entries} label="nhật ký" empty="Chưa có thao tác nào.">
        {(rows) => (
          <ol className={listClass}>
            {rows.map((e) => (
              <li key={e.id} className="flex flex-col gap-0.5 px-4 py-2.5 sm:flex-row sm:items-baseline sm:gap-4">
                <time
                  dateTime={e.created_at}
                  className="shrink-0 text-xs text-muted-foreground tabular-nums sm:w-32"
                >
                  {formatDateTime(e.created_at)}
                </time>
                <p className="min-w-0 flex-1 text-sm">
                  <span className="font-medium">{ACTION_LABEL[e.action] ?? e.action}</span>
                  {e.target && <span className="break-words"> · {e.target}</span>}
                </p>
                <p className="shrink-0 truncate text-xs text-muted-foreground sm:max-w-56">
                  {e.actor_name}
                  {isPlatform && e.workspace_name && ` · ${e.workspace_name}`}
                </p>
              </li>
            ))}
          </ol>
        )}
      </QueryState>
    </section>
  )
}
