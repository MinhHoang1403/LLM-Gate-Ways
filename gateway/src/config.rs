//! Nạp cấu hình.
//!
//! Việc của file này:
//! - đọc `config.toml` (cổng, website được phép, model, mức suy luận, bật/tắt tính năng);
//! - đọc khóa bí mật từ `.env` (GEMINI_API_KEY, SERVER_KEY, FILE_SEARCH_STORE);
//! - đọc nội dung các file trong `prompts/` và thay `{shop_name}` bằng tên shop.
//! Mọi phần khác của gateway lấy cấu hình qua đây, không tự đọc file.
