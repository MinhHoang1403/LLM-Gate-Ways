"""Cấu hình của khối api.

Việc của file này: đọc biến môi trường (DATABASE_URL, CORE_URL, GEMINI_API_KEY,
FILE_SEARCH_STORE, APP_PASSWORD, API_KEY, SESSION_SECRET, HISTORY_TURNS) bằng pydantic-settings.
Mọi phần khác lấy cấu hình qua đây, không tự đọc os.environ.

Chưa triển khai.
"""
