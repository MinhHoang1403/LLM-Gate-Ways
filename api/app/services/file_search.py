"""Quản lý tài liệu trên File Search store của Gemini.

Việc của file này: tạo và xóa kho, tải file lên một kho (kèm metadata chủ đề),
chờ Google xử lý xong, liệt kê và xóa tài liệu. Danh sách kho do bảng `stores` quản lý.
Dùng thư viện chính thức google-genai:
https://aistudio.google.com/docs/file-search

Tên hàm, tham số đã kiểm bằng lời gọi thật với google-genai 3.10 (CLAUDE.md, điểm 6.6):
- `upload_to_file_search_store(file=..., file_search_store_name=...,
  config={display_name, mime_type, custom_metadata})` giữ được tên file
  (cách `files.upload` + `import_file` làm mất tên); đường này chỉ nhận một số kiểu tệp, nên
  Word, Excel, CSV được đổi sang Markdown trước (services/convert.py);
- `documents.list(parent=store)`, `documents.delete(name=..., config={"force": True})`;
- `file_search_stores.create(config={"display_name": ...})`, `file_search_stores.list()`,
  `file_search_stores.delete(name=..., config={"force": True})` (xóa cả tài liệu bên trong);
  đã gọi thật khi thử nhiều kho (CLAUDE.md, điểm 6.6).
"""

import asyncio
import io
from dataclasses import dataclass

from google import genai
from google.genai import errors as genai_errors

from app.config import get_settings
from app.services import convert

# Chờ Google chia đoạn, tạo embedding: hỏi lại trạng thái mỗi 3 giây, tối đa 10 phút.
POLL_SECONDS = 3
MAX_WAIT_SECONDS = 600


class FileSearchError(Exception):
    """Lỗi khi làm việc với File Search, có thông báo cho người dùng."""


@dataclass
class StoreDocument:
    name: str
    display_name: str
    size_bytes: int
    topic: str | None
    store: str


def _client() -> genai.Client:
    return genai.Client(api_key=get_settings().gemini_api_key)


def store_of(document_name: str) -> str:
    """Kho chứa tài liệu, lấy từ tên dạng fileSearchStores/<kho>/documents/<tài liệu>."""
    return document_name.split("/documents/", 1)[0]


async def create_store(display_name: str) -> str:
    """Tạo kho mới trên Google, trả tên dạng fileSearchStores/..."""
    store = await _client().aio.file_search_stores.create(config={"display_name": display_name})
    if not store.name:
        raise FileSearchError("Google không trả tên kho sau khi tạo.")
    return store.name


async def delete_store(name: str) -> None:
    """Xóa kho trên Google cùng mọi tài liệu bên trong (force). Kho không còn (404) thì bỏ qua."""
    try:
        await _client().aio.file_search_stores.delete(name=name, config={"force": True})
    except genai_errors.APIError as e:
        if e.code != 404:
            raise


async def list_project_stores() -> list[tuple[str, str]]:
    """Mọi kho có trên Google của API key này: (tên, tên hiển thị). Dùng khi khởi động để đồng bộ
    bảng stores (routers/documents.py, sync_with_store)."""
    pager = await _client().aio.file_search_stores.list()
    return [(s.name or "", s.display_name or s.name or "") async for s in pager if s.name]


async def upload(content: bytes, filename: str, topic: str | None, store: str) -> str:
    """Tải file lên kho `store`, chờ xử lý xong, trả tên tài liệu trên Google."""
    try:
        data, mime = convert.prepare(content, filename)
    except convert.ConvertError as exc:
        raise FileSearchError(str(exc)) from exc
    # Tên hiển thị giữ tên tệp gốc (kể cả .docx, .xlsx đã đổi sang Markdown): Gemini trích nguồn
    # bằng tên này
    config: dict = {"display_name": filename, "mime_type": mime}
    if topic:
        config["custom_metadata"] = [{"key": "topic", "string_value": topic}]
    client = _client().aio
    op = await client.file_search_stores.upload_to_file_search_store(
        file=io.BytesIO(data), file_search_store_name=store, config=config
    )
    waited = 0
    while not op.done:
        if waited >= MAX_WAIT_SECONDS:
            raise FileSearchError("Google xử lý tài liệu quá lâu.")
        await asyncio.sleep(POLL_SECONDS)
        waited += POLL_SECONDS
        op = await client.operations.get(op)
    if op.error:
        raise FileSearchError(f"Google báo lỗi khi nạp tài liệu: {op.error}")
    if not op.response or not op.response.document_name:
        raise FileSearchError("Google không trả tên tài liệu sau khi nạp.")
    return op.response.document_name


async def list_documents(stores: list[str]) -> list[StoreDocument]:
    """Tài liệu đang có trên các kho `stores` (dùng để đồng bộ với bảng documents)."""
    client = _client().aio
    docs: list[StoreDocument] = []
    for store in stores:
        docs.extend(await _list_store(client, store))
    return docs


async def _list_store(client, store: str) -> list[StoreDocument]:
    pager = await client.file_search_stores.documents.list(parent=store)
    docs: list[StoreDocument] = []
    async for d in pager:
        topic = next((m.string_value for m in d.custom_metadata or [] if m.key == "topic"), None)
        docs.append(
            StoreDocument(
                name=d.name or "",
                display_name=d.display_name or d.name or "",
                size_bytes=int(d.size_bytes or 0),
                topic=topic,
                store=store,
            )
        )
    return docs


async def delete(document_name: str) -> None:
    """Xóa tài liệu khỏi store; force=True xóa luôn các đoạn đã tạo. Tài liệu (hoặc cả kho) không
    còn trên Google (404) thì coi như đã xóa, để người dùng vẫn bỏ được dòng trên giao diện."""
    try:
        await _client().aio.file_search_stores.documents.delete(
            name=document_name, config={"force": True}
        )
    except genai_errors.APIError as e:
        if e.code != 404:
            raise
