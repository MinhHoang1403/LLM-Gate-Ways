"""Xác thực.

Việc của file này: kiểm tra một trong hai cách
- phiên đăng nhập (cookie ký bằng SESSION_SECRET) sau khi nhập đúng APP_PASSWORD trên giao diện;
- header `Authorization: Bearer <API_KEY>` cho hệ thống khác gọi API.
Không có cách nào hợp lệ thì trả 401.

Chưa triển khai.
"""
