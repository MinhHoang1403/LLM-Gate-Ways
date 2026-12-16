"""Test trang Tài liệu (File Search được giả lập, không gọi Google)."""

from app.routers import documents
from app.services import file_search


async def test_upload_then_ready(client, monkeypatch):
    async def fake_upload(content, filename, topic):
        assert content == b"noi dung"
        assert topic == "doi-tra"
        return "fileSearchStores/x/documents/abc"

    monkeypatch.setattr(file_search, "upload", fake_upload)
    resp = await client.post(
        "/api/documents",
        files={"file": ("chinh-sach.md", b"noi dung", "text/markdown")},
        data={"topic": "doi-tra"},
    )
    assert resp.status_code == 202
    assert resp.json()["status"] == "processing"
    # Tác vụ nền chạy xong trước khi ASGITransport trả response.
    listed = (await client.get("/api/documents")).json()
    assert listed[0]["status"] == "ready"
    assert listed[0]["display_name"] == "chinh-sach.md"


async def test_upload_failure_marks_failed(client, monkeypatch):
    async def broken_upload(*_args):
        raise file_search.FileSearchError("lỗi")

    monkeypatch.setattr(file_search, "upload", broken_upload)
    await client.post("/api/documents", files={"file": ("a.md", b"x", "text/markdown")})
    assert (await client.get("/api/documents")).json()[0]["status"] == "failed"


async def test_empty_file_rejected(client):
    resp = await client.post("/api/documents", files={"file": ("a.md", b"", "text/markdown")})
    assert resp.status_code == 400


async def test_delete_removes_from_store(client, monkeypatch):
    deleted: list[str] = []

    async def fake_upload(*_args):
        return "fileSearchStores/x/documents/abc"

    async def fake_delete(name):
        deleted.append(name)

    monkeypatch.setattr(file_search, "upload", fake_upload)
    monkeypatch.setattr(file_search, "delete", fake_delete)
    doc = (
        await client.post("/api/documents", files={"file": ("a.md", b"x", "text/markdown")})
    ).json()
    assert (await client.delete(f"/api/documents/{doc['id']}")).status_code == 204
    assert deleted == ["fileSearchStores/x/documents/abc"]
    assert (await client.get("/api/documents")).json() == []


async def test_sync_adds_store_documents_once(client, monkeypatch):
    async def fake_list():
        return [file_search.StoreDocument("fileSearchStores/x/documents/a", "a.md", 10, "size")]

    monkeypatch.setattr(file_search, "list_documents", fake_list)
    await documents.sync_with_store()
    await documents.sync_with_store()
    listed = (await client.get("/api/documents")).json()
    assert len(listed) == 1
    assert listed[0]["topic"] == "size"


def test_guess_mime():
    assert file_search.guess_mime("a.MD") == "text/markdown"
    assert file_search.guess_mime("a.pdf") == "application/pdf"
