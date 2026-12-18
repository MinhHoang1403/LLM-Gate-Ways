"""Các bảng trong PostgreSQL (SQLAlchemy ORM).

Việc của file này: định nghĩa bảng conversations, messages, stores, documents
(docs/ke-hoach-llm-gateway.md mục 8.4) và users, sessions, workspaces, audit_logs
(docs/ke-hoach-dang-nhap-phan-quyen.md), usage_events. Đổi bảng thì tạo migration bằng Alembic
(thư mục alembic/versions/).

Tách dữ liệu giữa các cửa hàng: stores, documents có `workspace_id`; conversations có
`user_id` và `workspace_id` (None = Chat tự do của tài khoản chưa thuộc cửa hàng nào).
Postgres áp RLS trên các bảng này (migration `b6f1c2d9a7e4`).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Postgres dùng jsonb; khi test bằng SQLite dùng JSON thường.
JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    """Không gian làm việc của một cửa hàng: kho, tài liệu, thành viên, hội thoại riêng."""

    __tablename__ = "workspaces"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    # Tạm dừng: thành viên vẫn đăng nhập được nhưng không dùng được dữ liệu của cửa hàng
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Cửa hàng riêng của một khách dùng thử (tự tạo, tự xóa; không hiện ở trang Quản trị)
    is_guest: Mapped[bool] = mapped_column(Boolean, default=False)
    # Kho đang bật của cửa hàng này là kho mẫu: khách hỏi được (chỉ đọc)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(Base):
    """Tài khoản. Vai suy ra từ các cột (xem app/auth.py, `role_of`):
    admin chính (`is_platform_admin`), admin workspace / nhân viên (`workspace_role`),
    tài khoản thường (không thuộc workspace), khách dùng thử (`is_guest`)."""

    __tablename__ = "users"
    # Chỉ có tối đa một admin chính (chỉ mục duy nhất có điều kiện)
    __table_args__ = (
        Index(
            "uq_users_one_platform_admin",
            "is_platform_admin",
            unique=True,
            postgresql_where=text("is_platform_admin"),
            sqlite_where=text("is_platform_admin"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Luôn lưu chữ thường; đăng nhập không phân biệt hoa thường
    username: Mapped[str] = mapped_column(String(32), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    # Argon2id qua pwdlib (app/passwords.py)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL"), index=True
    )
    workspace_role: Mapped[str | None] = mapped_column(String(16))  # admin | member
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Tài khoản do admin tạo hoặc vừa được đặt lại mật khẩu: phải đổi ở lần đăng nhập đầu
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    # Khách dùng thử: tự tạo khi chưa đăng nhập, không có mật khẩu dùng được, không đăng nhập lại
    is_guest: Mapped[bool] = mapped_column(Boolean, default=False)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSession(Base):
    """Phiên đăng nhập. Chỉ lưu SHA-256 của mã phiên (OWASP Session Management)."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Mã chống CSRF, gửi lại qua header X-CSRF-Token ở mọi yêu cầu sửa dữ liệu
    csrf_token: Mapped[str] = mapped_column(String(64))
    remember: Mapped[bool] = mapped_column(Boolean, default=False)
    # Workspace admin chính đang chọn để làm việc (người khác luôn dùng workspace của mình)
    active_workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    """Nhật ký thao tác quản trị. Lưu kèm tên tại thời điểm đó để còn đọc được khi đã xóa."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    actor_name: Mapped[str] = mapped_column(String(100))
    # Không khóa ngoại: nhật ký còn lại sau khi xóa workspace
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    workspace_name: Mapped[str | None] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(50))
    target: Mapped[str | None] = mapped_column(String(300))
    detail: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)


class UsageEvent(Base):
    """Một lần gửi câu hỏi (kể cả Tạo lại), để giới hạn số câu trong 24 giờ.

    Tách khỏi bảng messages vì xóa hội thoại thì xóa luôn tin nhắn, và Tạo lại không lưu câu hỏi
    mới: đếm từ messages thì xóa hội thoại hay bấm Tạo lại là lách được giới hạn.
    """

    __tablename__ = "usage_events"
    __table_args__ = (Index("ix_usage_events_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Hội thoại thuộc một người và một workspace (None = Chat tự do ngoài cửa hàng).
    # user_id None chỉ có ở hội thoại cũ trước khi có đăng nhập, lệnh tao-admin-chinh gán lại.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # Xóa hội thoại thì xóa luôn tin nhắn.
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    content: Mapped[str] = mapped_column(Text, default="")
    mode: Mapped[str] = mapped_column(String(16))  # docs | chat
    model: Mapped[str | None] = mapped_column(String(100))
    thinking_level: Mapped[str | None] = mapped_column(String(16))
    # docs | web | chat | none | clarify | blocked
    source: Mapped[str | None] = mapped_column(String(16))
    files: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    links: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    search_suggestions: Mapped[str | None] = mapped_column(Text)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    thought_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="done")  # done | stopped | error
    # Câu báo lỗi của lõi (status = error), để mở lại hội thoại vẫn thấy đúng nguyên nhân
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class Store(Base):
    """Kho tài liệu (File Search store trên Google), tạo và bật/tắt trên trang Tài liệu.
    Chế độ Tài liệu tìm trong mọi kho đang bật."""

    __tablename__ = "stores"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # None = kho có trên Google nhưng chưa gán cửa hàng nào; chỉ admin chính thấy và gán
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    # Tên trên Google dạng fileSearchStores/...
    name: Mapped[str] = mapped_column(String(200), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Trùng workspace của kho chứa tài liệu
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), index=True
    )
    display_name: Mapped[str] = mapped_column(String(300))
    topic: Mapped[str | None] = mapped_column(String(100))
    # Tên tài liệu trên Google dạng fileSearchStores/.../documents/...
    gemini_document_name: Mapped[str | None] = mapped_column(String(300), unique=True)
    # Kho chứa tài liệu dạng fileSearchStores/...; ghi ngay lúc nạp (trước khi Google trả tên)
    store: Mapped[str | None] = mapped_column(String(200))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(
        String(16), default="processing"
    )  # processing | ready | failed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
