"""Các bảng trong PostgreSQL (SQLAlchemy ORM).

Việc của file này: định nghĩa bảng conversations, messages, stores, documents
theo docs/ke-hoach-llm-gateway.md mục 8.4. Đổi bảng thì tạo migration bằng Alembic
(thư mục alembic/versions/).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Postgres dùng jsonb; khi test bằng SQLite dùng JSON thường.
JsonType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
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
    # Tên trên Google dạng fileSearchStores/...
    name: Mapped[str] = mapped_column(String(200), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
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
