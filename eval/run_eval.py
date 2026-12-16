"""Chạy bộ câu hỏi thử để đo độ chính xác.

Việc của file này (docs/ke-hoach-llm-gateway.md mục 4.3):
- đọc eval/questions.csv;
- gọi API của khối api như hệ thống khác (header Authorization: Bearer API_KEY):
  tạo hội thoại, gửi tin nhắn, đọc câu trả lời;
- chấm tự động: nguồn trả lời (source), file trích dẫn có đúng file mong đợi không;
- nhờ Gemini so câu trả lời với đáp án mẫu (prompt ở eval/prompts/judge.md);
- ghi eval/results.csv và in tỉ lệ đúng theo từng nhóm.

Chưa triển khai.
"""
