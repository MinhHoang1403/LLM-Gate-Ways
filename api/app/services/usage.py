"""Đếm số câu hỏi trong 24 giờ qua và giới hạn theo vai.

Việc của file này: mọi cửa hàng dùng chung một API key Gemini, nên mỗi người có giới hạn số câu
(docs/ke-hoach-dang-nhap-phan-quyen.md mục 7). Mỗi lần gửi câu hỏi (kể cả Tạo lại) ghi một dòng
vào bảng usage_events; không đếm từ messages vì xóa hội thoại hay bấm Tạo lại sẽ lách được.
Tính theo 24 giờ gần nhất (không theo ngày lịch) để khỏi phụ thuộc múi giờ.
"""

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import GUEST, PLATFORM_ADMIN, USER, Principal, utcnow
from app.config import get_settings
from app.models import UsageEvent


def daily_limit(principal: Principal) -> int | None:
    """Giới hạn số câu mỗi 24 giờ; None = không giới hạn (admin chính hoặc đặt 0)."""
    if principal.role == PLATFORM_ADMIN:
        return None
    settings = get_settings()
    limits = {USER: settings.daily_messages_user, GUEST: settings.daily_messages_guest}
    return limits.get(principal.role, settings.daily_messages_member) or None


async def daily_used(session: AsyncSession, principal: Principal) -> int:
    """Số câu người này đã hỏi trong 24 giờ qua (session phải gắn phạm vi của người đó)."""
    count = await session.scalar(
        select(func.count())
        .select_from(UsageEvent)
        .where(UsageEvent.user_id == principal.user.id, UsageEvent.created_at >= _since())
    )
    return count or 0


def _since():
    return utcnow() - timedelta(hours=24)


async def record(session: AsyncSession, principal: Principal) -> None:
    """Ghi một lần hỏi (commit cùng câu hỏi). Xóa luôn dòng cũ hơn 24 giờ của người này, vì
    không còn được tính nữa, để bảng không lớn dần."""
    await session.execute(
        delete(UsageEvent).where(
            UsageEvent.user_id == principal.user.id, UsageEvent.created_at < _since()
        )
    )
    session.add(UsageEvent(user_id=principal.user.id))
