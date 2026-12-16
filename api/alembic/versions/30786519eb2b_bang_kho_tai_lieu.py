"""Thêm bảng stores: kho tài liệu tạo, bật/tắt trên trang Tài liệu (thay FILE_SEARCH_STORES).

Kho đã có trên Google được api nhận vào bảng lúc khởi động (documents.sync_with_store).

Revision ID: 30786519eb2b
Revises: ace28908c46c
Create Date: 2026-12-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "30786519eb2b"
down_revision: str | Sequence[str] | None = "ace28908c46c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stores",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )


def downgrade() -> None:
    op.drop_table("stores")
