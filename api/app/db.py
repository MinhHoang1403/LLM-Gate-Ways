"""Kết nối PostgreSQL.

Việc của file này: tạo engine và session bất đồng bộ của SQLAlchemy,
cung cấp dependency `get_session` cho các router.
Tài liệu: https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

# pool_pre_ping: kiểm tra kết nối trước khi dùng, tránh lỗi khi Postgres vừa khởi động lại.
engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)

# expire_on_commit=False: đọc được thuộc tính sau commit mà không phải truy vấn lại.
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Mở một session cho mỗi request, tự đóng khi xong."""
    async with SessionLocal() as session:
        yield session


# Kiểu tham số route nhận session (cách viết Annotated FastAPI khuyên dùng:
# https://fastapi.tiangolo.com/tutorial/dependencies/#share-annotated-dependencies).
SessionDep = Annotated[AsyncSession, Depends(get_session)]
