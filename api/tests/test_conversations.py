"""Test hội thoại và gửi tin nhắn (lõi Rust được giả lập)."""

import json

import pytest

from app.routers.conversations import TITLE_CHARS, make_title
from app.services import core_client


def parse_events(body: str) -> list[tuple[str, dict]]:
    """Tách body SSE thành danh sách (tên sự kiện, dữ liệu)."""
    events = []
    for block in body.strip().split("\n\n"):
        name, data = "message", None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
        if data is not None:
            events.append((name, data))
    return events


def fake_core(events, calls=None):
    """Thay `core_client.stream_answer`: trả các sự kiện soạn sẵn, ghi lại payload."""

    async def stream(payload):
        if calls is not None:
            calls.append(payload)
        for e in events:
            yield e

    return stream


DOCS_ANSWER = [
    ("status", {"text": "Đang tìm trong tài liệu..."}),
    ("text", {"text": "Đổi trong 7 ngày."}),
    (
        "sources",
        {
            "source": "docs",
            "files": [{"name": "chinh-sach-doi-tra.md", "page": None}],
            "links": [],
            "search_suggestions": None,
        },
    ),
    (
        "usage",
        {"input": 10, "output": 5, "thought": 0, "model": "m", "thinking_level": "low"},
    ),
    ("done", {"latency_ms": 1200}),
]


async def new_conversation(client) -> str:
    resp = await client.post("/api/conversations", json={})
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_crud_conversation(client):
    cid = await new_conversation(client)
    assert (await client.get("/api/conversations")).json()[0]["title"] == "Cuộc trò chuyện mới"
    resp = await client.patch(f"/api/conversations/{cid}", json={"title": "Đổi trả"})
    assert resp.json()["title"] == "Đổi trả"
    assert (await client.delete(f"/api/conversations/{cid}")).status_code == 204
    assert (await client.get(f"/api/conversations/{cid}/messages")).status_code == 404


async def test_send_message_streams_and_saves(client, monkeypatch):
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER))
    cid = await new_conversation(client)
    resp = await client.post(
        f"/api/conversations/{cid}/messages", json={"message": "Đổi trả trong bao lâu?"}
    )
    assert resp.status_code == 200
    events = parse_events(resp.text)
    assert [e[0] for e in events] == ["start", "status", "text", "sources", "usage", "done"]
    assert events[0][1]["conversation_id"] == cid

    messages = (await client.get(f"/api/conversations/{cid}/messages")).json()
    assert [m["role"] for m in messages] == ["user", "assistant"]
    answer = messages[1]
    assert answer["id"] == events[0][1]["assistant_message_id"]
    assert answer["content"] == "Đổi trong 7 ngày."
    assert answer["source"] == "docs"
    assert answer["files"][0]["name"] == "chinh-sach-doi-tra.md"
    assert answer["status"] == "done"
    assert answer["latency_ms"] == 1200
    # Tin nhắn đầu tiên đặt tiêu đề hội thoại.
    assert (await client.get("/api/conversations")).json()[0]["title"] == "Đổi trả trong bao lâu?"


async def test_history_sent_to_core(client, monkeypatch):
    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    cid = await new_conversation(client)
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Câu 1"})
    await client.post(
        f"/api/conversations/{cid}/messages",
        json={"message": "Câu 2", "mode": "chat", "web_search": False},
    )
    assert calls[0]["history"] == []
    assert calls[1]["history"] == [
        {"role": "user", "text": "Câu 1"},
        {"role": "model", "text": "Đổi trong 7 ngày."},
    ]
    assert calls[1]["mode"] == "chat"
    assert calls[1]["web_search"] is False


async def test_error_answer_saved_and_skipped_in_history(client, monkeypatch):
    error = [("error", {"code": "rate_limited", "message": "hết hạn mức"})]
    monkeypatch.setattr(core_client, "stream_answer", fake_core(error))
    cid = await new_conversation(client)
    resp = await client.post(f"/api/conversations/{cid}/messages", json={"message": "Câu lỗi"})
    assert parse_events(resp.text)[-1] == ("error", error[0][1])
    messages = (await client.get(f"/api/conversations/{cid}/messages")).json()
    assert messages[1]["status"] == "error"
    assert messages[1]["error"] == "hết hạn mức", "câu báo lỗi phải lưu để mở lại vẫn thấy"

    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Câu tiếp"})
    assert calls[0]["history"] == [], "câu hỏi bị lỗi không được gửi làm lịch sử"


async def test_unfinished_stream_saved_as_stopped(client, monkeypatch):
    partial = [("text", {"text": "Đang viết"})]
    monkeypatch.setattr(core_client, "stream_answer", fake_core(partial))
    cid = await new_conversation(client)
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Viết dài"})
    answer = (await client.get(f"/api/conversations/{cid}/messages")).json()[1]
    assert answer["status"] == "stopped"
    assert answer["content"] == "Đang viết"


async def test_send_to_missing_conversation_is_404(client):
    resp = await client.post(
        "/api/conversations/00000000-0000-0000-0000-000000000000/messages",
        json={"message": "x"},
    )
    assert resp.status_code == 404


@pytest.mark.parametrize("bad", [{"message": ""}, {"message": "x", "mode": "khac"}])
async def test_invalid_body_is_422(client, bad):
    cid = await new_conversation(client)
    resp = await client.post(f"/api/conversations/{cid}/messages", json=bad)
    assert resp.status_code == 422


async def test_regenerate_replaces_last_answer(client, monkeypatch):
    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    cid = await new_conversation(client)
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Câu 1"})
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Câu 2"})
    resp = await client.post(
        f"/api/conversations/{cid}/messages", json={"message": "Câu 2", "regenerate": True}
    )
    start = parse_events(resp.text)[0][1]
    messages = (await client.get(f"/api/conversations/{cid}/messages")).json()
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert messages[2]["id"] == start["user_message_id"]
    assert messages[3]["id"] == start["assistant_message_id"]
    # Lịch sử khi tạo lại chỉ có cặp Câu 1, không có câu trả lời cũ của Câu 2.
    assert calls[2]["message"] == "Câu 2"
    assert [h["text"] for h in calls[2]["history"]] == ["Câu 1", "Đổi trong 7 ngày."]


def test_make_title_cuts_at_word_boundary():
    """Câu dài: dừng ở ranh giới từ, có "…", không quá TITLE_CHARS (trước đây cắt ra "kèm m")."""
    message = (
        "So sánh list và tuple trong Python bằng một bảng ngắn, kèm một ví dụ code có chú thích"
    )
    title = make_title(message)
    assert title.endswith("…")
    assert len(title) <= TITLE_CHARS
    assert message.startswith(title[:-1])
    assert message[len(title) - 1] == " "


def test_make_title_short_and_spaces():
    assert make_title("  Phí   giao hàng\nthế nào? ") == "Phí giao hàng thế nào?"
    assert make_title("a" * 100) == "a" * (TITLE_CHARS - 1) + "…"


async def test_answer_not_saved_when_conversation_deleted_mid_stream(client, monkeypatch):
    """Xóa hội thoại trong lúc đang trả lời: không ghi câu trả lời mồ côi (khóa ngoại báo lỗi)."""
    cid = (await client.post("/api/conversations", json={})).json()["id"]

    async def delete_then_answer(_payload):
        assert (await client.delete(f"/api/conversations/{cid}")).status_code == 204
        yield "text", {"text": "Xin chào"}
        yield "done", {"latency_ms": 1}

    monkeypatch.setattr(core_client, "stream_answer", delete_then_answer)
    resp = await client.post(
        f"/api/conversations/{cid}/messages", json={"message": "Chào", "mode": "chat"}
    )
    assert resp.status_code == 200
    assert (await client.get(f"/api/conversations/{cid}/messages")).status_code == 404
