"""Đếm số câu hỏi trong 24 giờ qua và giới hạn theo vai.

Việc của file này: mọi cửa hàng dùng chung một API key Gemini, nên mỗi người có giới hạn số câu
(docs/ke-hoach-dang-nhap-phan-quyen.md mục 7). Đếm thẳng từ bảng messages, không cần bảng mới.
Tính theo 24 giờ gần nhất (không theo ngày lịch) để khỏi phụ thuộc múi giờ.
"""

from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import PLATFORM_ADMIN, USER, Principal, utcnow
from app.config import get_settings
from app.models import Conversation, Message


def daily_limit(principal: Principal) -> int | None:
    """Giới hạn số câu mỗi 24 giờ; None = không giới hạn (admin chính hoặc đặt 0)."""
    if principal.role == PLATFORM_ADMIN:
        return None
    settings = get_settings()
    limit = (
        settings.daily_messages_user if principal.role == USER else settings.daily_messages_member
    )
    return limit or None


async def daily_used(session: AsyncSession, principal: Principal) -> int:
    """Số câu người này đã hỏi trong 24 giờ qua (session phải gắn phạm vi của người đó)."""
    since = utcnow() - timedelta(hours=24)
    count = await session.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(
            Conversation.user_id == principal.user.id,
            Message.role == "user",
            Message.created_at >= since,
        )
    )
    return count or 0
