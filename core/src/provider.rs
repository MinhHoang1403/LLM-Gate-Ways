//! Trait chung cho mọi nhà cung cấp LLM (provider).
//!
//! Việc của file này: định nghĩa `ChatProvider` với hai cách gọi
//! - `complete`: chờ trọn câu trả lời kèm trích dẫn (dùng cho chế độ docs và tìm web);
//! - `stream`: nhận câu trả lời từng đoạn (dùng cho chat tự do);
//!
//! File này cũng định nghĩa các kiểu `ChatRequest`, `ChatResult`, `ChatEvent`, `Usage`.
//! Thêm OpenAI hay Claude về sau = viết thêm một struct cài trait này. Theo docs/ke-hoach-llm-gateway.md mục 7.5.
