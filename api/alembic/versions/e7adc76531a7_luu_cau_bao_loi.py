"""Thêm cột messages.error: lưu câu báo lỗi của lõi để mở lại hội thoại vẫn thấy đúng nguyên nhân.

Revision ID: e7adc76531a7
Revises: 90c056e34199
Create Date: 2026-12-16 14:43:33.731325

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e7adc76531a7"
down_revision: str | Sequence[str] | None = "90c056e34199"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("error", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "error")
