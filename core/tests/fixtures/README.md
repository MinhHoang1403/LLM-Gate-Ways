# Dữ liệu mẫu cho test

Response và stream SSE lưu nguyên văn từ lời gọi Gemini thật (bước 0 trong kế hoạch).
Test của `gemini.rs` đọc các file này thay vì gọi API thật, nên chạy nhanh, không tốn tiền và không cần mạng.

| File | Nội dung |
|---|---|
| `docs.json` | Response chế độ docs, hỏi tiếp lượt 2 (có `file_citation`) |
| `docs-not-found.json` | Response khi tài liệu không có thông tin (`[[KHONG_CO]]`, không trích dẫn) |
| `docs-stream.txt` | Stream SSE chế độ docs: trích dẫn đến ở sự kiện `text_annotation_delta` sau cùng |
| `chat-stream.txt` | Stream SSE chế độ chat tự do |
| `chat-stream-error.txt` | Stream SSE bị Gemini cắt giữa chừng bằng sự kiện `error` (503 quá tải) |
| `web-quota-error.json` | Lỗi 429 khi dùng `google_search` ở gói miễn phí (cùng model, tắt tìm web thì chạy; kiểm lại 16/12/2026) |
| `model-quota-error.json` | Lỗi 429 của model có hạn mức 0 ở gói miễn phí (3.1 Pro Preview), lấy từ log core 16/12/2026 |
| `overloaded-error.json` | Lỗi 503 khi model quá tải (3.8 Flash), lấy từ log core 16/12/2026 |

Chưa có `web.json` (response tìm web thật) vì gói miễn phí của key hiện tại trả 429 cho Google Search.
Dạng response tìm web lấy theo ví dụ trong tài liệu Google: https://aistudio.google.com/docs/google-search
