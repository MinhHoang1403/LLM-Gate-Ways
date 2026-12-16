//! Lịch sử hội thoại trong RAM.
//!
//! Việc của file này: giữ các lượt (câu hỏi, câu trả lời) theo `conversation_id`,
//! lấy N lượt gần nhất để gửi kèm câu hỏi mới, xóa hội thoại khi người dùng bấm
//! "Cuộc trò chuyện mới" và tự dọn hội thoại không hoạt động quá 2 giờ.
//! Dữ liệu mất khi tắt gateway (đủ cho MVP; lưu cơ sở dữ liệu để sau).
