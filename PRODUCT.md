# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Chủ dự án tự dùng để thử và demo ý tưởng cho người khác xem, trên chính máy của mình (trang chỉ mở ở `127.0.0.1:8080`). Người xem demo cần thấy rõ câu trả lời lấy từ đâu (tài liệu, web, hay chat tự do), model nào, mức suy luận nào, tốn bao nhiêu token.

Có đăng nhập và nhiều cửa hàng (workspace), thiết kế ở `docs/ke-hoach-dang-nhap-phan-quyen.md`:

- **Admin chính** (một người, tạo bằng lệnh): quản lý mọi cửa hàng, tài khoản, kho chưa gán.
- **Admin cửa hàng:** tạo và quản lý tài khoản nhân viên của cửa hàng mình.
- **Nhân viên:** hỏi tài liệu của cửa hàng mình (cửa hàng khác không thấy).
- **Tài khoản thường** (tự đăng ký): chỉ Chat tự do, 30 câu mỗi 24 giờ.
- **Khách** (chưa đăng nhập): chỉ thấy màn hình chào và nút Đăng nhập, Đăng ký.

## Product Purpose

LLM Gateway là trang chat giống ChatGPT/Claude/Gemini, chuyển câu hỏi sang Gemini qua API key. Hai chế độ:

- **Tài liệu:** Gemini tìm trong tài liệu lưu trên File Search store của Google, trả lời kèm nguồn; không có thì tìm web (nếu bật) hoặc báo "không có thông tin", không bịa.
- **Chat tự do:** chat thẳng với Gemini, có thể bật tìm web.

Thành công: demo được đủ 13 kịch bản trong `docs/ke-hoach-llm-gateway.md` mục 11.

## Positioning

Một lớp trung gian mỏng: lõi Rust quyết định tài liệu → web → không có, và luôn hiện nguồn. Không có trích dẫn file thì không coi là câu trả lời từ tài liệu.

## Operating Context

- Chạy bằng Docker Compose trên máy Windows của chủ dự án, mở trong trình duyệt máy tính; có thể nhúng bằng `<iframe>`.
- Tài liệu mẫu giả lập: shop thời trang "Thời Trang Mây" (`tai-lieu-shop/`, dùng cho bộ đo độ chính xác) và cửa hàng điện máy "Điện Máy Ánh Sao" (`tai-lieu-dien-may/`, đang là kho mẫu cho khách dùng thử).
- Gói miễn phí của Gemini: Tìm web và model Pro hiện trả lỗi 429; giao diện phải báo lỗi rõ ràng, không ẩn tính năng.

## Capabilities and Constraints

- Chọn model và mức suy luận (danh sách lấy từ `GET /api/models`), chọn chế độ, công tắc Tìm web; mọi tính năng bật sẵn.
- Stream chữ ở chế độ chat; chế độ tài liệu chờ trọn câu (2–5 giây, hiện trạng thái "Đang tìm trong tài liệu...").
- Dừng, tạo lại, sao chép; hội thoại lưu Postgres, dùng chung một danh sách.
- Trang Tài liệu: tải lên, danh sách có trạng thái, xóa.
- Search Suggestions của Google phải hiển thị nguyên văn khi có kết quả tìm web.
- Giao diện tiếng Việt.

## Brand Commitments

- Tên hiển thị: **LLM Gateway**. Tên trợ lý trong câu trả lời lấy từ `core/config.toml` ("Trợ lý Demo").
- Không có logo hay màu bắt buộc; hướng hình ảnh giao cho thiết kế.
- Dòng nhắc cố định: "AI có thể sai. Hãy kiểm tra thông tin quan trọng. Nội dung được xử lý bởi Google Gemini."

## Evidence on Hand

- Tài liệu mẫu giả lập trong `tai-lieu-shop/`, `tai-lieu-dien-may/`. Không có khách hàng, đánh giá, số liệu thật; không được bịa.

## Product Principles

1. Nguồn luôn hiện rõ: người xem phải biết câu trả lời từ tài liệu, web hay model.
2. Không bịa: "không có thông tin" là kết quả hợp lệ, hiển thị đàng hoàng.
3. Lỗi nói thật: báo đúng nguyên nhân (ví dụ hết hạn mức) và cách xử lý.
4. Ít bước: đăng ký xong là vào luôn; nhân viên được admin tạo tài khoản, đổi mật khẩu một lần rồi dùng.
5. Dữ liệu cửa hàng nào ở cửa hàng đó: giao diện không gợi ý hay để lộ dữ liệu của cửa hàng khác.

## Accessibility & Inclusion

Mức WCAG 2.2 AA cho tương phản chữ, điều khiển bằng bàn phím, focus nhìn thấy được, tôn trọng `prefers-reduced-motion`.
