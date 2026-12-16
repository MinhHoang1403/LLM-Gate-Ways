//! Luồng xử lý một câu hỏi.
//!
//! Việc của file này (sơ đồ ở ke-hoach-llm-gateway.md mục 8.6):
//! 1. kiểm tra độ dài, model, mức suy luận, chế độ, từ khóa cấm;
//! 2. chế độ docs: hỏi Gemini kèm File Search; nếu không có trích dẫn file
//!    hoặc có chuỗi [[KHONG_CO]] thì chuyển sang tìm web hoặc trả lời xin lỗi;
//! 3. chế độ chat: chuyển thẳng sang Gemini, trả lời từng đoạn;
//! 4. lưu lượt hỏi–đáp vào lịch sử.
