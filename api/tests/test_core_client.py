"""Test đọc SSE của lõi Rust và xử lý lỗi khi gọi lõi."""

import httpx

from app.services import core_client


async def lines(items):
    for i in items:
        yield i


async def test_parse_sse_reads_events_and_skips_ping():
    raw = [
        ": ping",
        "",
        "event: text",
        'data: {"text":"Xin chào"}',
        "",
        "event: done",
        'data: {"latency_ms":5}',
        "",
    ]
    events = [e async for e in core_client.parse_sse(lines(raw))]
    assert events == [("text", {"text": "Xin chào"}), ("done", {"latency_ms": 5})]


def mock_transport(handler):
    """Thay AsyncClient của httpx bằng bản gọi vào `handler` thay vì mạng thật."""
    real = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real(*args, **kwargs)

    return factory


async def test_core_400_becomes_error_event(monkeypatch):
    def handler(_request):
        return httpx.Response(400, json={"code": "invalid", "message": "Model không có."})

    monkeypatch.setattr(core_client.httpx, "AsyncClient", mock_transport(handler))
    events = [e async for e in core_client.stream_answer({"mode": "chat", "message": "x"})]
    assert events == [("error", {"code": "invalid", "message": "Model không có."})]


async def test_core_unreachable_becomes_error_event(monkeypatch):
    def handler(_request):
        raise httpx.ConnectError("không kết nối được")

    monkeypatch.setattr(core_client.httpx, "AsyncClient", mock_transport(handler))
    events = [e async for e in core_client.stream_answer({"mode": "chat", "message": "x"})]
    assert events == [("error", {"code": "upstream", "message": core_client.CORE_UNREACHABLE})]


async def test_core_stream_is_forwarded(monkeypatch):
    body = 'event: text\ndata: {"text":"A"}\n\nevent: done\ndata: {"latency_ms":1}\n\n'

    def handler(_request):
        return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

    monkeypatch.setattr(core_client.httpx, "AsyncClient", mock_transport(handler))
    events = [e async for e in core_client.stream_answer({"mode": "chat", "message": "x"})]
    assert events == [("text", {"text": "A"}), ("done", {"latency_ms": 1})]
