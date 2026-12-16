"""Gọi lõi Rust.

Việc của file này: gửi `POST {CORE_URL}/answer` bằng httpx, đọc stream SSE trả về
và đưa từng sự kiện cho router; người dùng bấm Dừng thì đóng kết nối để lõi ngừng gọi Gemini.
Định dạng theo docs/ke-hoach-llm-gateway.md mục 7.3.

Chưa triển khai.
"""
