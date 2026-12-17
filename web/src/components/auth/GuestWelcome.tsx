/**
 * Màn hình chính khi chưa đăng nhập: khách không chat được (chủ dự án chọn, để mọi lượt hỏi gắn
 * với một tài khoản và giới hạn được số câu). Hai nút mở hộp thoại Đăng nhập / Đăng ký.
 */
import { Button } from '@/components/ui/button'
import { setAuthDialog } from '@/lib/auth'

export function GuestWelcome({ allowRegistration }: { allowRegistration: boolean }) {
  return (
    <div className="flex h-full items-center px-4 sm:px-6">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 pb-16">
        <div className="flex flex-col gap-3">
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-tight text-balance">
            Hỏi tài liệu cửa hàng, có nguồn rõ ràng
          </h1>
          <p className="max-w-prose text-[0.9375rem] leading-relaxed text-muted-foreground">
            Nhân viên hỏi về chính sách, sản phẩm, quy trình và nhận câu trả lời trích từ tài liệu
            của cửa hàng mình. Tài khoản tự đăng ký dùng được Chat tự do với Gemini.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button className="h-10 px-5" onClick={() => setAuthDialog('login')}>
            Đăng nhập
          </Button>
          {allowRegistration && (
            <Button variant="outline" className="h-10 px-5" onClick={() => setAuthDialog('register')}>
              Đăng ký
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}
