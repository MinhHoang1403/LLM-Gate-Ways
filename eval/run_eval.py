"""Chạy bộ câu hỏi thử để đo độ chính xác.

Việc của file này (ke-hoach-llm-gateway.md mục 4.3):
- đọc eval/questions.csv;
- gọi POST /api/chat?stream=false của gateway như website thật (dùng SERVER_KEY);
- chấm tự động: nguồn trả lời (source), file trích dẫn có đúng file mong đợi không;
- nhờ Gemini so câu trả lời với đáp án mẫu (prompt ở eval/prompts/judge.md);
- ghi eval/results.csv và in tỉ lệ đúng theo từng nhóm.

Chưa triển khai.
"""
