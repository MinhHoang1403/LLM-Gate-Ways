"""Bảng usage_events: mỗi lần gửi câu hỏi một dòng, để giới hạn số câu trong 24 giờ.

Trước đây đếm từ bảng messages, nên xóa hội thoại (xóa luôn tin nhắn) hoặc bấm Tạo lại (không lưu
câu hỏi mới) là lách được giới hạn. Dòng ở đây chỉ mất khi xóa tài khoản.

Chép sẵn các câu hỏi trong 24 giờ qua từ messages để giới hạn đang chạy không bị đặt lại về 0.
RLS: tài khoản `llm_app` chỉ thấy và ghi dòng của chính người đang đăng nhập (`app.user_id`).

Revision ID: c3a8e1f4b2d7
Revises: b6f1c2d9a7e4
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c3a8e1f4b2d7"
down_revision: str | Sequence[str] | None = "b6f1c2d9a7e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RULE = "user_id = nullif(current_setting('app.user_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "usage_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_usage_events_user_created", "usage_events", ["user_id", "created_at"])

    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute(
        "INSERT INTO usage_events (id, user_id, created_at)"
        " SELECT m.id, c.user_id, m.created_at FROM messages m"
        " JOIN conversations c ON c.id = m.conversation_id"
        " WHERE m.role = 'user' AND c.user_id IS NOT NULL"
        " AND m.created_at >= now() - interval '24 hours'"
    )
    op.execute("ALTER TABLE usage_events ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY usage_events_scope ON usage_events USING ({RULE}) WITH CHECK ({RULE})"
    )


def downgrade() -> None:
    op.drop_index("ix_usage_events_user_created", "usage_events")
    op.drop_table("usage_events")
