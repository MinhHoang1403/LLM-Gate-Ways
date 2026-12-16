//! Điểm khởi động lõi Rust.
//!
//! Việc của file này: đọc cấu hình (`config.toml`, biến môi trường), khai báo route HTTP
//! rồi khởi động máy chủ axum. Lõi chỉ nhận yêu cầu từ khối api trong mạng nội bộ Docker,
//! không mở ra Internet.
//! Route (docs/ke-hoach-llm-gateway.md mục 7.3):
//!   POST /answer   trả lời một tin nhắn, trả về SSE
//!   GET  /models   danh sách model và mức suy luận cho phép
//!   GET  /healthz  kiểm tra còn sống

mod answer; // Luồng trả lời: kiểm tra đầu vào, docs → web/none, chat tự do
mod api_types; // Kiểu dữ liệu JSON và sự kiện SSE trao đổi với khối api
mod config; // Nạp config.toml, biến môi trường và các file prompt
mod gemini; // Gọi Gemini Interactions API
mod provider; // Trait chung cho mọi nhà cung cấp LLM

fn main() {
    // Chưa triển khai: khởi động máy chủ axum (bước 1 trong kế hoạch).
}
