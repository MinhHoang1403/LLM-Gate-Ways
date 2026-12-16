//! Luồng trả lời một tin nhắn.
//!
//! Việc của file này (sơ đồ ở docs/ke-hoach-llm-gateway.md mục 7.4):
//! 1. kiểm tra độ dài, model, mức suy luận, chế độ, từ khóa cấm;
//! 2. chế độ docs: hỏi Gemini kèm File Search; nếu không có trích dẫn file
//!    hoặc có chuỗi [[KHONG_CO]] thì chuyển sang tìm web hoặc trả lời xin lỗi;
//! 3. chế độ chat: chuyển thẳng sang Gemini, trả lời từng đoạn
//!    (bật tìm web thì chờ trọn câu để lấy được nguồn);
//! 4. phát các sự kiện SSE: status, text, sources, usage, done, error.
//!
//! Lõi không lưu gì: lịch sử hội thoại do khối api gửi kèm trong từng yêu cầu.
