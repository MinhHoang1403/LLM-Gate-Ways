---
version: 1
slug: "web-src-app-tsx"
primary_target: "web/src/App.tsx"
related_targets: ["web/src/pages/DocumentsPage.tsx"]
---

# Surface: LLM Gateway web app (chat + Tài liệu)

Mode: Operate. Audience: chủ dự án tự test và demo trên laptop (127.0.0.1). Job: hỏi theo Tài liệu hoặc Chat tự do, đổi model/mức suy luận, thấy rõ nguồn; quản lý tài liệu trên store.
Constraints: giao diện tiếng Việt; Search Suggestions của Google hiển thị nguyên văn; lỗi 429 (Tìm web, Pro ở gói miễn phí) phải báo rõ; WCAG AA.

## Direction contract

THESIS: Một app chat quen thuộc kiểu ChatGPT, nhưng mỗi câu trả lời mang "dấu nguồn" rõ như tem: tài liệu, web, model, không có. Từ chối kiểu màn xám một màu nhấn và nguồn giấu trong chữ nhỏ.

OWN-WORLD: Chỉ giao diện sáng, nền trắng (chủ dự án yêu cầu 16/12/2026: không dùng màu tối); thanh bên trắng ngà, ngăn bằng viền 1px rất nhạt; teal là màu hành động và màu nguồn Tài liệu, chàm (indigo) là màu nguồn Web, hổ phách là "không có / hỏi lại", đỏ cho lỗi. Be Vietnam Pro cho mọi chữ giao diện, JetBrains Mono chỉ cho code và số token. Bo góc 8–16px; viền 1px rất nhạt chỉ ở ô nhập, bảng, vùng tải tệp; thẻ nhỏ dùng nền xám nhạt thay viền; ô nhập có bóng mờ rất nhẹ.

STORY: Người xem hiểu ngay đây là chat với Gemini; hỏi một câu, thấy câu trả lời kèm tem nguồn và tệp trích dẫn; đổi model, thấy dòng thông số đổi theo.

FIRST VIEWPORT: Trái: thanh bên sáng 272px (tên LLM Gateway, nút Cuộc trò chuyện mới, mục Tài liệu, danh sách hội thoại). Giữa: luồng tin nhắn cột 768px; khi trống thì lời chào và 4 câu hỏi mẫu. Dưới: ô nhập nổi, hàng điều khiển: chế độ (Tài liệu/Chat tự do, dạng phân đoạn), model, mức suy luận, công tắc Tìm web, nút Gửi/Dừng.

FORM: Pinned by user (tối giản, nền trắng, Be Vietnam Pro, teal, viền mảnh), Operate shell chuẩn: side rail + thread + composer. Chữ ký: tem nguồn màu ở đầu mỗi câu trả lời và thẻ trích dẫn dưới câu trả lời. seed: none (unavailable)

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
