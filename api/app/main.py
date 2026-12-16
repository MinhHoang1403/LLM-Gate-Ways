"""Điểm khởi động FastAPI.

Việc của file này: tạo ứng dụng FastAPI, gắn các router trong app/routers/,
và khi khởi động thì đồng bộ bảng stores, documents với File Search trên Google.
Route theo docs/ke-hoach-llm-gateway.md mục 8.3. Bảng được tạo bằng Alembic
(`alembic upgrade head` chạy trước uvicorn, xem api/Dockerfile).
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import conversations, documents, meta, stores

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        await documents.sync_with_store()
    except Exception as e:
        # Không chặn khởi động: chat tự do vẫn dùng được khi Google tạm lỗi.
        logger.warning("không đồng bộ được tài liệu với File Search store: %s", e)
    yield


app = FastAPI(title="LLM Gateway API", lifespan=lifespan)
app.include_router(conversations.router)
app.include_router(documents.router)
app.include_router(stores.router)
app.include_router(meta.router)
