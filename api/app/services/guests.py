"""Chế độ khách dùng thử: người chưa đăng nhập vẫn tải tài liệu và chat được.

Việc của file này:
- `create_guest`: tạo một tài khoản khách và một cửa hàng riêng (workspace `is_guest`). Khách là
  admin cửa hàng của mình nên dữ liệu tách với người khác qua đúng 5 lớp sẵn có (lọc theo
  workspace của phiên, RLS...); không ai khác thấy tài liệu của khách.
- Kho mẫu: kho đang bật của các cửa hàng `is_demo` (admin chính bật trên trang Quản trị). Khách hỏi
  được ở chế độ Tài liệu, chỉ đọc: không có route nào cho khách sửa hay xóa kho của cửa hàng khác.
- Giới hạn (đặt trong .env, xem app/config.py): số câu mỗi khách và trần chung của mọi khách
  (một API key Gemini dùng chung), số kho, số tệp, dung lượng tệp, tổng dung lượng của mọi khách
  (gói miễn phí chỉ có 1 GB kho mỗi dự án).
- `cleanup_expired`: xóa khách không dùng quá `guest_retention_days` ngày, cùng kho trên Google.

Đọc kho mẫu và đếm tổng của mọi khách vượt ra ngoài workspace của người hỏi, nên dùng kết nối chủ
bảng (OwnerSession) và chỉ trả tên kho hay con số, không trả dữ liệu riêng của ai.
"""

import asyncio
import logging
import secrets
import uuid
import weakref
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import Principal, utcnow
from app.config import get_settings
from app.db import OwnerSession
from app.models import Document, Store, UsageEvent, User, UserSession, Workspace
from app.passwords import hash_password
from app.services import file_search

logger = logging.getLogger(__name__)

GUEST_NAME = "Khách dùng thử"


async def create_guest(db: AsyncSession) -> User:
    """Tạo tài khoản khách và cửa hàng riêng. Mật khẩu ngẫu nhiên không ai biết, đăng nhập lại
    bị chặn (routers/auth.py): khách chỉ dùng được qua cookie phiên của trình duyệt đã tạo."""
    tag = secrets.token_hex(4)
    workspace = Workspace(name=f"Khách {tag}", is_guest=True)
    db.add(workspace)
    await db.flush()
    user = User(
        username=f"khach-{tag}",
        display_name=GUEST_NAME,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_guest=True,
        workspace_id=workspace.id,
        workspace_role="admin",
        last_login_at=utcnow(),
    )
    db.add(user)
    await db.flush()
    return user


# --- Kho mẫu ---


async def demo_store_names() -> list[str]:
    """Tên kho đang bật của các cửa hàng mẫu (gửi kèm cho Gemini khi khách hỏi)."""
    async with OwnerSession() as db:
        result = await db.scalars(
            select(Store.name)
            .join(Workspace, Workspace.id == Store.workspace_id)
            .where(Workspace.is_demo.is_(True), Workspace.is_active.is_(True))
            .where(Store.enabled.is_(True))
            .order_by(Store.created_at)
        )
        return list(result.all())


async def demo_stores() -> list[tuple[Store, list[Document]]]:
    """Kho mẫu kèm tài liệu đã sẵn sàng, để trang Tài liệu của khách hiện (chỉ đọc)."""
    async with OwnerSession() as db:
        stores = (
            await db.scalars(
                select(Store)
                .join(Workspace, Workspace.id == Store.workspace_id)
                .where(Workspace.is_demo.is_(True), Workspace.is_active.is_(True))
                .where(Store.enabled.is_(True))
                .order_by(Store.created_at)
            )
        ).all()
        result = []
        for store in stores:
            docs = (
                await db.scalars(
                    select(Document)
                    .where(Document.store == store.name, Document.status == "ready")
                    .order_by(Document.display_name)
                )
            ).all()
            result.append((store, list(docs)))
        return result


async def sample_questions() -> list[str]:
    raw = get_settings().guest_sample_questions
    return [q.strip() for q in raw.split("|") if q.strip()]


# --- Giới hạn ---

# Khóa theo vòng lặp sự kiện (asyncio.Lock gắn với vòng lặp tạo ra nó; test mỗi lần một vòng lặp)
_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = (
    weakref.WeakKeyDictionary()
)


@asynccontextmanager
async def limit_guard(principal: Principal) -> AsyncIterator[None]:
    """Bọc "kiểm giới hạn rồi ghi" của khách để không bị chen ngang: giao diện gửi nhiều tệp song
    song, không khóa thì mọi yêu cầu cùng đếm thấy số cũ và cùng lọt qua giới hạn.
    Khóa trong bộ nhớ đủ vì api chạy một tiến trình (uvicorn không có --workers, api/Dockerfile);
    chạy nhiều tiến trình thì phải đổi sang khóa của Postgres."""
    if not principal.is_guest:
        yield
        return
    loop = asyncio.get_running_loop()
    lock = _LOCKS.get(loop)
    if lock is None:
        lock = _LOCKS[loop] = asyncio.Lock()
    async with lock:
        yield


async def check_daily_total() -> None:
    """Trần chung số câu của mọi khách trong 24 giờ (một API key Gemini dùng chung)."""
    cap = get_settings().guest_daily_total
    if not cap:
        return
    async with OwnerSession() as db:
        used = await db.scalar(
            select(func.count())
            .select_from(UsageEvent)
            .join(User, User.id == UsageEvent.user_id)
            .where(User.is_guest.is_(True), UsageEvent.created_at >= utcnow() - timedelta(hours=24))
        )
    if (used or 0) >= cap:
        raise HTTPException(
            status_code=429,
            detail="Bản dùng thử đã hết lượt hỏi hôm nay. Thử lại sau, hoặc đăng ký tài khoản.",
        )


async def check_new_store(session: AsyncSession, principal: Principal) -> None:
    if not principal.is_guest:
        return
    limit = get_settings().guest_max_stores
    count = await session.scalar(
        select(func.count()).select_from(Store).where(Store.workspace_id == principal.workspace_id)
    )
    if (count or 0) >= limit:
        raise HTTPException(status_code=400, detail=f"Bản dùng thử tạo được tối đa {limit} kho.")


async def check_upload(session: AsyncSession, principal: Principal, size: int) -> None:
    """Giới hạn số tệp, cỡ tệp của khách, và tổng dung lượng tệp của mọi khách."""
    if not principal.is_guest:
        return
    settings = get_settings()
    if size > settings.guest_max_file_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"Bản dùng thử nhận tệp tối đa {settings.guest_max_file_mb} MB.",
        )
    count = await session.scalar(
        select(func.count())
        .select_from(Document)
        .where(Document.workspace_id == principal.workspace_id)
    )
    if (count or 0) >= settings.guest_max_files:
        raise HTTPException(
            status_code=400,
            detail=f"Bản dùng thử nạp được tối đa {settings.guest_max_files} tệp. "
            "Xóa bớt tệp cũ để nạp tệp mới.",
        )
    async with OwnerSession() as db:
        total = await db.scalar(
            select(func.coalesce(func.sum(Document.size_bytes), 0))
            .join(Workspace, Workspace.id == Document.workspace_id)
            .where(Workspace.is_guest.is_(True))
        )
    if (total or 0) + size > settings.guest_total_mb * 1024 * 1024:
        raise HTTPException(
            status_code=507,
            detail="Bộ nhớ dành cho bản dùng thử đã đầy. Thử lại sau, hoặc dùng kho mẫu có sẵn.",
        )


# --- Tự dọn ---


async def cleanup_expired() -> int:
    """Xóa khách không dùng quá `guest_retention_days` ngày: kho trên Google, rồi cửa hàng
    (khóa ngoại xóa theo kho, tài liệu, hội thoại) và tài khoản (xóa theo phiên, lượt hỏi).
    Trả số khách đã xóa. Lỗi Google ở một khách thì bỏ qua khách đó, lần sau thử lại."""
    days = get_settings().guest_retention_days
    if not days:
        return 0
    cutoff = utcnow() - timedelta(days=days)
    async with OwnerSession() as db:
        last_seen = (
            select(UserSession.user_id, func.max(UserSession.last_seen_at).label("seen"))
            .group_by(UserSession.user_id)
            .subquery()
        )
        stale = (
            await db.scalars(
                select(User)
                .outerjoin(last_seen, last_seen.c.user_id == User.id)
                .where(User.is_guest.is_(True))
                .where(func.coalesce(last_seen.c.seen, User.created_at) < cutoff)
            )
        ).all()
        removed = 0
        for user in stale:
            if await _remove_guest(db, user):
                removed += 1
        await db.commit()
    if removed:
        logger.info("đã xóa %d khách dùng thử quá %d ngày không dùng", removed, days)
    return removed


async def _remove_guest(db: AsyncSession, user: User) -> bool:
    workspace_id: uuid.UUID | None = user.workspace_id
    if workspace_id is not None:
        names = (
            await db.scalars(select(Store.name).where(Store.workspace_id == workspace_id))
        ).all()
        try:
            for name in names:
                await file_search.delete_store(name)
        except Exception:
            logger.exception("xóa kho của khách %s trên Google thất bại", user.username)
            return False
        workspace = await db.get(Workspace, workspace_id)
        if workspace is not None and workspace.is_guest:
            await db.delete(workspace)
    await db.delete(user)
    return True
