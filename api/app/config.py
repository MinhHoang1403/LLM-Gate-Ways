"""Cấu hình của khối api.

Việc của file này: đọc biến môi trường (DATABASE_URL, CORE_URL, GEMINI_API_KEY,
FILE_SEARCH_STORE, HISTORY_TURNS) bằng pydantic-settings.
Mọi phần khác lấy cấu hình qua đây, không tự đọc os.environ.
Docker Compose truyền các biến này từ file .env ở thư mục gốc (xem compose.yaml).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Chuỗi kết nối PostgreSQL dạng postgresql+asyncpg://user:pass@db:5432/tên
    database_url: str
    # Địa chỉ lõi Rust trong mạng nội bộ Docker
    core_url: str = "http://core:8080"
    # Dùng cho google-genai khi tải/xóa tài liệu trên File Search
    gemini_api_key: str = ""
    # Tên store dạng fileSearchStores/...
    file_search_store: str = ""
    # Số lượt hỏi–đáp gần nhất gửi kèm mỗi tin nhắn
    history_turns: int = 6


@lru_cache
def get_settings() -> Settings:
    """Đọc cấu hình một lần, dùng lại cho mọi request."""
    return Settings()
