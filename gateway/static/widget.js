/*
 * Widget chat nhúng vào website bằng một dòng:
 *   <script src="https://<địa-chỉ-gateway>/widget.js" defer></script>
 *
 * Việc của file này (ke-hoach-llm-gateway.md mục 9):
 * - tự lấy địa chỉ gateway từ chính thẻ script;
 * - vẽ bong bóng chat và khung chat trong Shadow DOM (không đụng CSS của website);
 * - cho chọn chế độ, model, mức suy luận, bật/tắt tìm web;
 * - gửi câu hỏi tới POST /api/chat, đọc câu trả lời dạng SSE, hiển thị chữ và nguồn.
 *
 * Chưa triển khai.
 */
