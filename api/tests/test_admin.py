"""Ma trận phân quyền và tách dữ liệu giữa hai cửa hàng (workspace A, B).

Kịch bản trong docs/ke-hoach-dang-nhap-phan-quyen.md mục 9: cửa hàng B không thấy, không sửa,
không hỏi được dữ liệu của cửa hàng A (trả 404 như không tồn tại); admin workspace chỉ quản lý
nhân viên của mình; chỉ admin chính cấp quyền admin, chuyển workspace, quản lý workspace.
"""

import pytest

from app.services import core_client, file_search
from tests.conftest import (
    PASSWORD,
    add_store,
    login,
    make_user,
    make_workspace,
    new_client,
    workspace_id,
)
from tests.test_conversations import DOCS_ANSWER, fake_core

FILE = {"file": ("a.md", b"noi dung", "text/markdown")}


@pytest.fixture
async def shops(client):
    """Cửa hàng A (admin_a đã đăng nhập ở `client`, nhân viên member_a) và cửa hàng B
    (admin_b, member_b), một admin chính `root`, mỗi cửa hàng một kho."""
    ws_a = await workspace_id()
    ws_b = await make_workspace("Cửa hàng B")
    await make_user("member_a", ws_a)
    await make_user("admin_b", ws_b, role="admin")
    await make_user("member_b", ws_b)
    await make_user("root", platform_admin=True)
    await add_store("fileSearchStores/kho-a", workspace=ws_a)
    await add_store("fileSearchStores/kho-b", workspace=ws_b)
    return {"a": ws_a, "b": ws_b}


async def store_id(c) -> str:
    return (await c.get("/api/stores")).json()[0]["id"]


async def test_each_shop_sees_only_its_stores_and_documents(client, shops, login_as, monkeypatch):
    async def fake_upload(*_args):
        return "fileSearchStores/kho-a/documents/d1"

    monkeypatch.setattr(file_search, "upload", fake_upload)
    doc = (await client.post("/api/documents", files=FILE)).json()
    a_store = await store_id(client)

    async with login_as("member_b") as b:
        stores = (await b.get("/api/stores")).json()
        assert [s["name"] for s in stores] == ["fileSearchStores/kho-b"]
        assert (await b.get("/api/documents")).json() == []
        # Đoán id của cửa hàng A: như không tồn tại
        assert (await b.patch(f"/api/stores/{a_store}", json={"enabled": False})).status_code == 404
        assert (await b.delete(f"/api/documents/{doc['id']}")).status_code == 404
        # Nạp vào kho của cửa hàng A bằng tên kho
        resp = await b.post("/api/documents", files=FILE, data={"store": "fileSearchStores/kho-a"})
        assert resp.status_code == 400
    assert len((await client.get("/api/documents")).json()) == 1


async def test_docs_question_searches_only_own_shop(client, shops, login_as, monkeypatch):
    calls = []
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER, calls))
    async with login_as("member_b") as b:
        cid = (await b.post("/api/conversations", json={})).json()["id"]
        await b.post(f"/api/conversations/{cid}/messages", json={"message": "Đổi trả?"})
    assert calls[0]["stores"] == ["fileSearchStores/kho-b"]


async def test_conversations_are_private(client, shops, login_as):
    cid = (await client.post("/api/conversations", json={"title": "Riêng"})).json()["id"]
    for name in ("member_a", "member_b", "root"):
        async with login_as(name) as other:
            assert (await other.get("/api/conversations")).json() == []
            assert (await other.get(f"/api/conversations/{cid}/messages")).status_code == 404
            assert (await other.delete(f"/api/conversations/{cid}")).status_code == 404


async def test_member_cannot_delete_whole_store_or_open_admin(client, shops, login_as):
    async with login_as("member_a") as m:
        assert (await m.delete(f"/api/stores/{await store_id(m)}")).status_code == 403
        assert (await m.get("/api/admin/users")).status_code == 403
        assert (await m.get("/api/admin/audit")).status_code == 403


async def test_workspace_admin_sees_only_own_shop_users(client, shops):
    users = (await client.get("/api/admin/users")).json()
    assert sorted(u["username"] for u in users) == ["admin_a", "member_a"]
    # Lọc theo workspace khác bị bỏ qua
    users = (await client.get(f"/api/admin/users?workspace_id={shops['b']}")).json()
    assert sorted(u["username"] for u in users) == ["admin_a", "member_a"]
    assert (await client.get("/api/admin/workspaces")).status_code == 403


async def users_by_name(c) -> dict[str, str]:
    return {u["username"]: u["id"] for u in (await c.get("/api/admin/users")).json()}


async def test_workspace_admin_limits(client, shops, login_as):
    ws_a = shops["a"]
    await make_user("admin_a2", ws_a, role="admin")
    async with login_as("root") as root:
        ids = await users_by_name(root)
    # Người của cửa hàng khác: như không tồn tại
    resp = await client.patch(f"/api/admin/users/{ids['member_b']}", json={"is_active": False})
    assert resp.status_code == 404
    # Admin khác cùng cửa hàng, admin chính, chính mình: không được
    for name in ("admin_a2", "admin_a"):
        resp = await client.patch(f"/api/admin/users/{ids[name]}", json={"is_active": False})
        assert resp.status_code == 403
    # Không cấp quyền admin, không chuyển sang cửa hàng khác
    member = f"/api/admin/users/{ids['member_a']}"
    assert (await client.patch(member, json={"workspace_role": "admin"})).status_code == 403
    resp = await client.patch(member, json={"workspace_id": str(shops["b"])})
    assert resp.status_code == 403
    # Tạo tài khoản: luôn vào cửa hàng của mình dù gửi workspace khác
    resp = await client.post(
        "/api/admin/users",
        json={
            "username": "nv_moi",
            "display_name": "NV mới",
            "password": PASSWORD,
            "workspace_id": str(shops["b"]),
        },
    )
    assert resp.json()["workspace"]["name"] == "Cửa hàng A"


async def test_locking_member_ends_their_session(client, shops, login_as):
    ids = await users_by_name(client)
    async with login_as("member_a") as m:
        resp = await client.patch(f"/api/admin/users/{ids['member_a']}", json={"is_active": False})
        assert resp.status_code == 200
        assert (await m.get("/api/conversations")).status_code == 401


async def test_reset_password_forces_change(client, shops):
    ids = await users_by_name(client)
    temporary = "mat khau tam thoi rat dai"
    resp = await client.post(
        f"/api/admin/users/{ids['member_a']}/password", json={"new_password": temporary}
    )
    assert resp.status_code == 204
    async with new_client() as m:
        old = await m.post("/api/auth/login", json={"username": "member_a", "password": PASSWORD})
        assert old.status_code == 401
        me = await login(m, "member_a", temporary)
        assert me["user"]["must_change_password"] is True


async def test_removing_member_deletes_their_shop_conversations(client, shops, login_as):
    async with login_as("member_a") as m:
        await m.post("/api/conversations", json={"title": "Hỏi về kho"})
    ids = await users_by_name(client)
    resp = await client.patch(
        f"/api/admin/users/{ids['member_a']}", json={"remove_from_workspace": True}
    )
    assert resp.json()["role"] == "user"
    async with login_as("member_a") as m:
        assert (await m.get("/api/conversations")).json() == []
        assert (await m.get("/api/stores")).status_code == 403


async def test_platform_admin_grants_admin_and_moves_users(client, shops, login_as):
    async with login_as("root") as root:
        ids = await users_by_name(root)
        url = f"/api/admin/users/{ids['member_b']}"
        resp = await root.patch(url, json={"workspace_role": "admin"})
        assert resp.json()["role"] == "workspace_admin"
        resp = await root.patch(url, json={"workspace_id": str(shops["a"])})
        assert resp.json()["workspace"]["name"] == "Cửa hàng A"
        assert resp.json()["role"] == "member"
        # Không ai sửa được admin chính qua đây, kể cả chính mình
        resp = await root.patch(f"/api/admin/users/{ids['root']}", json={"is_active": False})
        assert resp.status_code == 403


async def test_delete_workspace_requires_name(client, shops, login_as, monkeypatch):
    deleted = []

    async def fake_delete_store(name):
        deleted.append(name)

    monkeypatch.setattr(file_search, "delete_store", fake_delete_store)
    async with login_as("root") as root:
        url = f"/api/admin/workspaces/{shops['b']}"
        assert (await root.delete(url, params={"confirm_name": "sai"})).status_code == 400
        assert (await root.delete(url, params={"confirm_name": "Cửa hàng B"})).status_code == 204
        assert deleted == ["fileSearchStores/kho-b"]
        names = [w["name"] for w in (await root.get("/api/admin/workspaces")).json()]
        assert names == ["Cửa hàng A"]
        users = {u["username"]: u for u in (await root.get("/api/admin/users")).json()}
        assert users["admin_b"]["role"] == "user"


async def test_audit_log_is_scoped(client, shops, login_as):
    await client.post(
        "/api/admin/users",
        json={"username": "nv_a", "display_name": "NV A", "password": PASSWORD},
    )
    async with login_as("admin_b") as b:
        await b.post(
            "/api/admin/users",
            json={"username": "nv_b", "display_name": "NV B", "password": PASSWORD},
        )
        assert [e["target"] for e in (await b.get("/api/admin/audit")).json()] == ["nv_b"]
    assert [e["target"] for e in (await client.get("/api/admin/audit")).json()] == ["nv_a"]
    async with login_as("root") as root:
        targets = {e["target"] for e in (await root.get("/api/admin/audit")).json()}
        assert {"nv_a", "nv_b"} <= targets
