"""Lệnh quản trị chạy trên máy chủ (không qua giao diện).

    docker compose exec api python -m app.cli chuan-bi-db
    docker compose exec -it api python -m app.cli tao-admin-chinh [tên-đăng-nhập]
    docker compose exec -it api python -m app.cli dat-lai-mat-khau <tên-đăng-nhập>

- `chuan-bi-db`: tạo hoặc cập nhật tài khoản Postgres `llm_app` (không phải superuser, không
  BYPASSRLS) và cấp quyền đọc/ghi bảng, để RLS có tác dụng với api. Chạy mỗi lần khởi động
  (api/Dockerfile), sau `alembic upgrade head`.
- `tao-admin-chinh`: tạo admin chính duy nhất (không tạo qua giao diện, để người lạ không thể
  đăng ký trước bạn khi đưa lên mạng); gán các hội thoại cũ chưa có chủ cho admin chính.
- `dat-lai-mat-khau`: đặt mật khẩu mới cho một tài khoản (ví dụ admin chính quên mật khẩu),
  đăng xuất mọi máy của tài khoản đó.

Mật khẩu hỏi bằng getpass (không hiện khi gõ, không lưu vào lịch sử lệnh), hoặc đọc từ biến môi
trường LLM_NEW_PASSWORD khi chạy không tương tác.
Tài liệu: docs/ke-hoach-dang-nhap-phan-quyen.md mục 6.1.
"""

import asyncio
import getpass
import os
import re
import sys

from sqlalchemy import select, text, update

from app.auth import revoke_sessions
from app.config import get_settings
from app.db import OwnerSession, owner_engine
from app.models import Conversation, User
from app.passwords import hash_password, password_problem

APP_ROLE = "llm_app"


def ask_password(username: str) -> str:
    """Hỏi mật khẩu hai lần, kiểm theo quy tắc ở app/passwords.py."""
    preset = os.environ.get("LLM_NEW_PASSWORD")
    if preset:
        if problem := password_problem(preset, username):
            sys.exit(problem)
        return preset
    while True:
        first = getpass.getpass("Mật khẩu mới: ")
        if problem := password_problem(first, username):
            print(problem)
            continue
        if getpass.getpass("Nhập lại: ") != first:
            print("Hai lần nhập không khớp.")
            continue
        return first


async def prepare_db() -> None:
    password = get_settings().app_db_password
    if not password:
        sys.exit("Thiếu APP_DB_PASSWORD trong .env (mật khẩu tài khoản Postgres llm_app).")
    async with owner_engine.begin() as conn:
        exists = await conn.scalar(
            text("SELECT 1 FROM pg_roles WHERE rolname = :r"), {"r": APP_ROLE}
        )
        # Mật khẩu chèn bằng format() của Postgres với %L (chuỗi đã thoát ký tự), không ghép tay
        verb = "ALTER" if exists else "CREATE"
        sql = await conn.scalar(
            text(
                f"SELECT format('{verb} ROLE {APP_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS "
                "NOCREATEDB NOCREATEROLE PASSWORD %L', CAST(:p AS text))"
            ),
            {"p": password},
        )
        await conn.execute(text(sql))
        db_name = await conn.scalar(text("SELECT current_database()"))
        await conn.execute(text(f'GRANT CONNECT ON DATABASE "{db_name}" TO {APP_ROLE}'))
        await conn.execute(text(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}"))
        await conn.execute(
            text(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {APP_ROLE}"
            )
        )
        # Bảng phiên bản migration: api không cần đụng tới
        await conn.execute(text(f"REVOKE ALL ON alembic_version FROM {APP_ROLE}"))
    print(f"Đã chuẩn bị tài khoản Postgres {APP_ROLE}.")


def valid_username(name: str) -> str:
    name = name.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", name):
        sys.exit("Tên đăng nhập 3–32 ký tự: chữ không dấu, số, dấu chấm, gạch dưới, gạch ngang.")
    return name


async def create_platform_admin(username: str) -> None:
    username = valid_username(username)
    async with OwnerSession() as session:
        if await session.scalar(select(User.id).where(User.is_platform_admin)):
            sys.exit("Đã có admin chính. Quên mật khẩu thì dùng lệnh dat-lai-mat-khau.")
        if await session.scalar(select(User.id).where(User.username == username)):
            sys.exit("Tên đăng nhập này đã có người dùng.")
        password = ask_password(username)
        user = User(
            username=username,
            display_name="Admin chính",
            password_hash=hash_password(password),
            is_platform_admin=True,
        )
        session.add(user)
        await session.flush()
        # Hội thoại cũ (trước khi có đăng nhập) chưa có chủ: gán cho admin chính
        result = await session.execute(
            update(Conversation).where(Conversation.user_id.is_(None)).values(user_id=user.id)
        )
        await session.commit()
    print(f"Đã tạo admin chính '{username}', nhận {result.rowcount} hội thoại cũ.")


async def reset_password(username: str) -> None:
    username = username.strip().lower()
    async with OwnerSession() as session:
        user = await session.scalar(select(User).where(User.username == username))
        if user is None:
            sys.exit("Không có tài khoản này.")
        user.password_hash = hash_password(ask_password(username))
        user.locked_until, user.failed_logins = None, 0
        user.must_change_password = False
        await revoke_sessions(session, user.id)
        await session.commit()
    print(f"Đã đặt mật khẩu mới cho '{username}' và đăng xuất mọi máy.")


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["chuan-bi-db"]:
        asyncio.run(prepare_db())
    elif args[:1] == ["tao-admin-chinh"]:
        asyncio.run(create_platform_admin(args[1] if len(args) > 1 else "admin"))
    elif args[:1] == ["dat-lai-mat-khau"] and len(args) == 2:
        asyncio.run(reset_password(args[1]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
