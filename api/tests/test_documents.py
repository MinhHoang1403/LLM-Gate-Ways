"""Test trang Tài liệu (File Search được giả lập, không gọi Google)."""

from app.routers import documents
from app.services import file_search
from tests.conftest import add_store, make_user, workspace_id

FILE = {"file": ("a.md", b"x", "text/markdown")}


async def test_upload_then_ready(client, monkeypatch):
    await add_store("fileSearchStores/x")
    await add_store("fileSearchStores/y")

    async def fake_upload(content, filename, topic, store):
        assert content == b"noi dung"
        assert topic == "doi-tra"
        assert store == "fileSearchStores/x", "không chọn kho thì nạp vào kho tạo đầu tiên"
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
    assert listed[0]["store"] == "fileSearchStores/x"


async def test_upload_to_chosen_store(client, monkeypatch):
    await add_store("fileSearchStores/x")
    await add_store("fileSearchStores/y")
    stores_used: list[str] = []

    async def fake_upload(content, filename, topic, store):
        stores_used.append(store)
        return f"{store}/documents/abc"

    monkeypatch.setattr(file_search, "upload", fake_upload)
    resp = await client.post("/api/documents", files=FILE, data={"store": "fileSearchStores/y"})
    assert resp.status_code == 202
    assert stores_used == ["fileSearchStores/y"]
    # Kho không có trong bảng thì từ chối, không nạp nhầm chỗ
    resp = await client.post("/api/documents", files=FILE, data={"store": "fileSearchStores/z"})
    assert resp.status_code == 400


async def test_upload_without_any_store_is_rejected(client):
    resp = await client.post("/api/documents", files=FILE)
    assert resp.status_code == 400
    assert "Tạo kho" in resp.json()["detail"]


async def test_upload_failure_marks_failed(client, monkeypatch):
    await add_store("fileSearchStores/x")

    async def broken_upload(*_args):
        raise file_search.FileSearchError("lỗi")

    monkeypatch.setattr(file_search, "upload", broken_upload)
    await client.post("/api/documents", files=FILE)
    assert (await client.get("/api/documents")).json()[0]["status"] == "failed"


async def test_empty_file_rejected(client):
    await add_store("fileSearchStores/x")
    resp = await client.post("/api/documents", files={"file": ("a.md", b"", "text/markdown")})
    assert resp.status_code == 400


async def test_delete_removes_from_store(client, monkeypatch):
    await add_store("fileSearchStores/x")
    deleted: list[str] = []

    async def fake_upload(*_args):
        return "fileSearchStores/x/documents/abc"

    async def fake_delete(name):
        deleted.append(name)

    monkeypatch.setattr(file_search, "upload", fake_upload)
    monkeypatch.setattr(file_search, "delete", fake_delete)
    doc = (await client.post("/api/documents", files=FILE)).json()
    assert (await client.delete(f"/api/documents/{doc['id']}")).status_code == 204
    assert deleted == ["fileSearchStores/x/documents/abc"]
    assert (await client.get("/api/documents")).json() == []


async def test_sync_puts_unknown_stores_in_unassigned(client, login_as, monkeypatch):
    """Kho có trên Google mà bảng chưa có: vào mục "Chưa gán", KHÔNG tự vào workspace nào
    (tránh kho của cửa hàng này lọt sang cửa hàng khác). Admin chính gán thì mới dùng được."""

    async def project_stores():
        return [("fileSearchStores/x", "Cửa hàng")]

    async def fake_list(stores):
        assert stores == ["fileSearchStores/x"]
        return [
            file_search.StoreDocument(
                "fileSearchStores/x/documents/a", "a.md", 10, "size", "fileSearchStores/x"
            )
        ]

    monkeypatch.setattr(file_search, "list_project_stores", project_stores)
    monkeypatch.setattr(file_search, "list_documents", fake_list)
    await documents.sync_with_store()
    await documents.sync_with_store()
    assert (await client.get("/api/stores")).json() == []
    assert (await client.get("/api/documents")).json() == []

    await make_user("root", platform_admin=True)
    async with login_as("root") as root:
        unassigned = (await root.get("/api/admin/stores/unassigned")).json()
        assert [(s["display_name"], s["document_count"]) for s in unassigned] == [("Cửa hàng", 1)]
        resp = await root.post(
            f"/api/admin/stores/{unassigned[0]['id']}/assign",
            json={"workspace_id": str(await workspace_id())},
        )
        assert resp.status_code == 204
    stores = (await client.get("/api/stores")).json()
    assert [(s["display_name"], s["document_count"]) for s in stores] == [("Cửa hàng", 1)]
    listed = (await client.get("/api/documents")).json()
    assert [(d["display_name"], d["topic"], d["store"]) for d in listed] == [
        ("a.md", "size", "fileSearchStores/x")
    ]


async def test_sync_removes_documents_gone_from_stores(client, monkeypatch):
    await add_store("fileSearchStores/x")

    async def fake_upload(*_args):
        return "fileSearchStores/x/documents/old"

    async def empty_list(_stores):
        return []

    async def project_stores():
        return [("fileSearchStores/x", "x")]

    monkeypatch.setattr(file_search, "upload", fake_upload)
    await client.post("/api/documents", files={"file": ("old.md", b"x", "text/markdown")})
    assert len((await client.get("/api/documents")).json()) == 1
    # Tài liệu bị xóa thẳng trên Google
    monkeypatch.setattr(file_search, "list_documents", empty_list)
    monkeypatch.setattr(file_search, "list_project_stores", project_stores)
    await documents.sync_with_store()
    assert (await client.get("/api/documents")).json() == []


def test_store_of_document_name():
    assert file_search.store_of("fileSearchStores/a/documents/d1") == "fileSearchStores/a"


def test_guess_mime():
    assert file_search.guess_mime("a.MD") == "text/markdown"
    assert file_search.guess_mime("a.pdf") == "application/pdf"


async def test_sync_drops_stores_deleted_on_google(client, monkeypatch):
    """Lỗi cũ: kho xóa trên AI Studio vẫn nằm trong bảng; đọc tài liệu của nó trả 404 làm hỏng
    cả lần đồng bộ, và chế độ Tài liệu vẫn gửi tên kho đó cho Gemini."""
    await add_store("fileSearchStores/con")
    await add_store("fileSearchStores/mat")
    listed: list[list[str]] = []

    async def project_stores():
        return [("fileSearchStores/con", "Còn")]

    async def fake_list(stores):
        listed.append(sorted(stores))
        return []

    monkeypatch.setattr(file_search, "list_project_stores", project_stores)
    monkeypatch.setattr(file_search, "list_documents", fake_list)
    await documents.sync_with_store()
    assert listed == [["fileSearchStores/con"]], "không đọc tài liệu của kho đã mất"
    names = [s["name"] for s in (await client.get("/api/stores")).json()]
    assert names == ["fileSearchStores/con"]


async def test_delete_document_already_gone_on_google(client, monkeypatch):
    """Tài liệu đã mất trên Google (404) vẫn xóa được dòng trên giao diện, không báo lỗi mãi."""
    from google.genai import errors as genai_errors

    await add_store("fileSearchStores/x")

    async def fake_upload(*_args):
        return "fileSearchStores/x/documents/abc"

    class FakeDocuments:
        async def delete(self, **_kwargs):
            raise genai_errors.ClientError(404, {"error": {"message": "not found"}})

    class FakeClient:
        class aio:  # noqa: N801 (giống cấu trúc client.aio của google-genai)
            class file_search_stores:  # noqa: N801
                documents = FakeDocuments()

    monkeypatch.setattr(file_search, "upload", fake_upload)
    monkeypatch.setattr(file_search, "_client", lambda: FakeClient)
    doc = (await client.post("/api/documents", files=FILE)).json()
    assert (await client.delete(f"/api/documents/{doc['id']}")).status_code == 204
