//! Điểm khởi động gateway.
//!
//! Việc của file này: đọc cấu hình (`config.toml`, `.env`), khai báo các route HTTP,
//! gắn CORS và xác thực, rồi khởi động máy chủ web.
//! Các route theo ke-hoach-llm-gateway.md mục 8.4:
//!   GET  /api/config, POST /api/chat, POST /api/conversations/{id}/reset,
//!   GET  /widget.js, GET /healthz

mod api_types; // Kiểu dữ liệu JSON trao đổi với website
mod chat; // Luồng xử lý một câu hỏi: docs → web/none, chat tự do
mod config; // Nạp config.toml, .env và các file prompt
mod gemini; // Gọi Gemini Interactions API
mod history; // Lịch sử hội thoại trong RAM
mod provider; // Trait chung cho mọi nhà cung cấp LLM

fn main() {
    // Chưa triển khai: khởi động máy chủ axum (giờ 3 trong kế hoạch).
}
