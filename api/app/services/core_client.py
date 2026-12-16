"""Gọi lõi Rust.

Việc của file này: gửi `POST {CORE_URL}/answer` bằng httpx, đọc stream SSE trả về
và đưa từng sự kiện cho router; người dùng bấm Dừng thì đóng kết nối để lõi ngừng gọi Gemini.
Định dạng theo docs/ke-hoach-llm-gateway.md mục 7.3 (core/src/api_types.rs).
Stream httpx: https://www.python-httpx.org/quickstart/#streaming-responses
"""

import json
import logging
from collections.abc import AsyncIterable, AsyncIterator
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

CORE_UNREACHABLE = "Không kết nối được lõi xử lý (core). Kiểm tra container core đang chạy."

# Lõi gửi ping giữ kết nối mỗi 15 giây, nên chờ đọc 120 giây là đủ phát hiện lõi bị treo.
TIMEOUT = httpx.Timeout(10.0, read=120.0)

Event = tuple[str, dict[str, Any]]


def _error(code: str, message: str) -> Event:
    return "error", {"code": code, "message": message}


async def parse_sse(lines: AsyncIterable[str]) -> AsyncIterator[Event]:
    """Đọc dòng SSE thành cặp (tên sự kiện, dữ liệu JSON). Bỏ qua dòng chú thích (ping).

    Định dạng SSE: https://html.spec.whatwg.org/multipage/server-sent-events.html#parsing-an-event-stream
    """
    event = "message"
    data: list[str] = []
    async for line in lines:
        if line == "":
            if data:
                yield event, json.loads("\n".join(data))
            event, data = "message", []
        elif line.startswith(":"):
            continue
        else:
            field, _, value = line.partition(":")
            value = value.removeprefix(" ")
            if field == "event":
                event = value
            elif field == "data":
                data.append(value)
    if data:
        yield event, json.loads("\n".join(data))


async def stream_answer(payload: dict[str, Any]) -> AsyncIterator[Event]:
    """Gọi `POST /answer` và trả từng sự kiện. Lỗi đầu vào (400) hay lỗi kết nối
    đều thành một sự kiện `error` để router xử lý cùng một cách."""
    url = f"{get_settings().core_url}/answer"
    try:
        async with (
            httpx.AsyncClient(timeout=TIMEOUT) as client,
            client.stream("POST", url, json=payload) as resp,
        ):
            if resp.status_code != 200:
                body = await resp.aread()
                try:
                    err = json.loads(body)
                    yield _error(err["code"], err["message"])
                except (ValueError, KeyError):
                    logger.warning("core trả HTTP %s: %s", resp.status_code, body[:500])
                    yield _error("upstream", CORE_UNREACHABLE)
                return
            async for event in parse_sse(resp.aiter_lines()):
                yield event
    except httpx.HTTPError as e:
        logger.warning("lỗi gọi core: %r", e)
        yield _error("upstream", CORE_UNREACHABLE)


async def get_models() -> dict[str, Any]:
    """Danh sách model và mức suy luận từ lõi (`GET /models`)."""
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.get(f"{get_settings().core_url}/models")
        resp.raise_for_status()
        return resp.json()


async def is_alive() -> bool:
    """Lõi còn trả lời `GET /healthz` không."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(3.0)) as client:
            resp = await client.get(f"{get_settings().core_url}/healthz")
            return resp.status_code == 200
    except httpx.HTTPError:
        return False
