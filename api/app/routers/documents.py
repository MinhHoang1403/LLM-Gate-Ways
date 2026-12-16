"""Route quản lý tài liệu trên các kho File Search.

GET    /api/documents        danh sách tài liệu (của mọi kho)
POST   /api/documents        tải tài liệu lên (multipart: file, topic tùy chọn, store tùy chọn)
Kho do routers/stores.py quản lý.
DELETE /api/documents/{id}   xóa tài liệu khỏi store và khỏi bảng

Tải lên (kế hoạch mục 8.5): ghi bảng với status = processing, trả ngay;
tác vụ nền tải lên Google và chờ xử lý xong rồi đổi sang ready (lỗi thì failed).
Trang Tài liệu tự làm mới để thấy trạng thái.
"""

import logging
import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Form,
    HTTPException,
    Response,
    UploadFile,
)
from sqlalchemy import select

from app.db import SessionDep, SessionLocal
from app.models import Document, Store
from app.schemas import DocumentOut
from app.services import file_search

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# Giới hạn của File Search: 100 MB mỗi file (https://aistudio.google.com/docs/file-search).
MAX_BYTES = 100 * 1024 * 1024


@router.get("", response_model=list[DocumentOut])
async def list_documents(session: SessionDep):
    result = await session.scalars(select(Document).order_by(Document.created_at.desc()))
    return result.all()


async def resolve_store(session, store: str | None) -> str:
    """Kho để nạp: kho người dùng chọn (phải có trong bảng stores) hoặc kho tạo đầu tiên."""
    if store:
        if await session.scalar(select(Store.name).where(Store.name == store)) is None:
            raise HTTPException(status_code=400, detail="Không tìm thấy kho đã chọn.")
        return store
    first = await session.scalar(select(Store.name).order_by(Store.created_at).limit(1))
    if first is None:
        raise HTTPException(
            status_code=400, detail="Chưa có kho nào. Tạo kho trước rồi nạp tài liệu."
        )
    return first


@router.post("", response_model=DocumentOut, status_code=202)
async def upload_document(
    background: BackgroundTasks,
    file: UploadFile,
    session: SessionDep,
    topic: Annotated[str | None, Form()] = None,
    store: Annotated[str | None, Form()] = None,
):
    target = await resolve_store(session, store)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File trống.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File lớn hơn 100 MB.")
    doc = Document(
        display_name=file.filename or "tai-lieu",
        topic=(topic or "").strip() or None,
        store=target,
        size_bytes=len(content),
        status="processing",
    )
    session.add(doc)
    await session.commit()
    background.add_task(process_upload, doc.id, content)
    return doc


async def process_upload(document_id: uuid.UUID, content: bytes) -> None:
    """Tác vụ nền: tải lên Google, chờ xử lý, cập nhật trạng thái."""
    async with SessionLocal() as session:
        doc = await session.get(Document, document_id)
        if doc is None:
            return
        try:
            doc.gemini_document_name = await file_search.upload(
                content, doc.display_name, doc.topic, doc.store
            )
            doc.status = "ready"
        except Exception:
            logger.exception("nạp tài liệu %s thất bại", doc.display_name)
            doc.status = "failed"
        await session.commit()


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: uuid.UUID, session: SessionDep):
    doc = await session.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    if doc.gemini_document_name:
        try:
            await file_search.delete(doc.gemini_document_name)
        except Exception as e:
            logger.exception("xóa tài liệu trên Google thất bại")
            raise HTTPException(
                status_code=502, detail="Không xóa được tài liệu trên Google, thử lại sau."
            ) from e
    await session.delete(doc)
    await session.commit()
    return Response(status_code=204)


async def sync_with_store() -> None:
    """Chạy khi khởi động, để bảng stores và documents khớp với Google:
    - bảng stores còn trống (lần đầu, hoặc nâng cấp từ bản dùng FILE_SEARCH_STORES trong .env):
      nhận mọi kho đã có trên Google của API key;
    - thêm tài liệu có trên kho mà bảng chưa có (ví dụ nạp ở bước 0);
    - bỏ tài liệu đã sẵn sàng mà không còn trên kho nào (xóa thẳng trên Google), để trang
      Tài liệu không báo "Sẵn sàng" cho tệp không còn được tìm;
    - ghi kho cho tài liệu cũ chưa có (trước khi có nhiều kho);
    - đánh dấu failed các tài liệu kẹt ở processing do api khởi động lại giữa chừng.
    Đọc Google lỗi thì báo lỗi và không đổi gì (không xóa nhầm)."""
    async with SessionLocal() as session:
        if await session.scalar(select(Store.id).limit(1)) is None:
            for name, display_name in await file_search.list_project_stores():
                logger.info("nhận kho đã có trên Google: %s", display_name)
                session.add(Store(name=name, display_name=display_name))
            await session.commit()
        store_names = list((await session.scalars(select(Store.name))).all())
    store_docs = await file_search.list_documents(store_names)
    found = {d.name for d in store_docs}
    async with SessionLocal() as session:
        gone = await session.scalars(
            select(Document).where(
                Document.status == "ready", Document.gemini_document_name.not_in(found)
            )
        )
        for doc in gone:
            logger.info("bỏ tài liệu không còn trên kho nào: %s", doc.display_name)
            await session.delete(doc)
        known = set((await session.scalars(select(Document.gemini_document_name))).all())
        no_store = await session.scalars(
            select(Document).where(
                Document.store.is_(None), Document.gemini_document_name.is_not(None)
            )
        )
        for doc in no_store:
            doc.store = file_search.store_of(doc.gemini_document_name)
        for d in store_docs:
            if d.name not in known:
                session.add(
                    Document(
                        display_name=d.display_name,
                        topic=d.topic,
                        store=d.store,
                        gemini_document_name=d.name,
                        size_bytes=d.size_bytes,
                        status="ready",
                    )
                )
        stuck = await session.scalars(select(Document).where(Document.status == "processing"))
        for doc in stuck:
            doc.status = "failed"
        await session.commit()
