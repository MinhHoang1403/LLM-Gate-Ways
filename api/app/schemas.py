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


class DemoStoreOut(BaseModel):
    """Kho mẫu khách dùng thử hỏi được (chỉ đọc)."""

    display_name: str
    documents: list[DocumentOut]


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


# --- Đăng nhập, tài khoản, workspace (docs/ke-hoach-dang-nhap-phan-quyen.md) ---

Role = Literal["platform_admin", "workspace_admin", "member", "user", "guest"]
# Tên đăng nhập: 3–32 ký tự a-z 0-9 . _ - (không phân biệt hoa thường, lưu chữ thường)
USERNAME_PATTERN = r"^[A-Za-z0-9._-]{3,32}$"


class RegisterIn(BaseModel):
    username: str = Field(pattern=USERNAME_PATTERN)
    display_name: str = Field(min_length=1, max_length=100)
    # Độ dài kiểm ở app/passwords.py để báo lỗi tiếng Việt rõ ràng
    password: str = Field(max_length=1000)
    remember: bool = False


class LoginIn(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=1000)
    remember: bool = False


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=1000)
    new_password: str = Field(max_length=1000)


class ActiveWorkspaceIn(BaseModel):
    """Admin chính chọn workspace đang làm việc (None = không chọn)."""

    workspace_id: uuid.UUID | None


class WorkspaceRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class MeUser(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    role: Role
    must_change_password: bool


class GuestInfo(BaseModel):
    """Giới hạn của khách dùng thử, để giao diện báo trước (api vẫn kiểm ở mọi route)."""

    retention_days: int
    max_stores: int
    max_files: int
    max_file_mb: int


class MeOut(BaseModel):
    """`user` None = chưa đăng nhập. `csrf_token` gửi lại qua header X-CSRF-Token."""

    user: MeUser | None = None
    workspace: WorkspaceRef | None = None
    workspace_suspended: bool = False
    csrf_token: str | None = None
    allow_registration: bool = True
    password_min_length: int = 15
    # Câu đã hỏi hôm nay / giới hạn mỗi ngày (None = không giới hạn)
    daily_used: int = 0
    daily_limit: int | None = None
    # Chưa đăng nhập thì giao diện tự tạo khách dùng thử (POST /api/auth/guest)
    allow_guests: bool = True
    # Câu hỏi gợi ý trên màn hình trống (theo kho mẫu): khách và người thuộc cửa hàng mẫu
    sample_questions: list[str] = []
    guest: GuestInfo | None = None


class UserOut(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    role: Role
    workspace: WorkspaceRef | None
    is_active: bool
    must_change_password: bool
    locked: bool
    created_at: datetime
    last_login_at: datetime | None


class UserCreate(BaseModel):
    """Admin tạo tài khoản nhân viên với mật khẩu tạm (phải đổi ở lần đăng nhập đầu)."""

    username: str = Field(pattern=USERNAME_PATTERN)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(max_length=1000)
    # Admin chính chọn workspace (None = tài khoản thường); admin workspace luôn là workspace mình
    workspace_id: uuid.UUID | None = None


class UserUpdate(BaseModel):
    """Mỗi trường None = không đổi. `workspace_id` đổi workspace (chỉ admin chính),
    `remove_from_workspace` đưa ra khỏi workspace, `workspace_role` cấp/bỏ quyền admin."""

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None
    workspace_id: uuid.UUID | None = None
    remove_from_workspace: bool = False
    workspace_role: Literal["admin", "member"] | None = None


class PasswordResetIn(BaseModel):
    new_password: str = Field(max_length=1000)


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    is_demo: bool = False
    member_count: int = 0
    admin_count: int = 0
    store_count: int = 0
    document_count: int = 0
    created_at: datetime


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None
    is_demo: bool | None = None


class UnassignedStoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    display_name: str
    document_count: int = 0
    created_at: datetime


class StoreAssignIn(BaseModel):
    workspace_id: uuid.UUID


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    actor_name: str
    workspace_name: str | None
    action: str
    target: str | None
    detail: dict


class HealthOut(BaseModel):
    api: bool
    db: bool
    core: bool
