"""Cấu hình của khối api.

Việc của file này: đọc biến môi trường (DATABASE_URL, CORE_URL, GEMINI_API_KEY,
FILE_SEARCH_STORES, HISTORY_TURNS) bằng pydantic-settings.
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
    # Các kho tài liệu dạng fileSearchStores/..., cách nhau bằng dấu phẩy.
    # Chế độ Tài liệu tìm trong tất cả; kho đầu tiên là kho mặc định khi nạp tài liệu.
    file_search_stores: str = ""
    # Số lượt hỏi–đáp gần nhất gửi kèm mỗi tin nhắn
    history_turns: int = 6

    @property
    def stores(self) -> list[str]:
        """Danh sách kho đã bỏ khoảng trắng, dòng trống và kho trùng (giữ thứ tự)."""
        names = (s.strip() for s in self.file_search_stores.split(","))
        return list(dict.fromkeys(n for n in names if n))


@lru_cache
def get_settings() -> Settings:
    """Đọc cấu hình một lần, dùng lại cho mọi request."""
    return Settings()
