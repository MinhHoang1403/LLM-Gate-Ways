"""Phiên đăng nhập, người đang đăng nhập và các dependency kiểm quyền.

Việc của file này (docs/ke-hoach-dang-nhap-phan-quyen.md mục 2–4):
- tạo/thu hồi phiên: mã 256 bit ngẫu nhiên trong cookie HttpOnly, cơ sở dữ liệu chỉ lưu SHA-256;
- `load_principal`: từ cookie tìm phiên, đọc lại tài khoản ở MỌI yêu cầu, nên khóa tài khoản,
  đổi vai, đổi workspace có hiệu lực ngay; workspace luôn lấy từ phiên, không tin trình duyệt;
- dependency `CurrentUser`, `WorkspaceUser`, `WorkspaceAdmin`, `PlatformAdmin`: mặc định từ chối,
  kiểm ở mọi route (OWASP Authorization Cheat Sheet);
- `ScopedSessionDep`: session cơ sở dữ liệu gắn phạm vi người dùng/workspace cho RLS (app/db.py);
- kiểm mã chống CSRF (header X-CSRF-Token) ở mọi yêu cầu sửa dữ liệu
  (OWASP CSRF Prevention: synchronizer token cho ứng dụng có phiên phía máy chủ).

Nguồn:
- https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html
- Cookie: https://starlette.dev/responses/ (set_cookie: httponly, samesite, secure, max_age)
"""

import hashlib
import hmac
import secrets
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import Scope, SessionDep, SessionLocal, set_scope
from app.models import AuditLog, User, UserSession, Workspace

# Vai suy ra từ cột của bảng users
PLATFORM_ADMIN = "platform_admin"
WORKSPACE_ADMIN = "workspace_admin"
MEMBER = "member"
USER = "user"
# Khách dùng thử: toàn quyền trong cửa hàng riêng của mình, không vào được trang Quản trị
GUEST = "guest"

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Chỉ ghi lại lần dùng cuối khi đã cách lần trước ngần này, đỡ ghi cơ sở dữ liệu mỗi yêu cầu
TOUCH_EVERY = timedelta(minutes=5)

NEED_LOGIN = "Bạn cần đăng nhập."
NEED_PASSWORD_CHANGE = "Bạn cần đổi mật khẩu trước khi tiếp tục."
NO_PERMISSION = "Bạn không có quyền làm việc này."


def utcnow() -> datetime:
    return datetime.now(UTC)


def aware(value: datetime) -> datetime:
    """SQLite (khi test) trả thời gian không kèm múi giờ; coi là UTC như lúc ghi."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def role_of(user: User) -> str:
    if user.is_platform_admin:
        return PLATFORM_ADMIN
    if user.is_guest:
        return GUEST
    if user.workspace_id is None:
        return USER
    return WORKSPACE_ADMIN if user.workspace_role == "admin" else MEMBER


@dataclass
class Principal:
    """Người đang đăng nhập và workspace đang làm việc (đã kiểm tra, còn hoạt động)."""

    user: User
    session: UserSession
    role: str
    workspace: Workspace | None
    # Workspace của người này đang bị tạm dừng (để giao diện báo đúng lý do)
    workspace_suspended: bool = False

    @property
    def workspace_id(self) -> uuid.UUID | None:
        return self.workspace.id if self.workspace else None

    @property
    def is_admin(self) -> bool:
        """Toàn quyền với kho, tài liệu của workspace đang làm việc. Khách là admin cửa hàng riêng
        của mình; trang Quản trị (tài khoản, cửa hàng) kiểm vai riêng nên khách không vào được."""
        return self.role in (PLATFORM_ADMIN, WORKSPACE_ADMIN, GUEST)

    @property
    def is_guest(self) -> bool:
        return self.role == GUEST

    @property
    def scope(self) -> Scope:
        return Scope(user_id=self.user.id, workspace_id=self.workspace_id)


# --- Phiên ---


def _cookie_args() -> dict[str, Any]:
    settings = get_settings()
    # Không đặt Domain, Path=/ (OWASP). SameSite=Lax: Strict làm người bấm link từ trang khác
    # thấy mình chưa đăng nhập; CSRF đã chặn bằng mã riêng và kiểm Sec-Fetch-Site/Origin.
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.cookie_secure,
        "path": "/",
    }


async def start_session(
    db: AsyncSession, user: User, remember: bool, response: Response
) -> UserSession:
    """Tạo phiên mới (luôn mã mới khi đăng nhập, chống cố định phiên) và đặt cookie."""
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    now = utcnow()
    lifetime = (
        timedelta(days=settings.remember_days)
        if remember
        else timedelta(hours=settings.session_hours)
    )
    row = UserSession(
        user_id=user.id,
        token_hash=hash_token(token),
        csrf_token=secrets.token_urlsafe(32),
        remember=remember,
        created_at=now,
        expires_at=now + lifetime,
        last_seen_at=now,
    )
    db.add(row)
    # Không "Ghi nhớ": cookie mất khi đóng trình duyệt (không đặt max_age)
    max_age = int(lifetime.total_seconds()) if remember else None
    response.set_cookie(settings.cookie_name, token, max_age=max_age, **_cookie_args())
    return row


def clear_cookie(response: Response) -> None:
    response.delete_cookie(get_settings().cookie_name, **_cookie_args())


async def revoke_sessions(
    db: AsyncSession, user_id: uuid.UUID, keep: uuid.UUID | None = None
) -> None:
    """Thu hồi mọi phiên của một người (trừ `keep`): khi khóa, đổi vai, đổi workspace,
    đặt lại hay đổi mật khẩu (OWASP: cấp phiên mới khi quyền thay đổi)."""
    stmt = delete(UserSession).where(UserSession.user_id == user_id)
    if keep is not None:
        stmt = stmt.where(UserSession.id != keep)
    await db.execute(stmt)


def _expired(row: UserSession, now: datetime) -> bool:
    if aware(row.expires_at) <= now:
        return True
    idle = timedelta(days=get_settings().remember_idle_days)
    return row.remember and aware(row.last_seen_at) + idle <= now


async def load_principal(request: Request, db: AsyncSession) -> Principal | None:
    token = request.cookies.get(get_settings().cookie_name)
    if not token:
        return None
    row = await db.scalar(select(UserSession).where(UserSession.token_hash == hash_token(token)))
    if row is None:
        return None
    now = utcnow()
    user = await db.get(User, row.user_id)
    if user is None or not user.is_active or _expired(row, now):
        await db.delete(row)
        await db.commit()
        return None
    if aware(row.last_seen_at) + TOUCH_EVERY <= now:
        row.last_seen_at = now
        await db.commit()

    role = role_of(user)
    workspace_id = row.active_workspace_id if role == PLATFORM_ADMIN else user.workspace_id
    workspace = await db.get(Workspace, workspace_id) if workspace_id else None
    suspended = False
    if workspace is not None and not workspace.is_active and role != PLATFORM_ADMIN:
        workspace, suspended = None, True
    return Principal(user, row, role, workspace, suspended)


# --- Dependency kiểm quyền ---


async def optional_principal(request: Request, db: SessionDep) -> Principal | None:
    return await load_principal(request, db)


async def current_principal(request: Request, db: SessionDep) -> Principal:
    principal = await load_principal(request, db)
    if principal is None:
        raise HTTPException(status_code=401, detail=NEED_LOGIN)
    if request.method in UNSAFE_METHODS:
        sent = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(sent, principal.session.csrf_token):
            raise HTTPException(
                status_code=403, detail="Phiên làm việc không hợp lệ, tải lại trang."
            )
    if principal.user.must_change_password and not request.url.path.startswith("/api/auth/"):
        raise HTTPException(status_code=403, detail=NEED_PASSWORD_CHANGE)
    return principal


CurrentUser = Annotated[Principal, Depends(current_principal)]
OptionalUser = Annotated[Principal | None, Depends(optional_principal)]


def no_workspace_message(principal: Principal) -> str:
    if principal.role == PLATFORM_ADMIN:
        return "Chọn workspace để làm việc với kho và tài liệu."
    if principal.workspace_suspended:
        return "Cửa hàng của bạn đang tạm dừng. Liên hệ admin chính."
    return "Tài khoản chưa thuộc cửa hàng nào. Liên hệ admin để được thêm vào."


async def workspace_principal(principal: CurrentUser) -> Principal:
    if principal.workspace is None:
        raise HTTPException(status_code=403, detail=no_workspace_message(principal))
    return principal


WorkspaceUser = Annotated[Principal, Depends(workspace_principal)]


async def workspace_admin_principal(principal: WorkspaceUser) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status_code=403, detail=NO_PERMISSION)
    return principal


WorkspaceAdmin = Annotated[Principal, Depends(workspace_admin_principal)]


async def admin_principal(principal: CurrentUser) -> Principal:
    """Admin chính, hoặc admin workspace của một workspace còn hoạt động."""
    if principal.role == PLATFORM_ADMIN or (
        principal.role == WORKSPACE_ADMIN and principal.workspace is not None
    ):
        return principal
    raise HTTPException(status_code=403, detail=NO_PERMISSION)


AnyAdmin = Annotated[Principal, Depends(admin_principal)]


async def platform_admin_principal(principal: CurrentUser) -> Principal:
    if principal.role != PLATFORM_ADMIN:
        raise HTTPException(status_code=403, detail=NO_PERMISSION)
    return principal


PlatformAdmin = Annotated[Principal, Depends(platform_admin_principal)]


async def scoped_session(principal: CurrentUser) -> AsyncIterator[AsyncSession]:
    """Session gắn phạm vi của người đang đăng nhập: RLS chỉ cho thấy dữ liệu của họ."""
    async with SessionLocal() as session:
        set_scope(session, principal.scope)
        yield session


ScopedSessionDep = Annotated[AsyncSession, Depends(scoped_session)]


# --- Nhật ký thao tác ---


def audit(
    db: AsyncSession,
    actor: Principal | None,
    action: str,
    target: str | None = None,
    workspace: Workspace | None = None,
    **detail: Any,
) -> None:
    """Thêm một dòng nhật ký vào session (commit cùng thay đổi). Không ghi mật khẩu hay mã phiên.
    Khách dùng thử chỉ thao tác trong cửa hàng thử của mình (tự xóa sau vài ngày): không ghi, kẻo
    nhiều khách làm ngập nhật ký của admin chính."""
    if actor is not None and actor.is_guest:
        return
    db.add(
        AuditLog(
            actor_id=actor.user.id if actor else None,
            actor_name=actor.user.username if actor else "hệ thống",
            workspace_id=workspace.id if workspace else None,
            workspace_name=workspace.name if workspace else None,
            action=action,
            target=target,
            detail=detail,
        )
    )
