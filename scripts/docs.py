"""Quản lý tài liệu trong File Search store của Gemini.

Việc của file này (ke-hoach-llm-gateway.md mục 7):
    python docs.py create <tên>              tạo store, in ra tên store để dán vào gateway/.env
    python docs.py upload <file> [--topic X] nạp một file, gắn metadata chủ đề
    python docs.py upload-all <thư mục>      nạp cả thư mục
    python docs.py list                      liệt kê tài liệu trong store
    python docs.py delete <document_name>    xóa một tài liệu

Đọc GEMINI_API_KEY và FILE_SEARCH_STORE từ gateway/.env.
Dùng thư viện chính thức google-genai: https://aistudio.google.com/docs/file-search

Chưa triển khai.
"""
