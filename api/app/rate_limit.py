"""Đếm số lần trong một khoảng thời gian theo khóa (địa chỉ IP), trong bộ nhớ.

Việc của file này: chặn dò mật khẩu và đăng ký hàng loạt từ một IP
(docs/ke-hoach-dang-nhap-phan-quyen.md mục 4). Khóa tạm theo TÀI KHOẢN thì lưu trong bảng users
(OWASP Authentication Cheat Sheet: đếm theo tài khoản); bộ đếm theo IP ở đây là lớp thêm.

Lưu trong bộ nhớ của một tiến trình uvicorn (api chạy một tiến trình): khởi động lại thì đếm lại.
Đủ cho máy chủ một tiến trình; chạy nhiều tiến trình thì phải chuyển sang Postgres.
"""

import time
from collections import defaultdict, deque


class SlidingWindow:
    def __init__(self, limit: int, seconds: int) -> None:
        self.limit = limit
        self.seconds = seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and hits[0] <= now - self.seconds:
            hits.popleft()
        return hits

    def blocked(self, key: str) -> bool:
        """Đã chạm giới hạn chưa (không tính thêm lần này)."""
        return len(self._prune(key, time.monotonic())) >= self.limit

    def hit(self, key: str) -> None:
        self._prune(key, time.monotonic()).append(time.monotonic())

    def reset(self) -> None:
        self._hits.clear()
