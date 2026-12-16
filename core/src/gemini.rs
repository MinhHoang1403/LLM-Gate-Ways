//! Cài `ChatProvider` cho Gemini qua Interactions API.
//!
//! Việc của file này:
//! - dựng JSON request: model, system_instruction, input (lịch sử), tools, generation_config;
//! - gọi `POST https://generativelanguage.googleapis.com/v1beta/interactions`;
//! - đọc response: chữ, trích dẫn file (`file_citation`), nguồn web (`url_citation`),
//!   `search_suggestions`, số token (`usage`);
//! - đọc stream SSE (`step.delta`, `interaction.completed`) cho chế độ chat tự do.
//!
//! Tên trường theo tài liệu gốc: https://aistudio.google.com/api-reference/interactions-api/create-interaction
//! Trường chưa xác nhận: xem docs/ke-hoach-llm-gateway.md mục 6.6.
