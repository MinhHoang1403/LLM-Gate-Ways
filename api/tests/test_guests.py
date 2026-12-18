"""Test chế độ khách dùng thử (services/guests.py): mỗi khách một cửa hàng riêng, kho mẫu chỉ đọc,
giới hạn, tự dọn."""

import uuid
from datetime import timedelta

from sqlalchemy import select, update

from app.auth import utcnow
from app.config import get_settings
from app.db import SessionLocal
from app.models import User, UserSession, Workspace
from app.services import core_client, file_search, guests
from tests.conftest import add_store, login, make_user, make_workspace, new_client
from tests.test_conversations import DOCS_ANSWER, fake_core

FILE = {"file": ("a.md", b"noi dung", "text/markdown")}


async def start_guest(c) -> dict:
    resp = await c.post("/api/auth/guest")
    assert resp.status_code == 201, resp.text
    me = resp.json()
    c.headers["X-CSRF-Token"] = me["csrf_token"]
    return me


async def fake_google(monkeypatch, deleted: list[str] | None = None):
    count = {"n": 0}

    async def create_store(display_name):
        count["n"] += 1
        return f"fileSearchStores/khach-{count['n']}"

    async def upload(*_args):
        count["doc"] = count.get("doc", 0) + 1
        return f"fileSearchStores/khach-1/documents/d{count['doc']}"

    async def delete_store(name):
        if deleted is not None:
            deleted.append(name)

    monkeypatch.setattr(file_search, "create_store", create_store)
    monkeypatch.setattr(file_search, "upload", upload)
    monkeypatch.setattr(file_search, "delete_store", delete_store)


async def make_demo(name: str = "Cửa hàng mẫu") -> None:
    ws = await make_workspace(name)
    async with SessionLocal() as s:
        await s.execute(update(Workspace).where(Workspace.id == ws).values(is_demo=True))
        await s.commit()
    await add_store("fileSearchStores/mau", workspace=ws)


async def test_guest_gets_own_workspace_and_sample_questions(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "guest_sample_questions", "Câu 1 | Câu 2|")
    me = await start_guest(anon)
    assert me["user"]["role"] == "guest"
    assert me["workspace"]["name"].startswith("Khách ")
    assert me["daily_limit"] == get_settings().daily_messages_guest
    assert me["sample_questions"] == ["Câu 1", "Câu 2"]
    assert me["guest"]["retention_days"] == get_settings().guest_retention_days
    # Gọi lại khi đã là khách: giữ nguyên khách cũ, không tạo thêm
    again = (await anon.post("/api/auth/guest")).json()
    assert again["user"]["id"] == me["user"]["id"]


async def test_guest_can_be_switched_off(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_guests", False)
    assert (await anon.post("/api/auth/guest")).status_code == 403
    assert (await anon.get("/api/auth/me")).json()["allow_guests"] is False


async def test_guests_are_isolated_and_cannot_use_admin(monkeypatch):
    await fake_google(monkeypatch)
    async with new_client() as a, new_client() as b:
        await start_guest(a)
        await start_guest(b)
        store = (await a.post("/api/stores", json={"display_name": "Của A"})).json()
        doc = (await a.post("/api/documents", files=FILE)).json()
        assert len((await a.get("/api/documents")).json()) == 1
        # Khách B không thấy, không xóa được dữ liệu của khách A
        assert (await b.get("/api/documents")).json() == []
        assert (await b.get("/api/stores")).json() == []
        assert (await b.delete(f"/api/documents/{doc['id']}")).status_code == 404
        assert (await b.delete(f"/api/stores/{store['id']}")).status_code == 404
        # Khách không vào được trang Quản trị
        assert (await a.get("/api/admin/users")).status_code == 403
        # Khách xóa được kho của chính mình
        assert (await a.delete(f"/api/stores/{store['id']}")).status_code == 204


async def test_guest_cannot_log_in_by_username(anon):
    me = await start_guest(anon)
    async with new_client() as c:
        body = {"username": me["user"]["username"], "password": "khong biet mat khau"}
        assert (await c.post("/api/auth/login", json=body)).status_code == 401


async def test_guest_docs_mode_searches_own_and_demo_stores_only(anon, monkeypatch):
    await make_demo()
    other = await make_workspace("Cửa hàng khác")
    await add_store("fileSearchStores/rieng-cua-hang-khac", workspace=other)
    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    await start_guest(anon)
    cid = (await anon.post("/api/conversations", json={})).json()["id"]
    resp = await anon.post(
        f"/api/conversations/{cid}/messages", json={"message": "Đổi trả?", "mode": "docs"}
    )
    assert resp.status_code == 200
    assert calls[0]["stores"] == ["fileSearchStores/mau"]


async def test_members_do_not_get_demo_stores(client, monkeypatch):
    """Kho mẫu chỉ dành cho khách; nhân viên cửa hàng chỉ tìm kho của cửa hàng mình."""
    await make_demo()
    calls: list[dict] = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    cid = (await client.post("/api/conversations", json={})).json()["id"]
    await client.post(f"/api/conversations/{cid}/messages", json={"message": "Hỏi", "mode": "docs"})
    assert calls[0]["stores"] == []


async def test_demo_documents_listed_for_guests(anon, monkeypatch):
    await make_demo()
    async with SessionLocal() as s:
        from app.models import Document, Store

        store = await s.scalar(select(Store).where(Store.name == "fileSearchStores/mau"))
        s.add(
            Document(
                display_name="bang-gia.xlsx",
                store=store.name,
                workspace_id=store.workspace_id,
                size_bytes=1,
                status="ready",
            )
        )
        await s.commit()
    await start_guest(anon)
    demo = (await anon.get("/api/documents/demo")).json()
    assert [d["display_name"] for d in demo[0]["documents"]] == ["bang-gia.xlsx"]


async def test_guest_daily_limit_and_shared_cap(monkeypatch):
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER))
    monkeypatch.setattr(get_settings(), "daily_messages_guest", 1)
    monkeypatch.setattr(get_settings(), "guest_daily_total", 2)

    async def ask(c, text="Chào"):
        cid = (await c.post("/api/conversations", json={})).json()["id"]
        url = f"/api/conversations/{cid}/messages"
        return (await c.post(url, json={"message": text, "mode": "chat"})).status_code

    async with new_client() as a, new_client() as b, new_client() as c:
        for g in (a, b, c):
            await start_guest(g)
        assert await ask(a) == 200
        assert await ask(a) == 429, "mỗi khách tối đa 1 câu"
        assert await ask(b) == 200
        assert await ask(c) == 429, "mọi khách cộng lại tối đa 2 câu"


async def test_guest_store_and_upload_limits(anon, monkeypatch):
    await fake_google(monkeypatch)
    settings = get_settings()
    monkeypatch.setattr(settings, "guest_max_stores", 1)
    monkeypatch.setattr(settings, "guest_max_files", 1)
    monkeypatch.setattr(settings, "guest_max_file_mb", 1)
    await start_guest(anon)
    assert (await anon.post("/api/stores", json={"display_name": "Một"})).status_code == 201
    assert (await anon.post("/api/stores", json={"display_name": "Hai"})).status_code == 400
    big = {"file": ("to.md", b"x" * (1024 * 1024 + 1), "text/markdown")}
    assert (await anon.post("/api/documents", files=big)).status_code == 413
    assert (await anon.post("/api/documents", files=FILE)).status_code == 202
    assert (await anon.post("/api/documents", files=FILE)).status_code == 400


async def test_total_guest_storage_cap(monkeypatch):
    await fake_google(monkeypatch)
    monkeypatch.setattr(get_settings(), "guest_total_mb", 1)
    half = {"file": ("a.md", b"x" * 600_000, "text/markdown")}
    async with new_client() as a, new_client() as b:
        for g in (a, b):
            await start_guest(g)
            await g.post("/api/stores", json={"display_name": "Kho"})
        assert (await a.post("/api/documents", files=half)).status_code == 202
        assert (await b.post("/api/documents", files=half)).status_code == 507


async def test_admin_lists_hide_guests_and_toggle_demo(anon):
    await start_guest(anon)
    ws = await make_workspace("Cửa hàng thật")
    await make_user("root", platform_admin=True)
    async with new_client() as c:
        await login(c, "root")
        users = [u["username"] for u in (await c.get("/api/admin/users")).json()]
        assert users == ["root"]
        workspaces = (await c.get("/api/admin/workspaces")).json()
        assert [w["name"] for w in workspaces] == ["Cửa hàng thật"]
        resp = await c.patch(f"/api/admin/workspaces/{ws}", json={"is_demo": True})
        assert resp.json()["is_demo"] is True


async def test_cleanup_removes_only_idle_guests_with_google_stores(monkeypatch):
    deleted: list[str] = []
    await fake_google(monkeypatch, deleted)
    async with new_client() as old, new_client() as fresh:
        old_me = await start_guest(old)
        await old.post("/api/stores", json={"display_name": "Kho cũ"})
        await start_guest(fresh)
    long_ago = utcnow() - timedelta(days=get_settings().guest_retention_days + 1)
    async with SessionLocal() as s:
        await s.execute(
            update(UserSession)
            .where(UserSession.user_id == uuid.UUID(old_me["user"]["id"]))
            .values(last_seen_at=long_ago)
        )
        await s.commit()
    assert await guests.cleanup_expired() == 1
    assert deleted == ["fileSearchStores/khach-1"]
    async with SessionLocal() as s:
        left = (await s.scalars(select(User.username).where(User.is_guest.is_(True)))).all()
        workspaces = (await s.scalars(select(Workspace.name))).all()
    assert len(left) == 1 and left[0] != old_me["user"]["username"]
    assert old_me["workspace"]["name"] not in workspaces


async def test_parallel_uploads_cannot_pass_file_limit(anon, monkeypatch):
    """Thả nhiều tệp cùng lúc (giao diện gửi song song): không được vượt số tệp của khách."""
    import asyncio

    await fake_google(monkeypatch)
    monkeypatch.setattr(get_settings(), "guest_max_files", 2)
    await start_guest(anon)
    await anon.post("/api/stores", json={"display_name": "Kho"})
    codes = await asyncio.gather(*(anon.post("/api/documents", files=FILE) for _ in range(6)))
    assert sorted(r.status_code for r in codes) == [202, 202, 400, 400, 400, 400]


async def test_guest_actions_stay_out_of_audit_log(anon, monkeypatch):
    """Khách tự thao tác trong cửa hàng thử của mình: không làm ngập nhật ký của admin."""
    await fake_google(monkeypatch)
    await start_guest(anon)
    await anon.post("/api/stores", json={"display_name": "Kho"})
    await anon.post("/api/documents", files=FILE)
    async with SessionLocal() as s:
        from app.models import AuditLog

        assert (await s.scalars(select(AuditLog))).all() == []


async def test_parallel_store_creation_cannot_pass_store_limit(anon, monkeypatch):
    import asyncio

    await fake_google(monkeypatch)
    monkeypatch.setattr(get_settings(), "guest_max_stores", 1)
    await start_guest(anon)
    codes = await asyncio.gather(
        *(anon.post("/api/stores", json={"display_name": f"Kho {i}"}) for i in range(4))
    )
    assert sorted(r.status_code for r in codes) == [201, 400, 400, 400]


async def test_sample_questions_only_for_guests_and_demo_shop(monkeypatch):
    """Câu gợi ý viết theo kho mẫu: nhân viên cửa hàng khác bấm vào chỉ nhận "không có"."""
    monkeypatch.setattr(get_settings(), "guest_sample_questions", "Câu mẫu")
    demo = await make_workspace("Cửa hàng mẫu")
    other = await make_workspace("Cửa hàng khác")
    async with SessionLocal() as s:
        await s.execute(update(Workspace).where(Workspace.id == demo).values(is_demo=True))
        await s.commit()
    await make_user("nv_mau", demo)
    await make_user("nv_khac", other)
    async with new_client() as a, new_client() as b:
        assert (await login(a, "nv_mau"))["sample_questions"] == ["Câu mẫu"]
        assert (await login(b, "nv_khac"))["sample_questions"] == []
