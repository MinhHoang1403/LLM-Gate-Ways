# Thiết kế giao diện LLM Gateway

Ghi lại các lựa chọn đã chốt (chọn bằng skill `ui-ux-pro-max`, dựng và rà soát bằng `impeccable`), để lần sau dùng lại, không chọn lại từ đầu. Token màu nằm trong `src/index.css`.

## Hướng chung

- **Phong cách:** tối giản kiểu Thụy Sĩ (Minimalism/Swiss), dạng ứng dụng làm việc (Operate): rõ ràng, dễ quét, ít trang trí.
- **Chỉ giao diện sáng, nền trắng.** Chủ dự án yêu cầu không dùng màu tối (16/12/2026), nên không có chế độ tối và không có nút sáng/tối.
- **Chữ ký riêng:** mỗi câu trả lời có một "tem nguồn" màu (Từ tài liệu / Từ web / Chat tự do / Không có / Cần hỏi lại / Đã chặn) và các thẻ tên tệp, liên kết bên dưới.

## Màu (OKLCH, `src/index.css`)

| Vai trò | Token | Giá trị | Dùng cho |
|---|---|---|---|
| Nền | `--background` | `oklch(1 0 0)` (trắng) | Khung chat, trang |
| Chữ | `--foreground` | `oklch(0.22 0.02 222)` | Chữ chính |
| Chữ phụ | `--muted-foreground` | `oklch(0.47 0.02 222)` | Mô tả, dòng thông số (đạt 4.5:1 trên nền trắng) |
| Nền phụ | `--muted`, `--secondary` | `oklch(0.955 …)` | Bong bóng câu hỏi, thẻ nhỏ, câu hỏi mẫu |
| Hành động | `--primary` | `oklch(0.17 0 0)` (đen) | Nút Gửi, logo, liên kết, vòng focus |
| Viền | `--border` | `oklch(0.94 0.004 210)` | Viền 1px rất nhạt |
| Thanh bên | `--sidebar` | `oklch(0.982 0.004 200)` | Trắng ngà, ngăn với khung chat bằng viền 1px |
| Nguồn Tài liệu | `--src-docs` / `-soft` | đen trên xám nhạt | Tem "Từ tài liệu", trạng thái "Sẵn sàng" |
| Nguồn Web | `--src-web` / `-soft` | chàm (indigo) | Tem "Từ web", thẻ liên kết, công tắc Tìm web |
| Không có / hỏi lại | `--src-warn` / `-soft` | hổ phách | Tem "Không có trong tài liệu", "Cần hỏi lại" |
| Lỗi, đã chặn | `--destructive`, `--danger-soft` | đỏ | Khung lỗi + nút Thử lại, tem "Đã chặn" |

Màu không bao giờ là dấu hiệu duy nhất: tem nguồn và trạng thái luôn có icon và chữ đi kèm.

## Chữ

- **Be Vietnam Pro** (400/500/600/700) cho mọi chữ giao diện. Font thiết kế cho tiếng Việt, dấu cân đối; tự đóng gói qua `@fontsource/be-vietnam-pro`, không gọi Google Fonts.
- **JetBrains Mono** chỉ cho code và dòng thông số (model · token); tắt ký tự ghép (ligature) để `==`, `<=` hiện đúng từng ký tự.
- Cỡ chữ:
  - tiêu đề trang 28px (600, chữ khít nhẹ);
  - chữ câu hỏi và câu trả lời 15px, giãn dòng 1.75;
  - chữ giao diện 14px;
  - nhãn phụ 12px;
  - thông số 11px dạng mono.

## Bố cục và khoảng cách

- Thanh bên 272px (ẩn dưới 768px, mở bằng nút menu dạng ngăn kéo).
- Cột tin nhắn tối đa 768px, căn giữa. Trang Tài liệu tối đa 896px.
- Khoảng cách theo bội số 4px:
  - mỗi tin nhắn cách nhau 16px trên, 16px dưới;
  - các khối trong trang cách nhau 40px;
  - lề trang 16px trên điện thoại, 24–32px trên màn hình rộng.
- Ô nhập dính đáy khung chat, có dải mờ dần phía trên để chữ cuộn bên dưới không bị cắt cứng.

## Viền, bo góc, bóng

- Viền 1px, rất nhạt, chỉ ở ô nhập, bảng và vùng tải tệp (nét đứt).
- Thẻ nhỏ không có viền, chỉ dùng nền xám nhạt: câu hỏi mẫu, tên tệp, liên kết, nút chế độ, khung lỗi.
- Bo góc:
  - 6–8px cho nút và thẻ nhỏ;
  - 12px cho khung lớn;
  - 16px cho ô nhập và bong bóng câu hỏi.
- Bóng: chỉ ô nhập có bóng mờ rất nhẹ; khi nhập, bóng đậm hơn một chút (xám trung tính).

## Quy tắc trải nghiệm

- Chữ câu trả lời chạy dần. Trong lúc chờ chữ đầu tiên, hiện câu trạng thái của lõi ("Đang tìm trong tài liệu...").
- Enter gửi, Shift+Enter xuống dòng. Khi đang trả lời, nút Gửi đổi thành Dừng.
- Tạo lại và Thử lại chỉ có ở câu trả lời cuối, vì api luôn trả lời lại câu hỏi cuối.
- Lỗi luôn hiện đúng câu thông báo từ lõi hoặc api, kèm nút Thử lại; không âm thầm bỏ qua (rules.md 3.2).
- Liên kết mở tab mới với `rel="noopener noreferrer"`. Search Suggestions của Google hiện nguyên văn trong iframe sandbox.
- Mọi nút chỉ có icon đều có tên cho trình đọc màn hình, focus hiện rõ (viền đen 2px), và tôn trọng tùy chọn giảm chuyển động (`prefers-reduced-motion`).

## Không làm

Không dùng:
- màu tối, chữ chuyển sắc (gradient);
- emoji làm icon (dùng lucide);
- hiệu ứng kính mờ;
- bóng đổ cứng;
- viền màu dày bên trái;
- nhãn nhỏ đặt trên tiêu đề.

## Cập nhật 16/12/2026 (chủ dự án yêu cầu)

- Màu hệ thống đen trên trắng, thang xám trung tính (độ đậm màu 0) thay cho teal. Chỉ màu mang nghĩa còn sắc độ: chàm = Web, hổ phách = không có / hỏi lại, đỏ = lỗi.
- Thanh bên thu gọn được bằng nút ở góc phải hàng logo; khi thu gọn hiện thanh trên có nút mở lại và nút Cuộc trò chuyện mới. Trạng thái lưu trong localStorage.
- Tên model hiện đúng tên chính thức của Google (displayName), đặt trong `core/config.toml`.
- Rãnh công tắc khi tắt `--switch-off` (≥ 3:1). Nút chỉ có icon dùng `title` thay Tooltip (Tooltip tự mở khi nhận focus).

## Nhiều kho tài liệu (16/12/2026)

- Trang Tài liệu: có từ hai kho thì hiện ô **Kho** (Select của shadcn, rộng `sm:w-64`) cạnh ô Chủ đề, trước vùng thả tệp. Một kho thì không hiện gì thêm.
- Tên kho hiện thành dòng phụ `text-xs text-muted-foreground` dưới tên tệp, không thành cột riêng: thêm cột làm bảng tràn (813 px trong khung 676 px khi thanh bên mở, màn 1024 px), và điện thoại vẫn thấy kho.

## Quản lý kho trên giao diện (16/12/2026)

- Mục **Kho tài liệu** đứng đầu trang Tài liệu (trước Tải tài liệu lên), vì phải có kho mới nạp được tệp. Danh sách kho là `ul` viền mảnh `rounded-xl border bg-card`, mỗi dòng: tên kho (đậm, cắt `truncate`), dòng phụ số tài liệu; bên phải nhãn "Dùng khi trả lời" (ẩn trên điện thoại, công tắc vẫn có `aria-label`), công tắc, nút `…` (Đổi tên, Xóa kho).
- Kho đang tắt: dòng phụ ghi "đang tắt, chế độ Tài liệu không tìm trong kho này" (không chỉ dựa vào màu công tắc).
- Tạo kho: ô nhập + nút **Tạo kho** dưới danh sách; chưa có kho thì khối rỗng `bg-muted/50` hướng dẫn và ô nhập tự nhận con trỏ, vùng tải tệp ẩn đi.
- Xóa kho dùng AlertDialog nêu số tài liệu sẽ mất và gợi ý tắt thay vì xóa (theo ui-ux-pro-max: xác nhận trước thao tác không hoàn tác được; báo thành công bằng toast).
- Đổi tên tại chỗ như đổi tên hội thoại. Menu của Radix đóng thì trả con trỏ về nút `…`; ở đây nút còn nên phải chặn (`onCloseAutoFocus`) và tự đặt con trỏ vào ô nhập.

## Đăng nhập và quản trị (17/12/2026)

Chọn theo ui-ux-pro-max (form: nhãn luôn hiện, lỗi ngay dưới ô, tập trung vào ô sai đầu tiên; xác thực: cho dán, cho trình quản lý mật khẩu điền, nút hiện/ẩn mật khẩu) và rà bằng impeccable (bộ dò không báo lỗi; tương phản đo thật đều trên 4,5:1).

- **Khách:** màn hình chào ở giữa trang (tiêu đề, một đoạn giới thiệu, nút Đăng nhập đen + Đăng ký viền); thanh bên chỉ có tên ứng dụng và khối Đăng nhập/Đăng ký ở cuối. Không có nút Cuộc trò chuyện mới.
- **Hộp thoại Đăng nhập/Đăng ký:** một `Dialog` (shadcn), rộng `sm:max-w-md`, chuyển qua lại bằng liên kết gạch chân ở cuối. Ô mật khẩu có bộ đếm `x/15` bên phải dòng gợi ý. Lỗi từng ô: chữ `text-xs text-destructive` có biểu tượng, ô viền đỏ, `aria-invalid` + `aria-describedby`. Lỗi chung (sai mật khẩu, bị khóa): khung `bg-danger-soft` ở đầu form, `role="alert"`, nhận con trỏ.
- **Bắt buộc đổi mật khẩu** (mật khẩu tạm): chỉ dựng hộp thoại trên nền trắng, không dựng thanh bên và trang (api từ chối mọi route khác); không đóng được, có nút Đăng xuất.
- **Khối tài khoản** cuối thanh bên: chữ cái đầu trong vòng tròn `bg-sidebar-primary text-sidebar-primary-foreground`, tên, dòng phụ "cửa hàng · vai trò". Menu: `@tên`, số câu đã hỏi trong 24 giờ, Quản trị hệ thống (admin), chọn workspace (admin chính, menu con dạng radio), Đổi mật khẩu, Đăng xuất.
- **Trang Quản trị** (`/quan-tri`): Tabs của shadcn, mục đang mở lưu ở `?muc=`. Màn hình hẹp: lưới 2 cột để thấy mọi tab (cuộn ngang làm tab đang chọn bị che). Danh sách dùng chung kiểu `ul.divide-y rounded-xl border bg-card`; mỗi dòng: vòng tròn chữ cái `bg-muted`, tên đậm, `@tên đăng nhập`, nhãn trạng thái (`bg-src-warn-soft text-src-warn` cho Chờ đổi mật khẩu, `bg-danger-soft text-destructive` cho Đã khóa), dòng phụ vai trò · cửa hàng · lần đăng nhập cuối; nút `…` chỉ có thao tác người đó được phép (giống `can_manage` ở api).
- **Thao tác không hoàn tác** (xóa tài khoản, xóa cửa hàng, đưa ra khỏi cửa hàng, thu quyền admin): AlertDialog nêu rõ hậu quả. Xóa cửa hàng phải gõ đúng tên mới bật nút.
- **Mật khẩu tạm** khi tạo tài khoản: ô chữ đơn cách sinh sẵn (4 từ + 4 số), nút tạo lại và sao chép.

## Khách dùng thử (18/12/2026)

Theo ui-ux-pro-max (trạng thái trống phải có lời hướng dẫn và việc làm được ngay; thông tin chỉ đọc nói bằng chữ, không chỉ bằng màu). Giữ nguyên màu, chữ, khoảng cách ở trên.

- **Vào trang:** chưa đăng nhập thì hiện vòng xoay như lúc tải, tạo khách xong mới dựng giao diện (không chớp màn hình chào). Không tạo được khách thì màn hình chào cũ kèm một dòng `text-src-warn` nêu lý do.
- **Khối tài khoản của khách:** vòng tròn viền (`border-sidebar-border`) với biểu tượng người thay chữ cái đầu, "Khách dùng thử", dòng phụ số câu đã hỏi, một câu nhỏ về việc tự xóa, nút Đăng nhập viền. Không có menu.
- **Màn hình trống:** lời giới thiệu riêng cho khách; câu gợi ý lấy từ `sample_questions` của `/me`, cùng kiểu ô `bg-muted/70` như trước.
- **Trang Tài liệu:** tiêu đề "Tài liệu của bạn"; đoạn giới thiệu nêu giới hạn và thời gian tự xóa; dòng gợi ý vùng tải lên dùng MB của khách. Mục **Tài liệu mẫu** cuối trang, nhãn chữ "Chỉ đọc" (`bg-muted`), lưới 2 cột thẻ viền `rounded-xl` (1 cột trên điện thoại), mỗi thẻ tên kho và danh sách tệp với biểu tượng tệp; thẻ có `min-w-0` để tên tệp dài bị cắt thay vì làm tràn ngang.
- **Trang Quản trị, mục Cửa hàng:** nhãn "Kho mẫu cho khách" (`bg-muted`) cạnh tên; menu `…` có mục bật/tắt kho mẫu.

