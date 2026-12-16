"""Kiểu dữ liệu JSON của API (Pydantic).

Việc của file này: định nghĩa request/response mà giao diện web và hệ thống khác dùng,
và các sự kiện SSE gửi về trình duyệt. Đây là "hợp đồng" với khối web:
đổi ở đây thì web/src/lib/api.ts phải đổi theo.

Sự kiện SSE của `POST /api/conversations/{id}/messages` (kế hoạch mục 8.3):
- `start`   {"conversation_id", "user_message_id", "assistant_message_id"}
- rồi chuyển tiếp nguyên các sự kiện của lõi Rust (core/src/api_types.rs, kế hoạch mục 7.3):
  `status` {"text"}, `text` {"text"}, `sources` {"source", "files", "links", "search_suggestions"},
  `usage` {"input", "output", "thought", "model", "thinking_level"}, `done` {"latency_ms"},
  `error` {"code", "message"}; code: rate_limited, web_search_quota, model_quota, overloaded,
  timeout, upstream, invalid.
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal["docs", "chat"]


class FileRef(BaseModel):
    name: str
    page: int | None = None


class LinkRef(BaseModel):
    url: str
    title: str


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=200)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    mode: Mode
    model: str | None
    thinking_level: str | None
    source: str | None
    files: list[FileRef]
    links: list[LinkRef]
    search_suggestions: str | None
    input_tokens: int | None
    output_tokens: int | None
    thought_tokens: int | None
    latency_ms: int | None
    status: Literal["done", "stopped", "error"]
    error: str | None = None
    created_at: datetime


class SendMessage(BaseModel):
    message: str = Field(min_length=1)
    mode: Mode = "docs"
    # Trống thì lõi dùng model, mức suy luận mặc định trong core/config.toml.
    model: str | None = None
    thinking_level: str | None = None
    # Bật sẵn (rules.md 3.1).
    web_search: bool = True
    # Nút Tạo lại: trả lời lại câu hỏi cuối thay cho câu trả lời cũ, không lưu câu hỏi mới.
    regenerate: bool = False


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    topic: str | None
    store: str | None
    size_bytes: int
    status: Literal["processing", "ready", "failed"]
    created_at: datetime


class StoreOut(BaseModel):
    """Một kho tài liệu. `enabled`: chế độ Tài liệu có tìm trong kho này không."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    display_name: str
    enabled: bool
    document_count: int = 0
    created_at: datetime


class StoreCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)


class StoreUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    enabled: bool | None = None


class HealthOut(BaseModel):
    api: bool
    db: bool
    core: bool
