"""Route quản lý kho tài liệu (File Search store) của workspace đang làm việc, trên trang Tài liệu.

GET    /api/stores        danh sách kho kèm số tài liệu
POST   /api/stores        tạo kho mới trên Google  {"display_name"}
PATCH  /api/stores/{id}   đổi tên hiển thị, bật/tắt  {"display_name"?, "enabled"?}
DELETE /api/stores/{id}   xóa kho trên Google cùng mọi tài liệu bên trong (chỉ admin)

Kho thuộc một workspace (cửa hàng). Mọi truy vấn lọc theo workspace lấy từ phiên đăng nhập
(lớp 2), và session gắn phạm vi nên Postgres RLS cũng chỉ cho thấy kho của workspace đó (lớp 3);
kho của workspace khác trả 404 như không tồn tại (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3).
Chế độ Tài liệu tìm trong mọi kho đang bật của workspace (routers/conversations.py).
"""

import logging
import uuid

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import NO_PERMISSION, ScopedSessionDep, WorkspaceUser, audit
from app.models import Document, Store
from app.schemas import StoreCreate, StoreOut, StoreUpdate
from app.services import file_search, guests

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/stores", tags=["stores"])

GOOGLE_ERROR = "Google đang lỗi hoặc API key không có quyền, thử lại sau."


async def enabled_store_names(session: AsyncSession, workspace_id: uuid.UUID | None) -> list[str]:
    """Tên các kho đang bật của một workspace, kho tạo trước đứng trước. Không có workspace
    (tài khoản thường) thì không có kho nào."""
    if workspace_id is None:
        return []
    result = await session.scalars(
        select(Store.name)
        .where(Store.workspace_id == workspace_id, Store.enabled.is_(True))
        .order_by(Store.created_at)
    )
    return list(result.all())


async def get_store(session: AsyncSession, workspace_id: uuid.UUID, store_id: uuid.UUID) -> Store:
    store = await session.scalar(
        select(Store).where(Store.id == store_id, Store.workspace_id == workspace_id)
    )
    if store is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho.")
    return store


async def document_count(session: AsyncSession, store: Store) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(Document)
        .where(Document.store == store.name, Document.workspace_id == store.workspace_id)
    )
    return count or 0


@router.get("", response_model=list[StoreOut])
async def list_stores(principal: WorkspaceUser, session: ScopedSessionDep):
    ws = principal.workspace_id
    counts = dict(
        (
            await session.execute(
                select(Document.store, func.count())
                .where(Document.workspace_id == ws)
                .group_by(Document.store)
            )
        ).all()
    )
    stores = (
        await session.scalars(
            select(Store).where(Store.workspace_id == ws).order_by(Store.created_at)
        )
    ).all()
    return [
        StoreOut.model_validate(s).model_copy(update={"document_count": counts.get(s.name, 0)})
        for s in stores
    ]


@router.post("", response_model=StoreOut, status_code=201)
async def create_store(body: StoreCreate, principal: WorkspaceUser, session: ScopedSessionDep):
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="Tên kho trống.")
    async with guests.limit_guard(principal):
        await guests.check_new_store(session, principal)
        try:
            name = await file_search.create_store(display_name)
        except Exception as e:
            logger.exception("tạo kho trên Google thất bại")
            raise HTTPException(
                status_code=502, detail=f"Không tạo được kho: {GOOGLE_ERROR}"
            ) from e
        store = Store(name=name, display_name=display_name, workspace_id=principal.workspace_id)
        session.add(store)
        audit(session, principal, "tao_kho", display_name, principal.workspace)
        await session.commit()
    return store


@router.patch("/{store_id}", response_model=StoreOut)
async def update_store(
    store_id: uuid.UUID, body: StoreUpdate, principal: WorkspaceUser, session: ScopedSessionDep
):
    store = await get_store(session, principal.workspace_id, store_id)
    # Đổi tên chỉ đổi trong bảng (tên hiển thị trên giao diện), không đổi trên Google.
    if body.display_name is not None:
        store.display_name = body.display_name.strip() or store.display_name
    if body.enabled is not None and body.enabled != store.enabled:
        store.enabled = body.enabled
        audit(
            session,
            principal,
            "bat_kho" if body.enabled else "tat_kho",
            store.display_name,
            principal.workspace,
        )
    await session.commit()
    return StoreOut.model_validate(store).model_copy(
        update={"document_count": await document_count(session, store)}
    )


@router.delete("/{store_id}", status_code=204)
async def delete_store(store_id: uuid.UUID, principal: WorkspaceUser, session: ScopedSessionDep):
    """Xóa cả kho: chỉ admin (nhân viên vẫn xóa được từng tài liệu)."""
    store = await get_store(session, principal.workspace_id, store_id)
    if not principal.is_admin:
        raise HTTPException(status_code=403, detail=NO_PERMISSION)
    try:
        await file_search.delete_store(store.name)
    except Exception as e:
        logger.exception("xóa kho trên Google thất bại")
        raise HTTPException(status_code=502, detail=f"Không xóa được kho: {GOOGLE_ERROR}") from e
    await session.execute(
        delete(Document).where(
            Document.store == store.name, Document.workspace_id == principal.workspace_id
        )
    )
    audit(session, principal, "xoa_kho", store.display_name, principal.workspace)
    await session.delete(store)
    await session.commit()
    return Response(status_code=204)
