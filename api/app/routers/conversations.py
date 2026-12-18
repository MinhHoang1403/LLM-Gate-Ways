"""Route hội thoại và tin nhắn.

GET    /api/conversations                     danh sách hội thoại (thanh bên trái)
POST   /api/conversations                     tạo hội thoại mới
PATCH  /api/conversations/{id}                đổi tên
DELETE /api/conversations/{id}                xóa
GET    /api/conversations/{id}/messages       tin nhắn của một hội thoại
POST   /api/conversations/{id}/messages       gửi tin nhắn, nhận câu trả lời dạng SSE

Hội thoại là riêng của một người trong một workspace (None = Chat tự do của tài khoản chưa thuộc
cửa hàng nào). Mọi truy vấn lọc theo người và workspace lấy từ phiên đăng nhập, session gắn phạm vi
cho RLS; hội thoại của người khác trả 404 (docs/ke-hoach-dang-nhap-phan-quyen.md mục 3).
Chế độ Tài liệu chỉ gửi cho lõi các kho của workspace đang làm việc (lớp 4); khách dùng thử có
thêm kho mẫu chỉ đọc (services/guests.py).

Gửi tin nhắn: lưu câu hỏi → lấy lịch sử → gọi lõi Rust qua services/core_client.py
→ chuyển tiếp từng sự kiện SSE về trình duyệt → lưu câu trả lời, nguồn, token.
SSE trong FastAPI (từ 0.135): https://fastapi.tiangolo.com/tutorial/server-sent-events/
"""

import json
import uuid
from collections.abc import AsyncIterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser, Principal, ScopedSessionDep, no_workspace_message
from app.config import get_settings
from app.db import SessionLocal, set_scope
from app.models import Conversation, Message
from app.routers.stores import enabled_store_names
from app.schemas import (
    ConversationCreate,
    ConversationOut,
    ConversationUpdate,
    MessageOut,
    SendMessage,
)
from app.services import core_client, guests, usage

router = APIRouter(prefix="/api/conversations", tags=["conversations"])

DEFAULT_TITLE = "Cuộc trò chuyện mới"
TITLE_CHARS = 60


def make_title(message: str) -> str:
    """Tiêu đề từ câu hỏi đầu: gộp khoảng trắng; quá TITLE_CHARS thì cắt ở ranh giới từ, thêm "…".

    Cắt giữa chữ (ví dụ "kèm m") khiến tiêu đề trên thanh bên và hộp thoại xóa khó đọc.
    """
    text = " ".join(message.split())
    if len(text) <= TITLE_CHARS:
        return text
    cut = text[: TITLE_CHARS - 1]
    # Một từ dài hơn cả giới hạn thì không có khoảng trắng: giữ nguyên chỗ cắt
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut.rstrip(" ,.;:") + "…"


def owned_by(principal: Principal):
    """Điều kiện: hội thoại của đúng người này, trong đúng workspace đang làm việc."""
    return (
        Conversation.user_id == principal.user.id,
        Conversation.workspace_id.is_not_distinct_from(principal.workspace_id),
    )


async def find_conversation(
    session: AsyncSession, principal: Principal, conversation_id: uuid.UUID
) -> Conversation:
    conv = await session.scalar(
        select(Conversation).where(Conversation.id == conversation_id, *owned_by(principal))
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hội thoại.")
    return conv


async def existing_conversation(
    conversation_id: uuid.UUID, principal: CurrentUser, session: ScopedSessionDep
) -> Conversation:
    """Lấy hội thoại của người đang đăng nhập; không có (hoặc của người khác) thì 404."""
    return await find_conversation(session, principal, conversation_id)


ConversationDep = Annotated[Conversation, Depends(existing_conversation)]


async def stream_guard(
    conversation_id: uuid.UUID, request: Request, principal: CurrentUser
) -> uuid.UUID:
    """Kiểm trước khi mở SSE (sau khi mở thì không đổi được mã HTTP nữa), bằng session riêng
    đóng ngay để route SSE không giữ kết nối Postgres suốt lúc stream:
    hội thoại thuộc người này; chế độ Tài liệu cần workspace; chưa vượt số câu trong 24 giờ.
    Đọc `mode` từ body thô (Starlette lưu lại body nên route vẫn đọc được)."""
    data = await request.json()
    mode = data.get("mode", "docs") if isinstance(data, dict) else "docs"
    if mode == "docs" and principal.workspace is None:
        raise HTTPException(status_code=403, detail=no_workspace_message(principal))
    async with SessionLocal() as session:
        set_scope(session, principal.scope)
        await find_conversation(session, principal, conversation_id)
        limit = usage.daily_limit(principal)
        if limit is not None and await usage.daily_used(session, principal) >= limit:
            raise HTTPException(
                status_code=429,
                detail=f"Bạn đã hỏi đủ {limit} câu trong 24 giờ qua. Thử lại sau.",
            )
    if principal.is_guest:
        await guests.check_daily_total()
    return conversation_id


@router.get("", response_model=list[ConversationOut])
async def list_conversations(principal: CurrentUser, session: ScopedSessionDep):
    result = await session.scalars(
        select(Conversation).where(*owned_by(principal)).order_by(Conversation.updated_at.desc())
    )
    return result.all()


@router.post("", response_model=ConversationOut, status_code=201)
async def create_conversation(
    body: ConversationCreate, principal: CurrentUser, session: ScopedSessionDep
):
    conv = Conversation(
        title=(body.title or "").strip() or DEFAULT_TITLE,
        user_id=principal.user.id,
        workspace_id=principal.workspace_id,
    )
    session.add(conv)
    await session.commit()
    return conv


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def rename_conversation(
    body: ConversationUpdate,
    conv: ConversationDep,
    session: ScopedSessionDep,
):
    conv.title = body.title.strip()
    conv.updated_at = datetime.now(UTC)
    session.add(conv)
    await session.commit()
    return conv


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conv: ConversationDep,
    session: ScopedSessionDep,
):
    await session.delete(conv)
    await session.commit()
    return Response(status_code=204)


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conv: ConversationDep,
    session: ScopedSessionDep,
):
    result = await session.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at, Message.role.desc())
    )
    return result.all()


async def recent_history(
    session: AsyncSession, conversation_id: uuid.UUID, turns: int
) -> list[dict[str, str]]:
    """`turns` lượt hỏi–đáp gần nhất đã trả lời xong (chỉ phần chữ), cũ trước mới sau.

    Chỉ lấy cặp (câu hỏi, câu trả lời `done`): câu hỏi bị lỗi hay bị dừng không gửi cho model,
    để lịch sử luôn xen kẽ người dùng – model như Gemini mong đợi.
    """
    rows = (
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.role)
            .limit(turns * 4)
        )
    ).all()
    pairs: list[dict[str, str]] = []
    # Duyệt từ mới về cũ: gặp câu trả lời `done` thì ghép với câu hỏi ngay trước nó.
    pending_answer: Message | None = None
    for msg in rows:
        if msg.role == "assistant":
            pending_answer = msg if msg.status == "done" and msg.content else None
        elif pending_answer is not None:
            pairs.append({"role": "model", "text": pending_answer.content})
            pairs.append({"role": "user", "text": msg.content})
            pending_answer = None
        if len(pairs) >= turns * 2:
            break
    pairs.reverse()
    return pairs


@dataclass
class AnswerState:
    """Gom các sự kiện của lõi để lưu câu trả lời khi hết luồng."""

    parts: list[str] = field(default_factory=list)
    sources: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, Any] = field(default_factory=dict)
    latency_ms: int | None = None
    status: str = "stopped"  # chưa nhận `done` hay `error` nghĩa là người dùng đã dừng
    error: str | None = None

    def apply(self, event: str, data: dict[str, Any]) -> None:
        match event:
            case "text":
                self.parts.append(data.get("text", ""))
            case "sources":
                self.sources = data
            case "usage":
                self.usage = data
            case "done":
                self.latency_ms = data.get("latency_ms")
                self.status = "done"
            case "error":
                self.status = "error"
                self.error = data.get("message")


async def save_answer(
    message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    body: SendMessage,
    state: AnswerState,
    principal: Principal,
) -> None:
    async with SessionLocal() as session:
        set_scope(session, principal.scope)
        message = Message(
            id=message_id,
            conversation_id=conversation_id,
            role="assistant",
            content="".join(state.parts),
            mode=body.mode,
            model=state.usage.get("model", body.model),
            thinking_level=state.usage.get("thinking_level", body.thinking_level),
            source=state.sources.get("source"),
            files=state.sources.get("files", []),
            links=state.sources.get("links", []),
            search_suggestions=state.sources.get("search_suggestions"),
            input_tokens=state.usage.get("input"),
            output_tokens=state.usage.get("output"),
            thought_tokens=state.usage.get("thought"),
            latency_ms=state.latency_ms,
            status=state.status,
            error=state.error,
        )
        # Hội thoại bị xóa trong lúc đang trả lời: không còn chỗ lưu (khóa ngoại sẽ báo lỗi)
        conv = await session.get(Conversation, conversation_id)
        if conv is None:
            return
        conv.updated_at = datetime.now(UTC)
        session.add(message)
        await session.commit()


def sse(event: str, data: dict[str, Any]) -> ServerSentEvent:
    # raw_data: gửi nguyên JSON đã có, giữ chữ tiếng Việt không bị mã hóa \uXXXX.
    return ServerSentEvent(event=event, raw_data=json.dumps(data, ensure_ascii=False))


async def prepare_turn(
    session: AsyncSession, conversation_id: uuid.UUID, body: SendMessage, turns: int
) -> tuple[Message, list[dict[str, str]]]:
    """Chuẩn bị một lượt hỏi: trả câu hỏi cần trả lời và lịch sử gửi kèm.

    - Bình thường: lưu câu hỏi mới.
    - `regenerate` (nút Tạo lại): xóa câu trả lời sau câu hỏi cuối và trả lời lại câu hỏi đó,
      không lưu câu hỏi trùng.
    """
    last_user = None
    if body.regenerate:
        recent = (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.desc(), Message.role)
            )
        ).all()
        for msg in recent:
            if msg.role == "user":
                last_user = msg
                break
            await session.delete(msg)
        await session.flush()

    # Lịch sử lấy sau khi xóa: câu hỏi cuối chưa có câu trả lời nên không lọt vào lịch sử.
    history = await recent_history(session, conversation_id, turns)
    current = await session.get(Conversation, conversation_id)
    if current is not None:
        current.updated_at = datetime.now(UTC)
    if last_user is not None:
        return last_user, history

    count = await session.scalar(
        select(func.count()).select_from(Message).where(Message.conversation_id == conversation_id)
    )
    user_msg = Message(
        conversation_id=conversation_id,
        role="user",
        content=body.message,
        mode=body.mode,
        model=body.model,
        thinking_level=body.thinking_level,
        status="done",
    )
    session.add(user_msg)
    # Tin nhắn đầu tiên: tiêu đề = 60 ký tự đầu câu hỏi (không gọi thêm LLM).
    if current is not None and count == 0 and current.title == DEFAULT_TITLE:
        current.title = make_title(body.message)
    await session.flush()
    return user_msg, history


@router.post("/{conversation_id}/messages", response_class=EventSourceResponse)
async def send_message(
    body: SendMessage,
    conversation_id: Annotated[uuid.UUID, Depends(stream_guard)],
    principal: CurrentUser,
) -> AsyncIterable[ServerSentEvent]:
    """Gửi tin nhắn, trả SSE (kế hoạch mục 8.3)."""
    settings = get_settings()
    async with SessionLocal() as session:
        set_scope(session, principal.scope)
        user_msg, history = await prepare_turn(
            session, conversation_id, body, settings.history_turns
        )
        # Tính vào giới hạn số câu, kể cả khi bấm Tạo lại (cũng tốn một lượt gọi Gemini)
        await usage.record(session, principal)
        # Chỉ kho đang bật của workspace người hỏi: cửa hàng khác không bao giờ được tìm tới
        stores = await enabled_store_names(session, principal.workspace_id)
        await session.commit()
    # Khách hỏi được cả kho mẫu (chỉ đọc) ngoài kho riêng của mình
    if principal.is_guest:
        stores += [s for s in await guests.demo_store_names() if s not in stores]

    assistant_id = uuid.uuid4()
    yield sse(
        "start",
        {
            "conversation_id": str(conversation_id),
            "user_message_id": str(user_msg.id),
            "assistant_message_id": str(assistant_id),
        },
    )

    payload = {
        "mode": body.mode,
        # Kho đang bật trên trang Tài liệu: tạo hay tắt kho có hiệu lực ngay ở câu hỏi sau
        "stores": stores,
        "message": user_msg.content,
        "history": history,
        "model": body.model,
        "thinking_level": body.thinking_level,
        "web_search": body.web_search,
    }
    state = AnswerState()
    try:
        async for event, data in core_client.stream_answer(payload):
            state.apply(event, data)
            yield sse(event, data)
    finally:
        # Người dùng bấm Dừng thì luồng bị hủy; che chắn để vẫn lưu được phần chữ đã nhận.
        with anyio.CancelScope(shield=True):
            await save_answer(assistant_id, conversation_id, body, state, principal)
