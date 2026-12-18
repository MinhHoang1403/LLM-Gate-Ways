"""Route đăng ký, đăng nhập, đăng xuất, đổi mật khẩu.

GET  /api/auth/me          người đang đăng nhập (user None nếu chưa), mã chống CSRF, giới hạn câu
POST /api/auth/guest       chưa đăng nhập: tạo khách dùng thử (cửa hàng riêng) và vào luôn
POST /api/auth/register    tự đăng ký tài khoản thường rồi đăng nhập luôn
POST /api/auth/login       đăng nhập {username, password, remember}
POST /api/auth/logout      đăng xuất (xóa phiên trên máy chủ)
POST /api/auth/password    đổi mật khẩu của mình (phải nhập mật khẩu hiện tại)
PUT  /api/auth/workspace   admin chính chọn workspace đang làm việc

Theo OWASP Authentication Cheat Sheet: một câu báo lỗi chung cho mọi trường hợp đăng nhập sai,
khóa tạm theo tài khoản khi sai nhiều lần liên tiếp, đổi mật khẩu phải nhập mật khẩu cũ.
Xem docs/ke-hoach-dang-nhap-phan-quyen.md mục 4.
"""

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select

from app.auth import (
    PLATFORM_ADMIN,
    CurrentUser,
    OptionalUser,
    Principal,
    audit,
    aware,
    clear_cookie,
    revoke_sessions,
    role_of,
    start_session,
    utcnow,
)
from app.config import get_settings
from app.db import SessionDep, SessionLocal, set_scope
from app.models import User, UserSession, Workspace
from app.passwords import hash_password, password_problem, verify_or_dummy, verify_password
from app.rate_limit import SlidingWindow
from app.schemas import (
    ActiveWorkspaceIn,
    GuestInfo,
    LoginIn,
    MeOut,
    MeUser,
    PasswordChangeIn,
    RegisterIn,
    WorkspaceRef,
)
from app.services import guests, usage

router = APIRouter(prefix="/api/auth", tags=["auth"])

_settings = get_settings()
LOGIN_FAILURES = SlidingWindow(_settings.login_failures_per_ip_hour, 3600)
REGISTRATIONS = SlidingWindow(_settings.registrations_per_ip_hour, 3600)
GUESTS = SlidingWindow(_settings.guests_per_ip_hour, 3600)

LOGIN_FAILED = (
    "Tên đăng nhập hoặc mật khẩu không đúng. "
    "Sai nhiều lần liên tiếp thì tài khoản bị khóa tạm {minutes} phút."
)
TOO_MANY = "Thử quá nhiều lần từ máy này. Đợi một lúc rồi thử lại."


def client_ip(request: Request) -> str:
    # uvicorn chạy với --proxy-headers nên đây là IP thật do Caddy chuyển qua X-Forwarded-For
    return request.client.host if request.client else "unknown"


async def build_me(principal: Principal | None) -> MeOut:
    settings = get_settings()
    base = {
        "allow_registration": settings.allow_registration,
        "password_min_length": settings.password_min_length,
        "allow_guests": settings.allow_guests,
    }
    if principal is None:
        return MeOut(**base)
    async with SessionLocal() as session:
        set_scope(session, principal.scope)
        used = await usage.daily_used(session, principal)
    user = principal.user
    return MeOut(
        **base,
        user=MeUser(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=principal.role,
            must_change_password=user.must_change_password,
        ),
        workspace=WorkspaceRef.model_validate(principal.workspace) if principal.workspace else None,
        workspace_suspended=principal.workspace_suspended,
        csrf_token=principal.session.csrf_token,
        daily_used=used,
        daily_limit=usage.daily_limit(principal),
        # Câu gợi ý viết theo kho mẫu: cho khách (hỏi kho mẫu) và người của chính cửa hàng mẫu
        sample_questions=await guests.sample_questions()
        if principal.is_guest or (principal.workspace and principal.workspace.is_demo)
        else [],
        guest=guest_info() if principal.is_guest else None,
    )


def guest_info() -> GuestInfo:
    settings = get_settings()
    return GuestInfo(
        retention_days=settings.guest_retention_days,
        max_stores=settings.guest_max_stores,
        max_files=settings.guest_max_files,
        max_file_mb=settings.guest_max_file_mb,
    )


async def principal_after_login(db, user: User, row: UserSession) -> Principal:
    """Principal của phiên vừa tạo (để trả /me ngay sau đăng nhập, đăng ký, đổi mật khẩu).
    Admin chính làm việc ở workspace đã chọn trong phiên (giữ lại khi đổi mật khẩu)."""
    role = role_of(user)
    workspace_id = row.active_workspace_id if role == PLATFORM_ADMIN else user.workspace_id
    workspace = await db.get(Workspace, workspace_id) if workspace_id else None
    suspended = workspace is not None and not workspace.is_active and role != PLATFORM_ADMIN
    return Principal(user, row, role, None if suspended else workspace, suspended)


@router.get("/me", response_model=MeOut)
async def me(principal: OptionalUser):
    return await build_me(principal)


@router.post("/guest", response_model=MeOut, status_code=201)
async def start_guest(
    request: Request, response: Response, db: SessionDep, principal: OptionalUser
):
    """Người chưa đăng nhập bắt đầu dùng thử: tạo khách với cửa hàng riêng, phiên dài như "Ghi nhớ"
    để quay lại vẫn thấy tài liệu của mình (tới khi bị dọn vì lâu không dùng)."""
    if principal is not None:
        return await build_me(principal)
    if not get_settings().allow_guests:
        raise HTTPException(status_code=403, detail="Hệ thống đang tắt chế độ dùng thử.")
    ip = client_ip(request)
    if GUESTS.blocked(ip):
        raise HTTPException(status_code=429, detail=TOO_MANY)
    GUESTS.hit(ip)
    user = await guests.create_guest(db)
    row = await start_session(db, user, True, response)
    await db.commit()
    return await build_me(await principal_after_login(db, user, row))


@router.post("/register", response_model=MeOut, status_code=201)
async def register(body: RegisterIn, request: Request, response: Response, db: SessionDep):
    settings = get_settings()
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Hệ thống đang tắt đăng ký tự do.")
    ip = client_ip(request)
    if REGISTRATIONS.blocked(ip):
        raise HTTPException(status_code=429, detail=TOO_MANY)
    username = body.username.lower()
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="Tên hiển thị trống.")
    if problem := password_problem(body.password, username, display_name):
        raise HTTPException(status_code=400, detail=problem)
    # Đăng ký tự chọn tên nên không tránh được việc báo tên đã có; bù lại bằng giới hạn theo IP.
    if await db.scalar(select(User.id).where(User.username == username)):
        raise HTTPException(status_code=409, detail="Tên đăng nhập này đã có người dùng.")
    REGISTRATIONS.hit(ip)
    user = User(
        username=username,
        display_name=display_name,
        password_hash=hash_password(body.password),
        last_login_at=utcnow(),
    )
    db.add(user)
    await db.flush()
    row = await start_session(db, user, body.remember, response)
    await db.commit()
    return await build_me(await principal_after_login(db, user, row))


@router.post("/login", response_model=MeOut)
async def login(body: LoginIn, request: Request, response: Response, db: SessionDep):
    settings = get_settings()
    ip = client_ip(request)
    if LOGIN_FAILURES.blocked(ip):
        raise HTTPException(status_code=429, detail=TOO_MANY)
    user = await db.scalar(select(User).where(User.username == body.username.strip().lower()))
    now = utcnow()
    ok = verify_or_dummy(body.password, user.password_hash if user else None)
    locked = user is not None and user.locked_until is not None and aware(user.locked_until) > now
    # Khách dùng thử không đăng nhập lại được (không có mật khẩu dùng được)
    if user is not None and user.is_guest:
        ok = False
    if not ok or locked or (user is not None and not user.is_active):
        LOGIN_FAILURES.hit(ip)
        if user is not None and not ok and not locked:
            user.failed_logins += 1
            if user.failed_logins >= settings.login_max_failures:
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                user.failed_logins = 0
                audit(db, None, "khoa_tam_dang_nhap", user.username)
            await db.commit()
        # Một câu chung: không lộ tài khoản có tồn tại, bị khóa hay sai mật khẩu
        raise HTTPException(
            status_code=401, detail=LOGIN_FAILED.format(minutes=settings.login_lock_minutes)
        )
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = now
    row = await start_session(db, user, body.remember, response)
    await db.commit()
    return await build_me(await principal_after_login(db, user, row))


@router.post("/logout", status_code=204)
async def logout(principal: OptionalUser, db: SessionDep):
    """Xóa phiên trên máy chủ (không chỉ xóa cookie) theo OWASP Session Management."""
    if principal is not None:
        await db.delete(principal.session)
        await db.commit()
    result = Response(status_code=204)
    clear_cookie(result)
    return result


@router.post("/password", response_model=MeOut)
async def change_password(
    body: PasswordChangeIn, principal: CurrentUser, response: Response, db: SessionDep
):
    user = principal.user
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng.")
    if body.new_password == body.current_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu hiện tại.")
    if problem := password_problem(body.new_password, user.username, user.display_name):
        raise HTTPException(status_code=400, detail=problem)
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    # Đăng xuất mọi máy khác và cấp phiên mới cho máy này (OWASP Session Management)
    await revoke_sessions(db, user.id)
    row = await start_session(db, user, principal.session.remember, response)
    row.active_workspace_id = principal.session.active_workspace_id
    audit(db, principal, "doi_mat_khau", user.username, principal.workspace)
    await db.commit()
    return await build_me(await principal_after_login(db, user, row))


@router.put("/workspace", response_model=MeOut)
async def choose_workspace(body: ActiveWorkspaceIn, principal: CurrentUser, db: SessionDep):
    if principal.role != PLATFORM_ADMIN:
        raise HTTPException(status_code=403, detail="Chỉ admin chính được chọn workspace.")
    workspace = None
    if body.workspace_id is not None:
        workspace = await db.get(Workspace, body.workspace_id)
        if workspace is None or workspace.is_guest:
            raise HTTPException(status_code=404, detail="Không tìm thấy workspace.")
    row = principal.session
    row.active_workspace_id = workspace.id if workspace else None
    await db.commit()
    principal.session = row
    principal.workspace = workspace
    return await build_me(principal)
