//! Nạp cấu hình cho lõi.
//!
//! Việc của file này:
//! - đọc `config.toml` (cổng, model, mức suy luận, bật/tắt tìm web, từ khóa cấm);
//! - đọc khóa bí mật từ biến môi trường (GEMINI_API_KEY, FILE_SEARCH_STORE);
//! - đọc nội dung các file trong `prompts/` và thay `{assistant_name}`.
//!
//! Mọi phần khác của lõi lấy cấu hình qua đây, không tự đọc file.
