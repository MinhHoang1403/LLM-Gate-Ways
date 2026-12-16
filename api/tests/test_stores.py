"""Test quản lý kho trên trang Tài liệu (Google được giả lập)."""

from app.services import core_client, file_search
from tests.conftest import add_store
from tests.test_conversations import DOCS_ANSWER, fake_core, new_conversation


async def test_create_rename_toggle_delete(client, monkeypatch):
    deleted: list[str] = []

    async def fake_create(display_name):
        assert display_name == "Nội bộ"
        return "fileSearchStores/noibo-1"

    async def fake_delete_store(name):
        deleted.append(name)

    async def fake_upload(*_args):
        return "fileSearchStores/noibo-1/documents/a"

    monkeypatch.setattr(file_search, "create_store", fake_create)
    monkeypatch.setattr(file_search, "delete_store", fake_delete_store)
    monkeypatch.setattr(file_search, "upload", fake_upload)

    resp = await client.post("/api/stores", json={"display_name": "  Nội bộ "})
    assert resp.status_code == 201
    store = resp.json()
    assert (store["name"], store["display_name"], store["enabled"]) == (
        "fileSearchStores/noibo-1",
        "Nội bộ",
        True,
    )

    # Tạo xong nạp được ngay, đếm đúng số tài liệu
    await client.post("/api/documents", files={"file": ("a.md", b"x", "text/markdown")})
    assert (await client.get("/api/stores")).json()[0]["document_count"] == 1

    resp = await client.patch(
        f"/api/stores/{store['id']}", json={"display_name": "Nhân viên", "enabled": False}
    )
    assert (resp.json()["display_name"], resp.json()["enabled"]) == ("Nhân viên", False)

    # Xóa kho thì xóa trên Google và bỏ luôn tài liệu của kho khỏi bảng
    assert (await client.delete(f"/api/stores/{store['id']}")).status_code == 204
    assert deleted == ["fileSearchStores/noibo-1"]
    assert (await client.get("/api/stores")).json() == []
    assert (await client.get("/api/documents")).json() == []


async def test_create_failure_reports_clearly(client, monkeypatch):
    async def broken_create(_name):
        raise RuntimeError("google lỗi")

    monkeypatch.setattr(file_search, "create_store", broken_create)
    resp = await client.post("/api/stores", json={"display_name": "Kho"})
    assert resp.status_code == 502
    assert "Không tạo được kho" in resp.json()["detail"]
    assert (await client.get("/api/stores")).json() == []


async def test_blank_name_rejected(client):
    resp = await client.post("/api/stores", json={"display_name": "   "})
    assert resp.status_code == 400


async def test_only_enabled_stores_sent_to_core(client, monkeypatch):
    await add_store("fileSearchStores/a")
    await add_store("fileSearchStores/off", enabled=False)
    await add_store("fileSearchStores/b")
    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    cid = await new_conversation(client)
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Đổi trả?"})
    assert calls[0]["stores"] == ["fileSearchStores/a", "fileSearchStores/b"]
