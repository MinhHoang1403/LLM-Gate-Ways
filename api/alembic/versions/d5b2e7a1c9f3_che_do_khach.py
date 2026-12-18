"""Chế độ khách dùng thử: cột users.is_guest, workspaces.is_guest, workspaces.is_demo.

- Khách (chưa đăng nhập) được tự tạo một tài khoản và một cửa hàng riêng (`is_guest`), tách dữ
  liệu như mọi cửa hàng khác (RLS không đổi); tự xóa sau một thời gian không dùng.
- `is_demo`: cửa hàng có kho mẫu cho khách hỏi (chỉ đọc), admin chính bật trên trang Quản trị.

Revision ID: d5b2e7a1c9f3
Revises: c3a8e1f4b2d7
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d5b2e7a1c9f3"
down_revision: str | Sequence[str] | None = "c3a8e1f4b2d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    false = sa.text("false")
    op.add_column(
        "users", sa.Column("is_guest", sa.Boolean(), nullable=False, server_default=false)
    )
    op.add_column(
        "workspaces", sa.Column("is_guest", sa.Boolean(), nullable=False, server_default=false)
    )
    op.add_column(
        "workspaces", sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=false)
    )


def downgrade() -> None:
    op.drop_column("workspaces", "is_demo")
    op.drop_column("workspaces", "is_guest")
    op.drop_column("users", "is_guest")
