"""Route quản lý tài liệu trong các kho của workspace đang làm việc.

GET    /api/documents        danh sách tài liệu (mọi kho của workspace)
GET    /api/documents/demo   kho mẫu khách hỏi được (chỉ đọc; chỉ khách dùng thử)
POST   /api/documents        tải tài liệu lên (multipart: file, topic tùy chọn, store tùy chọn)
DELETE /api/documents/{id}   xóa tài liệu khỏi kho trên Google và khỏi bảng
Kho do routers/stores.py quản lý.

Tải lên (kế hoạch mục 8.5): ghi bảng với status = processing, trả ngay;
tác vụ nền tải lên Google và chờ xử lý xong rồi đổi sang ready (lỗi thì failed).

Tách dữ liệu (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3): truy vấn lọc theo workspace của phiên
đăng nhập, session gắn phạm vi cho RLS; kho chọn khi nạp phải thuộc workspace đó.
Đồng bộ lúc khởi động là việc của hệ thống nên chạy bằng kết nối chủ bảng (OwnerSession).
"""

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Response, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import ScopedSessionDep, WorkspaceUser, audit
from app.db import OwnerSession
from app.models import Document, Store
from app.schemas import DemoStoreOut, DocumentOut
from app.services import convert, file_search, guests

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# Giới hạn của File Search: 100 MB mỗi file (https://aistudio.google.com/docs/file-search).
MAX_BYTES = 100 * 1024 * 1024


@router.get("", response_model=list[DocumentOut])
async def list_documents(principal: WorkspaceUser, session: ScopedSessionDep):
    result = await session.scalars(
        select(Document)
        .where(Document.workspace_id == principal.workspace_id)
        .order_by(Document.created_at.desc())
    )
    return result.all()


@router.get("/demo", response_model=list[DemoStoreOut])
async def list_demo(principal: WorkspaceUser):
    """Kho mẫu và tài liệu bên trong, cho trang Tài liệu của khách biết đang hỏi được gì."""
    if not principal.is_guest:
        return []
    return [
        DemoStoreOut(display_name=store.display_name, documents=docs)
        for store, docs in await guests.demo_stores()
    ]


async def resolve_store(session: AsyncSession, workspace_id: uuid.UUID, store: str | None) -> str:
    """Kho để nạp: kho đã chọn (phải thuộc workspace) hoặc kho tạo đầu tiên của workspace."""
    stmt = select(Store.name).where(Store.workspace_id == workspace_id)
    if store:
        if await session.scalar(stmt.where(Store.name == store)) is None:
            raise HTTPException(status_code=400, detail="Không tìm thấy kho đã chọn.")
        return store
    first = await session.scalar(stmt.order_by(Store.created_at).limit(1))
    if first is None:
        raise HTTPException(
            status_code=400, detail="Chưa có kho nào. Tạo kho trước rồi nạp tài liệu."
        )
    return first


@router.post("", response_model=DocumentOut, status_code=202)
async def upload_document(
    background: BackgroundTasks,
    file: UploadFile,
    principal: WorkspaceUser,
    session: ScopedSessionDep,
    topic: Annotated[str | None, Form()] = None,
    store: Annotated[str | None, Form()] = None,
):
    filename = file.filename or "tai-lieu"
    # Báo ngay định dạng chưa hỗ trợ, thay vì nạp nền xong mới báo lỗi
    if not convert.is_supported(filename):
        raise HTTPException(
            status_code=400, detail=f"Chưa hỗ trợ định dạng này. Dùng: {convert.SUPPORTED_HINT}."
        )
    target = await resolve_store(session, principal.workspace_id, store)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File trống.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File lớn hơn 100 MB.")
    async with guests.limit_guard(principal):
        await guests.check_upload(session, principal, len(content))
        doc = Document(
            display_name=filename,
            topic=(topic or "").strip() or None,
            store=target,
            workspace_id=principal.workspace_id,
            size_bytes=len(content),
            status="processing",
        )
        session.add(doc)
        audit(session, principal, "nap_tai_lieu", doc.display_name, principal.workspace)
        await session.commit()
    background.add_task(process_upload, doc.id, content)
    return doc


async def process_upload(document_id: uuid.UUID, content: bytes) -> None:
    """Tác vụ nền: tải lên Google, chờ xử lý, cập nhật trạng thái. Chạy sau khi trả lời nên không
    còn phiên người dùng; dùng kết nối chủ bảng với đúng id vừa tạo (đã kiểm quyền ở trên)."""
    async with OwnerSession() as session:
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
async def delete_document(
    document_id: uuid.UUID, principal: WorkspaceUser, session: ScopedSessionDep
):
    doc = await session.scalar(
        select(Document).where(
            Document.id == document_id, Document.workspace_id == principal.workspace_id
        )
    )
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
    audit(session, principal, "xoa_tai_lieu", doc.display_name, principal.workspace)
    await session.delete(doc)
    await session.commit()
    return Response(status_code=204)


async def sync_with_store() -> None:
    """Chạy khi khởi động, để bảng stores và documents khớp với Google:
    - kho có trên Google mà bảng chưa có: thêm vào mục "Chưa gán" (workspace_id NULL), chỉ admin
      chính thấy và gán. KHÔNG tự đưa vào workspace nào, để kho của cửa hàng này không lọt sang
      cửa hàng khác (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3, lớp 4);
    - kho có trong bảng mà Google không còn (xóa trên AI Studio): bỏ khỏi bảng cùng tài liệu.
      Để lại thì chế độ Tài liệu vẫn gửi tên kho đó cho Gemini (lỗi), và đọc danh sách tài liệu
      của kho đó trả 404 làm hỏng cả lần đồng bộ;
    - thêm tài liệu có trên kho mà bảng chưa có, cùng workspace với kho;
    - bỏ tài liệu đã sẵn sàng mà không còn trên kho nào (xóa thẳng trên Google);
    - ghi kho cho tài liệu cũ chưa có (trước khi có nhiều kho);
    - đánh dấu failed các tài liệu kẹt ở processing do api khởi động lại giữa chừng.
    Đọc Google lỗi thì báo lỗi và không đổi gì (không xóa nhầm)."""
    project_stores = await file_search.list_project_stores()
    on_google = {name for name, _ in project_stores}
    async with OwnerSession() as session:
        known_stores = {s.name: s for s in (await session.scalars(select(Store))).all()}
        for name in set(known_stores) - on_google:
            logger.info("bỏ kho không còn trên Google: %s", known_stores[name].display_name)
            await session.execute(delete(Document).where(Document.store == name))
            await session.delete(known_stores.pop(name))
        for name, display_name in project_stores:
            if name not in known_stores:
                logger.info("kho chưa gán workspace: %s", display_name)
                store = Store(name=name, display_name=display_name, workspace_id=None)
                session.add(store)
                known_stores[name] = store
        await session.commit()
    store_docs = await file_search.list_documents(list(known_stores))
    found = {d.name for d in store_docs}
    async with OwnerSession() as session:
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
                        workspace_id=known_stores[d.store].workspace_id,
                        gemini_document_name=d.name,
                        size_bytes=d.size_bytes,
                        status="ready",
                    )
                )
        stuck = await session.scalars(select(Document).where(Document.status == "processing"))
        for doc in stuck:
            doc.status = "failed"
        await session.commit()
