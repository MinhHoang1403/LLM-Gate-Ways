"""Cấu hình của khối api.

Việc của file này: đọc biến môi trường bằng pydantic-settings (DATABASE_URL, OWNER_DATABASE_URL,
CORE_URL, GEMINI_API_KEY, HISTORY_TURNS, các giới hạn đăng nhập và số câu mỗi ngày).
Mọi phần khác lấy cấu hình qua đây, không tự đọc os.environ.
Docker Compose truyền các biến này từ file .env ở thư mục gốc (xem compose.yaml).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Kết nối PostgreSQL của api khi phục vụ người dùng: tài khoản `llm_app`, không phải superuser,
    # để RLS (lọc dòng theo workspace ngay trong Postgres) có tác dụng.
    database_url: str
    # Kết nối bằng tài khoản chủ bảng: migration, lệnh app.cli, đồng bộ với Google lúc khởi động,
    # tác vụ nền nạp tài liệu. Trống thì dùng database_url (khi test bằng SQLite).
    owner_database_url: str = ""
    # Mật khẩu tài khoản Postgres `llm_app` (lệnh `python -m app.cli chuan-bi-db` tạo/cập nhật)
    app_db_password: str = ""
    # Địa chỉ lõi Rust trong mạng nội bộ Docker
    core_url: str = "http://core:8080"
    # Dùng cho google-genai khi tạo/xóa kho, tải/xóa tài liệu trên File Search
    gemini_api_key: str = ""
    # Số lượt hỏi–đáp gần nhất gửi kèm mỗi tin nhắn
    history_turns: int = 6

    # --- Đăng nhập (docs/ke-hoach-dang-nhap-phan-quyen.md mục 4) ---
    # Cho phép tự đăng ký; tắt khi không muốn người lạ tạo tài khoản
    allow_registration: bool = True
    # NIST SP 800-63B-4: mật khẩu dùng một mình tối thiểu 15 ký tự, tối đa nên cho ít nhất 64
    password_min_length: int = 15
    password_max_length: int = 128
    # Bật khi chạy sau HTTPS (lúc đưa lên máy chủ): cookie chỉ gửi qua HTTPS, tên có tiền tố __Host-
    cookie_secure: bool = False
    # Phiên không "Ghi nhớ": tối đa 12 giờ. Có "Ghi nhớ": 30 ngày (NIST AAL1: "no more than
    # 30 days") và hết hạn nếu 7 ngày không dùng.
    session_hours: int = 12
    remember_days: int = 30
    remember_idle_days: int = 7
    # Sai mật khẩu liên tiếp bao nhiêu lần thì khóa tạm, khóa bao lâu (NIST: tối đa 100 lần)
    login_max_failures: int = 10
    login_lock_minutes: int = 15
    # Giới hạn theo địa chỉ IP mỗi giờ, chống dò mật khẩu và đăng ký hàng loạt
    login_failures_per_ip_hour: int = 30
    registrations_per_ip_hour: int = 5

    # --- Số câu hỏi mỗi ngày (một API key Gemini dùng chung cho mọi cửa hàng) ---
    # 0 = không giới hạn. Admin chính không bị giới hạn.
    daily_messages_user: int = 30
    daily_messages_member: int = 300

    # --- Khách dùng thử (chưa đăng nhập): mỗi khách một cửa hàng riêng, tự xóa khi bỏ lâu ---
    allow_guests: bool = True
    # Số câu mỗi khách trong 24 giờ, và trần chung của mọi khách cộng lại (bảo vệ hạn mức Gemini)
    daily_messages_guest: int = 20
    guest_daily_total: int = 500
    # Mỗi khách: số kho, số tệp, dung lượng mỗi tệp
    guest_max_stores: int = 2
    guest_max_files: int = 5
    guest_max_file_mb: int = 10
    # Tổng dung lượng tệp của mọi khách. Gói miễn phí cho 1 GB kho mỗi dự án, Google tính khoảng
    # gấp 3 tệp gốc (https://aistudio.google.com/docs/file-search, mục giới hạn)
    guest_total_mb: int = 200
    # Xóa khách (cùng kho trên Google, tài liệu, hội thoại) sau ngần này ngày không dùng
    guest_retention_days: int = 3
    # Số khách mới mỗi địa chỉ IP mỗi giờ, chống tạo hàng loạt
    guests_per_ip_hour: int = 10
    # Câu hỏi gợi ý trên màn hình trống của khách (theo kho mẫu), cách nhau bằng dấu |
    guest_sample_questions: str = ""

    @property
    def cookie_name(self) -> str:
        # Tiền tố __Host- buộc cookie có Secure, không Domain, Path=/ (OWASP Session Management);
        # chỉ dùng được khi có HTTPS.
        return "__Host-session" if self.cookie_secure else "session"

    @property
    def owner_url(self) -> str:
        return self.owner_database_url or self.database_url


@lru_cache
def get_settings() -> Settings:
    """Đọc cấu hình một lần, dùng lại cho mọi request."""
    return Settings()
