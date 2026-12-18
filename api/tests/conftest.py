"""Chuẩn bị cho test: cơ sở dữ liệu SQLite tạm thay cho PostgreSQL, client gọi thẳng vào app.

Đặt DATABASE_URL trước khi import app vì app.db tạo engine ngay lúc import.
SQLite không có RLS: test ở đây kiểm lớp lọc theo workspace trong code; RLS kiểm trên Postgres thật
(docs/ke-hoach-dang-nhap-phan-quyen.md mục 9).

Mặc định `client` đã đăng nhập bằng admin của workspace "Cửa hàng A" (làm được mọi việc trong
workspace); `anon` là khách chưa đăng nhập; `login_as` đăng nhập thêm người khác.
"""

import os
import tempfile

_db_dir = tempfile.mkdtemp(prefix="llm-api-test-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_db_dir}/test.db"
os.environ["CORE_URL"] = "http://core-test"

import uuid  # noqa: E402
from contextlib import asynccontextmanager  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from pwdlib import PasswordHash  # noqa: E402
from pwdlib.hashers.argon2 import Argon2Hasher  # noqa: E402
from sqlalchemy import event, select  # noqa: E402

from app import passwords  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Store, User, Workspace  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402

# Băm nhẹ cho test chạy nhanh (máy chủ thật dùng mức mặc định của pwdlib)
passwords._hasher = PasswordHash((Argon2Hasher(time_cost=1, memory_cost=8, parallelism=1),))

# Mật khẩu dùng chung cho tài khoản test (chỉ có trong SQLite tạm của test)
PASSWORD = "mot cum tu that dai de thu nghiem"
WORKSPACE_A = "Cửa hàng A"


@event.listens_for(engine.sync_engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _record):
    # SQLite mặc định tắt khóa ngoại; bật để xóa hội thoại thì xóa luôn tin nhắn như Postgres.
    dbapi_connection.execute("PRAGMA foreign_keys=ON")


@pytest.fixture(autouse=True)
async def fresh_tables():
    """Mỗi test bắt đầu với bảng trống, bộ đếm theo IP trống."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    auth_router.LOGIN_FAILURES.reset()
    auth_router.REGISTRATIONS.reset()
    auth_router.GUESTS.reset()
    yield


async def make_workspace(name: str) -> uuid.UUID:
    async with SessionLocal() as session:
        ws = Workspace(name=name)
        session.add(ws)
        await session.commit()
        return ws.id


async def workspace_id(name: str = WORKSPACE_A) -> uuid.UUID:
    async with SessionLocal() as session:
        return await session.scalar(select(Workspace.id).where(Workspace.name == name))


async def make_user(
    username: str,
    workspace: uuid.UUID | None = None,
    role: str | None = None,
    platform_admin: bool = False,
) -> uuid.UUID:
    """Thêm tài khoản thẳng vào bảng; có workspace mà không ghi vai thì là nhân viên."""
    async with SessionLocal() as session:
        user = User(
            username=username,
            display_name=username.title(),
            password_hash=passwords.hash_password(PASSWORD),
            is_platform_admin=platform_admin,
            workspace_id=workspace,
            workspace_role=(role or "member") if workspace else None,
        )
        session.add(user)
        await session.commit()
        return user.id


async def login(client: httpx.AsyncClient, username: str, password: str = PASSWORD) -> dict:
    """Đăng nhập, gắn mã chống CSRF vào header cho các yêu cầu sau."""
    resp = await client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    me = resp.json()
    client.headers["X-CSRF-Token"] = me["csrf_token"]
    return me


def new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture
async def anon():
    async with new_client() as c:
        yield c


@pytest.fixture
async def client():
    ws = await make_workspace(WORKSPACE_A)
    await make_user("admin_a", ws, role="admin")
    async with new_client() as c:
        await login(c, "admin_a")
        yield c


@pytest.fixture
def login_as():
    """`async with login_as("ten") as c:` một client khác đã đăng nhập."""

    @asynccontextmanager
    async def open_client(username: str):
        async with new_client() as c:
            await login(c, username)
            yield c

    return open_client


async def add_store(
    name: str, enabled: bool = True, workspace: uuid.UUID | None | str = "default"
) -> None:
    """Thêm kho thẳng vào bảng (không gọi Google); mặc định thuộc "Cửa hàng A"."""
    if workspace == "default":
        workspace = await workspace_id()
    async with SessionLocal() as session:
        session.add(
            Store(
                name=name,
                display_name=name.split("/")[-1],
                enabled=enabled,
                workspace_id=workspace,
            )
        )
        await session.commit()
