"""Route quản lý kho tài liệu (File Search store), dùng trên trang Tài liệu.

GET    /api/stores        danh sách kho kèm số tài liệu
POST   /api/stores        tạo kho mới trên Google  {"display_name"}
PATCH  /api/stores/{id}   đổi tên hiển thị, bật/tắt  {"display_name"?, "enabled"?}
DELETE /api/stores/{id}   xóa kho trên Google cùng mọi tài liệu bên trong

Kho lưu trong bảng `stores` thay vì .env: người dùng tạo kho, nạp tài liệu rồi hỏi được ngay,
không phải sửa cấu hình hay khởi động lại. Chế độ Tài liệu tìm trong mọi kho đang bật
(api gửi danh sách kèm mỗi câu hỏi cho lõi, xem routers/conversations.py).
"""

import logging
import uuid

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import delete, func, select

from app.db import SessionDep
from app.models import Document, Store
from app.schemas import StoreCreate, StoreOut, StoreUpdate
from app.services import file_search

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/stores", tags=["stores"])

GOOGLE_ERROR = "Google đang lỗi hoặc API key không có quyền, thử lại sau."


async def enabled_store_names(session) -> list[str]:
    """Tên các kho đang bật, kho tạo trước đứng trước."""
    result = await session.scalars(
        select(Store.name).where(Store.enabled.is_(True)).order_by(Store.created_at)
    )
    return list(result.all())


async def get_store(session, store_id: uuid.UUID) -> Store:
    store = await session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho.")
    return store


@router.get("", response_model=list[StoreOut])
async def list_stores(session: SessionDep):
    counts = dict(
        (await session.execute(select(Document.store, func.count()).group_by(Document.store))).all()
    )
    stores = (await session.scalars(select(Store).order_by(Store.created_at))).all()
    return [
        StoreOut.model_validate(s).model_copy(update={"document_count": counts.get(s.name, 0)})
        for s in stores
    ]


@router.post("", response_model=StoreOut, status_code=201)
async def create_store(body: StoreCreate, session: SessionDep):
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="Tên kho trống.")
    try:
        name = await file_search.create_store(display_name)
    except Exception as e:
        logger.exception("tạo kho trên Google thất bại")
        raise HTTPException(status_code=502, detail=f"Không tạo được kho: {GOOGLE_ERROR}") from e
    store = Store(name=name, display_name=display_name)
    session.add(store)
    await session.commit()
    return store


@router.patch("/{store_id}", response_model=StoreOut)
async def update_store(store_id: uuid.UUID, body: StoreUpdate, session: SessionDep):
    store = await get_store(session, store_id)
    # Đổi tên chỉ đổi trong bảng (tên hiển thị trên giao diện), không đổi trên Google.
    if body.display_name is not None:
        store.display_name = body.display_name.strip() or store.display_name
    if body.enabled is not None:
        store.enabled = body.enabled
    await session.commit()
    count = await session.scalar(
        select(func.count()).select_from(Document).where(Document.store == store.name)
    )
    return StoreOut.model_validate(store).model_copy(update={"document_count": count or 0})


@router.delete("/{store_id}", status_code=204)
async def delete_store(store_id: uuid.UUID, session: SessionDep):
    store = await get_store(session, store_id)
    try:
        await file_search.delete_store(store.name)
    except Exception as e:
        logger.exception("xóa kho trên Google thất bại")
        raise HTTPException(status_code=502, detail=f"Không xóa được kho: {GOOGLE_ERROR}") from e
    await session.execute(delete(Document).where(Document.store == store.name))
    await session.delete(store)
    await session.commit()
    return Response(status_code=204)
