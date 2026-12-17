"""Kết nối PostgreSQL.

Việc của file này: tạo engine và session bất đồng bộ của SQLAlchemy.

Hai loại kết nối (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3, lớp 3):
- `SessionLocal`: tài khoản `llm_app` (không phải superuser), dùng khi phục vụ người dùng.
  Session nào gắn phạm vi (`set_scope`) thì đầu mỗi giao dịch tự đặt `app.workspace_id`,
  `app.user_id` bằng `set_config(..., true)` để chính sách RLS của Postgres chỉ cho thấy
  dòng của đúng workspace/người dùng. Không gắn phạm vi thì RLS không cho thấy dòng nào.
- `OwnerSession`: tài khoản chủ bảng (bỏ qua RLS), chỉ dùng cho việc của hệ thống:
  đồng bộ với Google lúc khởi động, tác vụ nền nạp tài liệu, trang quản trị kho chưa gán.

Tài liệu:
- https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html
- SessionEvents.after_begin: https://docs.sqlalchemy.org/en/20/orm/events.html
- set_config: https://www.postgresql.org/docs/current/functions-admin.html
- RLS: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
"""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.config import get_settings

_settings = get_settings()

# pool_pre_ping: kiểm tra kết nối trước khi dùng, tránh lỗi khi Postgres vừa khởi động lại.
engine = create_async_engine(_settings.database_url, pool_pre_ping=True)
owner_engine = (
    create_async_engine(_settings.owner_url, pool_pre_ping=True)
    if _settings.owner_url != _settings.database_url
    else engine
)

# expire_on_commit=False: đọc được thuộc tính sau commit mà không phải truy vấn lại.
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
OwnerSession = async_sessionmaker(owner_engine, expire_on_commit=False)


@dataclass(frozen=True)
class Scope:
    """Phạm vi dữ liệu của một session: người dùng và workspace đang làm việc (có thể None)."""

    user_id: uuid.UUID
    workspace_id: uuid.UUID | None


def set_scope(session: AsyncSession, scope: Scope) -> None:
    """Gắn phạm vi cho session; có hiệu lực từ giao dịch kế tiếp (gọi trước truy vấn đầu tiên)."""
    session.info["scope"] = scope


@event.listens_for(Session, "after_begin")
def _apply_scope(session: Session, _transaction, connection) -> None:
    """Đầu mỗi giao dịch: đặt biến phiên cho RLS. `is_local=true` nên chỉ sống trong giao dịch,
    kết nối trả về bể rồi dùng cho người khác không mang theo phạm vi cũ.
    SQLite (khi test) không có RLS nên bỏ qua."""
    scope: Scope | None = session.info.get("scope")
    if scope is None or connection.dialect.name != "postgresql":
        return
    connection.execute(
        text(
            "SELECT set_config('app.user_id', :user_id, true),"
            " set_config('app.workspace_id', :workspace_id, true)"
        ),
        {
            "user_id": str(scope.user_id),
            "workspace_id": str(scope.workspace_id) if scope.workspace_id else "",
        },
    )


async def get_session() -> AsyncIterator[AsyncSession]:
    """Session chưa gắn phạm vi: chỉ dùng cho bảng không có RLS (tài khoản, phiên, workspace)."""
    async with SessionLocal() as session:
        yield session


# Kiểu tham số route nhận session (cách viết Annotated FastAPI khuyên dùng:
# https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies).
SessionDep = Annotated[AsyncSession, Depends(get_session)]
