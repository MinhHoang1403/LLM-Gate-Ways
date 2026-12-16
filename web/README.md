# Khối web: trang chat React

Trang chat giống ChatGPT, Claude, Gemini (docs/ke-hoach-llm-gateway.md mục 9).

Mã nguồn được tạo ở bước 3 của kế hoạch bằng công cụ chính thức của Vite (không tạo tay):

```powershell
npm create vite@latest . -- --template react-ts
```

rồi thêm Tailwind CSS, shadcn/ui, assistant-ui theo hướng dẫn gốc của từng thư viện.

Cấu trúc dự kiến trong `src/`:

| Thư mục | Nội dung |
|---|---|
| `components/chat/` | Khung hội thoại, tin nhắn, ô nhập, ô chọn model và mức suy luận, thẻ nguồn |
| `components/sidebar/` | Danh sách hội thoại, nút cuộc trò chuyện mới |
| `pages/` | Trang đăng nhập, trang chat, trang tài liệu |
| `lib/api.ts` | Hàm gọi khối api, đọc SSE |
