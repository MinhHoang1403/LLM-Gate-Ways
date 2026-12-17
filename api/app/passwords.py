"""Băm, kiểm tra mật khẩu và quy tắc đặt mật khẩu.

Việc của file này:
- băm bằng Argon2id qua pwdlib (`PasswordHash.recommended()`, mặc định m=64 MiB, t=3, p=4,
  cao hơn mức tối thiểu của OWASP Password Storage Cheat Sheet là m=19 MiB, t=2, p=1);
- `verify_or_dummy`: tài khoản không tồn tại vẫn chạy so sánh với một mã băm giả, để thời gian
  trả lời như nhau, không dò được tên đăng nhập nào có thật (hướng dẫn bảo mật của FastAPI);
- `password_problem`: quy tắc theo NIST SP 800-63B-4: tối thiểu 15 ký tự (mỗi ký tự Unicode tính
  là một, chuẩn hóa NFC), không bắt chữ hoa/số/ký tự đặc biệt, so cả mật khẩu với danh sách chặn
  gồm tên dịch vụ, tên đăng nhập và các biến thể ("The entire password SHALL be subject to
  comparison, not substrings").

Nguồn:
- https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
- https://frankie567.github.io/pwdlib/
- https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- https://pages.nist.gov/800-63-4/sp800-63b.html
"""

import unicodedata

from pwdlib import PasswordHash

from app.config import get_settings

_hasher = PasswordHash.recommended()
_DUMMY_HASH = _hasher.hash("mat khau gia de can thoi gian")

# Tên dịch vụ và biến thể (danh sách chặn theo ngữ cảnh của NIST)
_SERVICE_WORDS = {"llmgateway", "llm gateway", "llm-gateway", "llm_gateway"}
# Dãy liền nhau trên bàn phím và chữ số: mật khẩu chỉ là một đoạn của các dãy này thì bị chặn
_SEQUENCES = (
    "01234567890123456789",
    "98765432109876543210",
    "qwertyuiopasdfghjklzxcvbnm",
    "abcdefghijklmnopqrstuvwxyz",
)


def normalize(password: str) -> str:
    """Chuẩn hóa NFC để cùng một chữ có dấu gõ bằng hai cách vẫn ra một mật khẩu (NIST)."""
    return unicodedata.normalize("NFC", password)


def hash_password(password: str) -> str:
    return _hasher.hash(normalize(password))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(normalize(password), password_hash)
    except Exception:
        return False


def verify_or_dummy(password: str, password_hash: str | None) -> bool:
    """So mật khẩu; không có tài khoản thì vẫn so với mã băm giả rồi trả False."""
    if password_hash is None:
        verify_password(password, _DUMMY_HASH)
        return False
    return verify_password(password, password_hash)


def _blocked(candidate: str, username: str, display_name: str) -> bool:
    """So cả mật khẩu (không xét từng phần) với các từ theo ngữ cảnh và dãy dễ đoán."""
    lowered = candidate.casefold()
    compact = "".join(lowered.split())
    context = {username.casefold(), display_name.casefold(), *_SERVICE_WORDS}
    context |= {"".join(w.split()) for w in context}
    if lowered in context or compact in context:
        return True
    # Chỉ lặp một ký tự (aaaaaaaaaaaaaaa) hoặc lặp lại đúng tên đăng nhập
    if len(set(compact)) <= 1:
        return True
    if username and compact == username.casefold() * (len(compact) // max(len(username), 1)):
        return True
    return any(compact in seq for seq in _SEQUENCES)


def password_problem(password: str, username: str = "", display_name: str = "") -> str | None:
    """Câu báo lỗi nếu mật khẩu không đạt, None nếu đạt."""
    settings = get_settings()
    value = normalize(password)
    if len(value) < settings.password_min_length:
        return (
            f"Mật khẩu cần ít nhất {settings.password_min_length} ký tự. "
            "Nên dùng một cụm từ dễ nhớ, ví dụ: áo thun mây xanh 2026."
        )
    if len(value) > settings.password_max_length:
        return f"Mật khẩu dài tối đa {settings.password_max_length} ký tự."
    if _blocked(value, username, display_name):
        return "Mật khẩu quá dễ đoán (trùng tên, tên hệ thống hoặc dãy ký tự liền nhau)."
    return None
