"""Đăng nhập, workspace, phân quyền: bảng users, sessions, workspaces, audit_logs;
cột workspace_id ở stores, documents, conversations; user_id ở conversations; RLS.

Dữ liệu cũ: nếu đã có kho thì tạo workspace "Thời Trang Mây" chứa mọi kho, tài liệu, hội thoại
hiện có. Hội thoại cũ chưa có chủ (user_id NULL); lệnh `python -m app.cli tao-admin-chinh` gán
cho admin chính.

RLS (https://www.postgresql.org/docs/current/ddl-rowsecurity.html): tài khoản `llm_app` của api
chỉ thấy dòng có workspace/người dùng trùng biến phiên `app.workspace_id`, `app.user_id`
(app/db.py đặt đầu mỗi giao dịch). Biến trống thì `nullif(...)::uuid` là NULL, so sánh không
khớp dòng nào: thiếu phạm vi thì không thấy gì (docs/ke-hoach-dang-nhap-phan-quyen.md, lớp 3).
Chủ bảng và superuser bỏ qua RLS, nên migration và việc của hệ thống vẫn thấy hết.

Revision ID: b6f1c2d9a7e4
Revises: 30786519eb2b
Create Date: 2026-12-16
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b6f1c2d9a7e4"
down_revision: str | Sequence[str] | None = "30786519eb2b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_WORKSPACE = "Thời Trang Mây"

WS = "nullif(current_setting('app.workspace_id', true), '')::uuid"
USER = "nullif(current_setting('app.user_id', true), '')::uuid"
POLICIES = {
    "stores": f"workspace_id = {WS}",
    "documents": f"workspace_id = {WS}",
    # Hội thoại: đúng người và đúng workspace đang làm việc (NULL = Chat tự do ngoài cửa hàng)
    "conversations": f"user_id = {USER} AND workspace_id IS NOT DISTINCT FROM {WS}",
    # Tin nhắn: thuộc hội thoại mà người dùng thấy được (truy vấn con cũng chịu RLS)
    "messages": "conversation_id IN (SELECT id FROM conversations)",
}


def upgrade() -> None:
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("workspace_role", sa.String(length=16), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), nullable=False),
        sa.Column("failed_logins", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_index("ix_users_workspace_id", "users", ["workspace_id"])
    # Chỉ có tối đa một admin chính
    op.create_index(
        "uq_users_one_platform_admin",
        "users",
        ["is_platform_admin"],
        unique=True,
        postgresql_where=sa.text("is_platform_admin"),
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("csrf_token", sa.String(length=64), nullable=False),
        sa.Column("remember", sa.Boolean(), nullable=False),
        sa.Column("active_workspace_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["active_workspace_id"], ["workspaces.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(length=100), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("workspace_name", sa.String(length=100), nullable=True),
        sa.Column("action", sa.String(length=50), nullable=False),
        sa.Column("target", sa.String(length=300), nullable=True),
        sa.Column("detail", sa.JSON().with_variant(sa.dialects.postgresql.JSONB(), "postgresql")),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_workspace_id", "audit_logs", ["workspace_id"])

    for table in ("stores", "documents", "conversations"):
        op.add_column(table, sa.Column("workspace_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(
            f"fk_{table}_workspace_id",
            table,
            "workspaces",
            ["workspace_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.create_index(f"ix_{table}_workspace_id", table, ["workspace_id"])
    op.add_column("conversations", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_conversations_user_id",
        "conversations",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])

    # Dữ liệu cũ vào workspace mặc định (chỉ khi đã có kho)
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT count(*) FROM stores")).scalar():
        ws_id = uuid.uuid4()
        bind.execute(
            sa.text(
                "INSERT INTO workspaces (id, name, is_active, created_at)"
                " VALUES (:id, :name, true, now())"
            ),
            {"id": ws_id, "name": DEFAULT_WORKSPACE},
        )
        for table in ("stores", "documents", "conversations"):
            bind.execute(sa.text(f"UPDATE {table} SET workspace_id = :id"), {"id": ws_id})

    if bind.dialect.name == "postgresql":
        for table, rule in POLICIES.items():
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"CREATE POLICY {table}_scope ON {table} USING ({rule}) WITH CHECK ({rule})")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in POLICIES:
            op.execute(f"DROP POLICY IF EXISTS {table}_scope ON {table}")
            op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_constraint("fk_conversations_user_id", "conversations", type_="foreignkey")
    op.drop_index("ix_conversations_user_id", "conversations")
    op.drop_column("conversations", "user_id")
    for table in ("stores", "documents", "conversations"):
        op.drop_constraint(f"fk_{table}_workspace_id", table, type_="foreignkey")
        op.drop_index(f"ix_{table}_workspace_id", table)
        op.drop_column(table, "workspace_id")
    op.drop_table("audit_logs")
    op.drop_table("sessions")
    op.drop_table("users")
    op.drop_table("workspaces")
