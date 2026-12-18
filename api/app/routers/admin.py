"""Route trang Quản trị hệ thống (docs/ke-hoach-dang-nhap-phan-quyen.md mục 2, 8.4).

Tài khoản (admin chính: mọi tài khoản; admin workspace: người trong workspace mình):
GET    /api/admin/users                   danh sách (?q= tìm, ?workspace_id= lọc, chỉ admin chính)
POST   /api/admin/users                   tạo tài khoản với mật khẩu tạm
PATCH  /api/admin/users/{id}              đổi tên, khóa/mở, đưa ra khỏi workspace;
                                          chuyển workspace và cấp/bỏ quyền admin: chỉ admin chính
POST   /api/admin/users/{id}/password     đặt lại mật khẩu (phải đổi ở lần đăng nhập sau)
DELETE /api/admin/users/{id}              xóa tài khoản (chỉ admin chính)

Workspace, kho chưa gán (chỉ admin chính):
GET/POST /api/admin/workspaces, PATCH/DELETE /api/admin/workspaces/{id}?confirm_name=
         (PATCH có is_demo: bật kho mẫu cho khách dùng thử)
GET    /api/admin/stores/unassigned       kho có trên Google chưa thuộc workspace nào
POST   /api/admin/stores/{id}/assign      gán kho (kèm tài liệu) cho một workspace
DELETE /api/admin/stores/{id}             xóa kho chưa gán trên Google

Nhật ký: GET /api/admin/audit (admin chính: tất cả; admin workspace: workspace mình)

Các route này làm việc trên nhiều người, nhiều workspace nên dùng kết nối chủ bảng (OwnerSession,
bỏ qua RLS); quyền được kiểm bằng code ở đây và bằng test ma trận quyền (tests/test_admin.py).
Tài khoản ngoài phạm vi của người hỏi trả 404 như không tồn tại (OWASP IDOR, Multi-Tenant).
"""

import logging
import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    PLATFORM_ADMIN,
    AnyAdmin,
    PlatformAdmin,
    Principal,
    audit,
    aware,
    revoke_sessions,
    role_of,
    utcnow,
)
from app.db import OwnerSession
from app.models import AuditLog, Conversation, Document, Store, User, Workspace
from app.passwords import hash_password, password_problem
from app.schemas import (
    AuditOut,
    PasswordResetIn,
    StoreAssignIn,
    UnassignedStoreOut,
    UserCreate,
    UserOut,
    UserUpdate,
    WorkspaceCreate,
    WorkspaceOut,
    WorkspaceRef,
    WorkspaceUpdate,
)
from app.services import file_search

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["admin"])

NOT_FOUND_USER = "Không tìm thấy tài khoản."
NOT_FOUND_WORKSPACE = "Không tìm thấy workspace."
FORBIDDEN = "Bạn không có quyền làm việc này với tài khoản này."


async def owner_session() -> AsyncIterator[AsyncSession]:
    async with OwnerSession() as session:
        yield session


OwnerDep = Annotated[AsyncSession, Depends(owner_session)]


# --- Quyền trên tài khoản ---


def can_see(actor: Principal, target: User) -> bool:
    """Admin chính thấy mọi tài khoản; admin workspace chỉ thấy người trong workspace mình."""
    if actor.role == PLATFORM_ADMIN:
        return True
    return actor.workspace_id is not None and target.workspace_id == actor.workspace_id


def can_manage(actor: Principal, target: User) -> bool:
    """Được khóa, đổi tên, đặt lại mật khẩu, đưa ra khỏi workspace.
    Không ai quản lý admin chính hay chính mình qua đây; admin workspace chỉ quản lý nhân viên
    (không đụng tới admin khác, kể cả cùng workspace)."""
    if target.is_platform_admin or target.id == actor.user.id:
        return False
    if actor.role == PLATFORM_ADMIN:
        return True
    return can_see(actor, target) and target.workspace_role == "member"


async def visible_user(db: AsyncSession, actor: Principal, user_id: uuid.UUID) -> User:
    user = await db.get(User, user_id)
    if user is None or not can_see(actor, user):
        raise HTTPException(status_code=404, detail=NOT_FOUND_USER)
    return user


async def workspace_names(db: AsyncSession) -> dict[uuid.UUID, Workspace]:
    return {w.id: w for w in (await db.scalars(select(Workspace))).all()}


def user_out(user: User, workspaces: dict[uuid.UUID, Workspace]) -> UserOut:
    workspace = workspaces.get(user.workspace_id) if user.workspace_id else None
    locked = user.locked_until is not None and aware(user.locked_until) > utcnow()
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=role_of(user),
        workspace=WorkspaceRef.model_validate(workspace) if workspace else None,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        locked=locked,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


async def leave_workspace(db: AsyncSession, user: User) -> None:
    """Rời workspace: xóa hội thoại của người này trong workspace cũ (câu trả lời chứa dữ liệu
    cửa hàng, không mang sang nơi khác), bỏ vai, đăng xuất mọi máy."""
    if user.workspace_id is not None:
        await db.execute(
            delete(Conversation).where(
                Conversation.user_id == user.id, Conversation.workspace_id == user.workspace_id
            )
        )
    user.workspace_id = None
    user.workspace_role = None
    await revoke_sessions(db, user.id)


@router.get("/users", response_model=list[UserOut])
async def list_users(
    actor: AnyAdmin, db: OwnerDep, q: str | None = None, workspace_id: uuid.UUID | None = None
):
    # Khách dùng thử tự tạo, tự xóa: không hiện trong danh sách quản trị
    stmt = (
        select(User)
        .where(User.is_guest.is_(False))
        .order_by(User.is_platform_admin.desc(), User.created_at)
    )
    if actor.role != PLATFORM_ADMIN:
        stmt = stmt.where(User.workspace_id == actor.workspace_id)
    elif workspace_id is not None:
        stmt = stmt.where(User.workspace_id == workspace_id)
    if q and q.strip():
        pattern = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(User.username).like(pattern), func.lower(User.display_name).like(pattern)
            )
        )
    workspaces = await workspace_names(db)
    return [user_out(u, workspaces) for u in (await db.scalars(stmt)).all()]


@router.post("/users", response_model=UserOut, status_code=201)
async def create_user(body: UserCreate, actor: AnyAdmin, db: OwnerDep):
    # Admin workspace luôn tạo trong workspace mình, bỏ qua workspace_id gửi lên
    if actor.role == PLATFORM_ADMIN:
        workspace = await db.get(Workspace, body.workspace_id) if body.workspace_id else None
        if body.workspace_id and workspace is None:
            raise HTTPException(status_code=404, detail=NOT_FOUND_WORKSPACE)
    else:
        workspace = await db.get(Workspace, actor.workspace_id)
    username = body.username.lower()
    if await db.scalar(select(User.id).where(User.username == username)):
        raise HTTPException(status_code=409, detail="Tên đăng nhập này đã có người dùng.")
    display_name = body.display_name.strip()
    if problem := password_problem(body.password, username, display_name):
        raise HTTPException(status_code=400, detail=problem)
    user = User(
        username=username,
        display_name=display_name,
        password_hash=hash_password(body.password),
        workspace_id=workspace.id if workspace else None,
        workspace_role="member" if workspace else None,
        must_change_password=True,
    )
    db.add(user)
    audit(db, actor, "tao_tai_khoan", username, workspace)
    await db.commit()
    return user_out(user, await workspace_names(db))


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: uuid.UUID, body: UserUpdate, actor: AnyAdmin, db: OwnerDep):
    user = await visible_user(db, actor, user_id)
    if not can_manage(actor, user):
        raise HTTPException(status_code=403, detail=FORBIDDEN)
    is_platform = actor.role == PLATFORM_ADMIN
    old_workspace = await db.get(Workspace, user.workspace_id) if user.workspace_id else None

    if body.display_name is not None:
        user.display_name = body.display_name.strip() or user.display_name
    if body.is_active is not None and body.is_active != user.is_active:
        user.is_active = body.is_active
        if body.is_active:
            user.locked_until, user.failed_logins = None, 0
        else:
            await revoke_sessions(db, user.id)
        action = "mo_khoa_tai_khoan" if body.is_active else "khoa_tai_khoan"
        audit(db, actor, action, user.username, old_workspace)

    if body.workspace_id is not None and body.workspace_id != user.workspace_id:
        if not is_platform:
            raise HTTPException(status_code=403, detail="Chỉ admin chính được chuyển workspace.")
        target = await db.get(Workspace, body.workspace_id)
        if target is None:
            raise HTTPException(status_code=404, detail=NOT_FOUND_WORKSPACE)
        await leave_workspace(db, user)
        user.workspace_id, user.workspace_role = target.id, "member"
        audit(
            db,
            actor,
            "dua_vao_workspace",
            user.username,
            target,
            tu=getattr(old_workspace, "name", None),
        )
    elif body.remove_from_workspace and user.workspace_id is not None:
        await leave_workspace(db, user)
        audit(db, actor, "dua_ra_khoi_workspace", user.username, old_workspace)

    if body.workspace_role is not None and body.workspace_role != user.workspace_role:
        if not is_platform:
            raise HTTPException(
                status_code=403, detail="Chỉ admin chính được cấp hay bỏ quyền admin."
            )
        if user.workspace_id is None:
            raise HTTPException(
                status_code=400, detail="Đưa tài khoản vào một workspace trước khi cấp quyền."
            )
        user.workspace_role = body.workspace_role
        await revoke_sessions(db, user.id)
        workspace = await db.get(Workspace, user.workspace_id)
        action = "cap_quyen_admin" if body.workspace_role == "admin" else "bo_quyen_admin"
        audit(db, actor, action, user.username, workspace)

    await db.commit()
    return user_out(user, await workspace_names(db))


@router.post("/users/{user_id}/password", status_code=204)
async def reset_password(user_id: uuid.UUID, body: PasswordResetIn, actor: AnyAdmin, db: OwnerDep):
    user = await visible_user(db, actor, user_id)
    if not can_manage(actor, user):
        raise HTTPException(status_code=403, detail=FORBIDDEN)
    if problem := password_problem(body.new_password, user.username, user.display_name):
        raise HTTPException(status_code=400, detail=problem)
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = True
    user.locked_until, user.failed_logins = None, 0
    await revoke_sessions(db, user.id)
    workspace = await db.get(Workspace, user.workspace_id) if user.workspace_id else None
    audit(db, actor, "dat_lai_mat_khau", user.username, workspace)
    await db.commit()
    return Response(status_code=204)


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: uuid.UUID, actor: PlatformAdmin, db: OwnerDep):
    user = await visible_user(db, actor, user_id)
    if not can_manage(actor, user):
        raise HTTPException(status_code=403, detail=FORBIDDEN)
    workspace = await db.get(Workspace, user.workspace_id) if user.workspace_id else None
    audit(db, actor, "xoa_tai_khoan", user.username, workspace)
    # Khóa ngoại ondelete=CASCADE xóa luôn phiên và hội thoại của người này
    await db.delete(user)
    await db.commit()
    return Response(status_code=204)


# --- Workspace ---


async def workspace_out(db: AsyncSession, ws: Workspace) -> WorkspaceOut:
    async def count(stmt) -> int:
        return await db.scalar(stmt) or 0

    users = select(func.count()).select_from(User).where(User.workspace_id == ws.id)
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        is_active=ws.is_active,
        is_demo=ws.is_demo,
        member_count=await count(users),
        admin_count=await count(users.where(User.workspace_role == "admin")),
        store_count=await count(
            select(func.count()).select_from(Store).where(Store.workspace_id == ws.id)
        ),
        document_count=await count(
            select(func.count()).select_from(Document).where(Document.workspace_id == ws.id)
        ),
        created_at=ws.created_at,
    )


async def get_workspace(db: AsyncSession, workspace_id: uuid.UUID) -> Workspace:
    ws = await db.get(Workspace, workspace_id)
    # Cửa hàng của khách dùng thử không quản trị được (tự xóa khi khách lâu không dùng)
    if ws is None or ws.is_guest:
        raise HTTPException(status_code=404, detail=NOT_FOUND_WORKSPACE)
    return ws


async def name_taken(db: AsyncSession, name: str, except_id: uuid.UUID | None = None) -> bool:
    stmt = select(Workspace.id).where(func.lower(Workspace.name) == name.lower())
    if except_id is not None:
        stmt = stmt.where(Workspace.id != except_id)
    return await db.scalar(stmt) is not None


@router.get("/workspaces", response_model=list[WorkspaceOut])
async def list_workspaces(_: PlatformAdmin, db: OwnerDep):
    rows = (
        await db.scalars(
            select(Workspace).where(Workspace.is_guest.is_(False)).order_by(Workspace.created_at)
        )
    ).all()
    return [await workspace_out(db, ws) for ws in rows]


@router.post("/workspaces", response_model=WorkspaceOut, status_code=201)
async def create_workspace(body: WorkspaceCreate, actor: PlatformAdmin, db: OwnerDep):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Tên workspace trống.")
    if await name_taken(db, name):
        raise HTTPException(status_code=409, detail="Đã có workspace tên này.")
    ws = Workspace(name=name)
    db.add(ws)
    await db.flush()
    audit(db, actor, "tao_workspace", name, ws)
    await db.commit()
    return await workspace_out(db, ws)


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceOut)
async def update_workspace(
    workspace_id: uuid.UUID, body: WorkspaceUpdate, actor: PlatformAdmin, db: OwnerDep
):
    ws = await get_workspace(db, workspace_id)
    if body.name is not None and body.name.strip() and body.name.strip() != ws.name:
        if await name_taken(db, body.name.strip(), ws.id):
            raise HTTPException(status_code=409, detail="Đã có workspace tên này.")
        audit(db, actor, "doi_ten_workspace", body.name.strip(), ws, ten_cu=ws.name)
        ws.name = body.name.strip()
    if body.is_active is not None and body.is_active != ws.is_active:
        ws.is_active = body.is_active
        audit(db, actor, "mo_workspace" if body.is_active else "tam_dung_workspace", ws.name, ws)
    if body.is_demo is not None and body.is_demo != ws.is_demo:
        # Kho đang bật của cửa hàng mẫu: khách dùng thử hỏi được (chỉ đọc)
        ws.is_demo = body.is_demo
        audit(db, actor, "bat_kho_mau" if body.is_demo else "tat_kho_mau", ws.name, ws)
    await db.commit()
    return await workspace_out(db, ws)


@router.delete("/workspaces/{workspace_id}", status_code=204)
async def delete_workspace(
    workspace_id: uuid.UUID, confirm_name: str, actor: PlatformAdmin, db: OwnerDep
):
    """Xóa workspace: xóa kho trên Google (kèm tài liệu), rồi xóa workspace; khóa ngoại xóa luôn
    kho, tài liệu, hội thoại trong bảng. Thành viên thành tài khoản thường, bị đăng xuất."""
    ws = await get_workspace(db, workspace_id)
    if confirm_name.strip() != ws.name:
        raise HTTPException(status_code=400, detail="Tên xác nhận không khớp tên workspace.")
    for store in (await db.scalars(select(Store).where(Store.workspace_id == ws.id))).all():
        try:
            await file_search.delete_store(store.name)
        except Exception as e:
            logger.exception("xóa kho %s trên Google thất bại", store.name)
            raise HTTPException(
                status_code=502, detail="Không xóa được kho trên Google, thử lại sau."
            ) from e
    for member in (await db.scalars(select(User).where(User.workspace_id == ws.id))).all():
        member.workspace_id, member.workspace_role = None, None
        await revoke_sessions(db, member.id)
    audit(db, actor, "xoa_workspace", ws.name, ws)
    await db.delete(ws)
    await db.commit()
    return Response(status_code=204)


# --- Kho chưa gán ---


@router.get("/stores/unassigned", response_model=list[UnassignedStoreOut])
async def unassigned_stores(_: PlatformAdmin, db: OwnerDep):
    stores = (
        await db.scalars(
            select(Store).where(Store.workspace_id.is_(None)).order_by(Store.created_at)
        )
    ).all()
    result = []
    for s in stores:
        count = await db.scalar(
            select(func.count()).select_from(Document).where(Document.store == s.name)
        )
        result.append(
            UnassignedStoreOut.model_validate(s).model_copy(update={"document_count": count or 0})
        )
    return result


async def unassigned_store(db: AsyncSession, store_id: uuid.UUID) -> Store:
    store = await db.get(Store, store_id)
    if store is None or store.workspace_id is not None:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho chưa gán.")
    return store


@router.post("/stores/{store_id}/assign", status_code=204)
async def assign_store(
    store_id: uuid.UUID, body: StoreAssignIn, actor: PlatformAdmin, db: OwnerDep
):
    store = await unassigned_store(db, store_id)
    ws = await get_workspace(db, body.workspace_id)
    store.workspace_id = ws.id
    for doc in (await db.scalars(select(Document).where(Document.store == store.name))).all():
        doc.workspace_id = ws.id
    audit(db, actor, "gan_kho", store.display_name, ws)
    await db.commit()
    return Response(status_code=204)


@router.delete("/stores/{store_id}", status_code=204)
async def delete_unassigned_store(store_id: uuid.UUID, actor: PlatformAdmin, db: OwnerDep):
    store = await unassigned_store(db, store_id)
    try:
        await file_search.delete_store(store.name)
    except Exception as e:
        logger.exception("xóa kho chưa gán trên Google thất bại")
        raise HTTPException(status_code=502, detail="Không xóa được kho trên Google.") from e
    await db.execute(delete(Document).where(Document.store == store.name))
    audit(db, actor, "xoa_kho_chua_gan", store.display_name)
    await db.delete(store)
    await db.commit()
    return Response(status_code=204)


# --- Nhật ký ---


@router.get("/audit", response_model=list[AuditOut])
async def list_audit(actor: AnyAdmin, db: OwnerDep, limit: int = 200):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(max(limit, 1), 500))
    if actor.role != PLATFORM_ADMIN:
        stmt = stmt.where(AuditLog.workspace_id == actor.workspace_id)
    return (await db.scalars(stmt)).all()
