"""Chuẩn bị cho test: cơ sở dữ liệu SQLite tạm thay cho PostgreSQL, client gọi thẳng vào app.

Đặt DATABASE_URL trước khi import app vì app.db tạo engine ngay lúc import.
"""

import os
import tempfile

_db_dir = tempfile.mkdtemp(prefix="llm-api-test-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_db_dir}/test.db"
os.environ["CORE_URL"] = "http://core-test"

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@event.listens_for(engine.sync_engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _record):
    # SQLite mặc định tắt khóa ngoại; bật để xóa hội thoại thì xóa luôn tin nhắn như Postgres.
    dbapi_connection.execute("PRAGMA foreign_keys=ON")


@pytest.fixture(autouse=True)
async def fresh_tables():
    """Mỗi test bắt đầu với bảng trống."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def add_store(name: str, enabled: bool = True) -> None:
    """Thêm kho thẳng vào bảng (không gọi Google), cho các test cần sẵn kho."""
    from app.db import SessionLocal
    from app.models import Store

    async with SessionLocal() as session:
        session.add(Store(name=name, display_name=name.split("/")[-1], enabled=enabled))
        await session.commit()
