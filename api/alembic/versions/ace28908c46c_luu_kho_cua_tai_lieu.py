"""Thêm cột documents.store: kho File Search chứa tài liệu (hệ thống tìm trong nhiều kho).

Tài liệu cũ được ghi kho lúc api khởi động (documents.sync_with_store), lấy từ tên tài liệu.

Revision ID: ace28908c46c
Revises: e7adc76531a7
Create Date: 2026-12-16

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "ace28908c46c"
down_revision: str | Sequence[str] | None = "e7adc76531a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("store", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "store")
