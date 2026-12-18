"""Điểm khởi động FastAPI.

Việc của file này: tạo ứng dụng FastAPI, gắn các router trong app/routers/,
chặn yêu cầu sửa dữ liệu đến từ trang web khác (CSRF), và khi khởi động thì đồng bộ bảng
stores, documents với File Search trên Google; chạy nền việc dọn khách dùng thử lâu không dùng.
Route theo docs/ke-hoach-llm-gateway.md mục 8.3 và docs/ke-hoach-dang-nhap-phan-quyen.md.
Bảng được tạo bằng Alembic (`alembic upgrade head` chạy trước uvicorn, xem api/Dockerfile).
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.auth import UNSAFE_METHODS
from app.routers import admin, auth, conversations, documents, meta, stores
from app.services import guests

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

CROSS_SITE = "Yêu cầu đến từ trang web khác nên bị chặn."
CLEAN_GUESTS_EVERY = 3600  # giây


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        await documents.sync_with_store()
    except Exception as e:
        # Không chặn khởi động: chat tự do vẫn dùng được khi Google tạm lỗi.
        logger.warning("không đồng bộ được tài liệu với File Search store: %s", e)
    cleaner = asyncio.create_task(clean_guests_forever())
    yield
    cleaner.cancel()


async def clean_guests_forever() -> None:
    """Mỗi giờ xóa khách dùng thử lâu không dùng (kèm kho trên Google), lần đầu lúc khởi động."""
    while True:
        try:
            await guests.cleanup_expired()
        except Exception:
            logger.exception("dọn khách dùng thử thất bại")
        await asyncio.sleep(CLEAN_GUESTS_EVERY)


app = FastAPI(title="LLM Gateway API", lifespan=lifespan)


@app.middleware("http")
async def block_cross_site(request: Request, call_next):
    """Chống CSRF theo OWASP (Fetch Metadata, có dự phòng bằng Origin):
    - chặn POST/PUT/PATCH/DELETE có `Sec-Fetch-Site: cross-site`;
    - trình duyệt không gửi Sec-Fetch-Site (hoặc gửi same-site) thì kiểm Origin trùng Host.
    Thêm vào đó, mọi yêu cầu có phiên phải gửi mã X-CSRF-Token (app/auth.py).
    https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
    """
    if request.method in UNSAFE_METHODS and request.url.path.startswith("/api/"):
        site = request.headers.get("sec-fetch-site")
        if site == "cross-site":
            return JSONResponse({"detail": CROSS_SITE}, status_code=403)
        if site not in ("same-origin", "none"):
            origin = request.headers.get("origin")
            if origin is not None and urlsplit(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": CROSS_SITE}, status_code=403)
    return await call_next(request)


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(conversations.router)
app.include_router(documents.router)
app.include_router(stores.router)
app.include_router(meta.router)
