"""Route hội thoại và tin nhắn.

GET    /api/conversations                     danh sách hội thoại (thanh bên trái)
POST   /api/conversations                     tạo hội thoại mới
PATCH  /api/conversations/{id}                đổi tên
DELETE /api/conversations/{id}                xóa
GET    /api/conversations/{id}/messages       tin nhắn của một hội thoại
POST   /api/conversations/{id}/messages       gửi tin nhắn, nhận câu trả lời dạng SSE

Gửi tin nhắn: lưu câu hỏi → lấy lịch sử → gọi lõi Rust qua services/core_client.py
→ chuyển tiếp từng sự kiện SSE về trình duyệt → lưu câu trả lời, nguồn, token.

Chưa triển khai.
"""
