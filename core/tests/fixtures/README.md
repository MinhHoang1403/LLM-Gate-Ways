# Dữ liệu mẫu cho test

Response và stream SSE lưu nguyên văn từ lời gọi Gemini thật (bước 0 trong kế hoạch).
Test của `gemini.rs` đọc các file này thay vì gọi API thật, nên chạy nhanh, không tốn tiền và không cần mạng.

| File | Nội dung |
|---|---|
| `docs.json` | Response chế độ docs (có `file_citation`) |
| `docs-not-found.json` | Response khi tài liệu không có thông tin |
| `web.json` | Response tìm web (có `url_citation`, `search_suggestions`) |
| `chat-stream.txt` | Stream SSE chế độ chat tự do |
