"""Test đăng ký, đăng nhập, phiên, chống CSRF, đổi mật khẩu, giới hạn câu hỏi.

Theo docs/ke-hoach-dang-nhap-phan-quyen.md mục 4 (OWASP Authentication, Session, CSRF).
"""

import pytest

from app import cli
from app.config import get_settings
from app.services import core_client
from tests.conftest import PASSWORD, login, make_user, make_workspace, new_client
from tests.test_conversations import DOCS_ANSWER, fake_core

NEW_PASSWORD = "mot cum tu moi cung rat dai"


async def register(c, username="khach", password=PASSWORD):
    return await c.post(
        "/api/auth/register",
        json={"username": username, "display_name": "Khách", "password": password},
    )


async def test_guest_sees_no_user_and_cannot_chat(anon):
    me = (await anon.get("/api/auth/me")).json()
    assert me["user"] is None and me["csrf_token"] is None
    assert me["password_min_length"] == 15
    assert (await anon.get("/api/conversations")).status_code == 401
    assert (await anon.post("/api/conversations", json={})).status_code == 401
    assert (await anon.get("/api/stores")).status_code == 401
    # Hai route công khai
    assert (await anon.get("/api/models")).status_code != 401


async def test_register_logs_in_as_free_account(anon):
    resp = await register(anon, "Khach.Moi")
    assert resp.status_code == 201
    me = resp.json()
    assert me["user"]["username"] == "khach.moi"
    assert me["user"]["role"] == "user"
    assert me["workspace"] is None
    assert me["daily_limit"] == get_settings().daily_messages_user
    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert (await anon.get("/api/auth/me")).json()["user"]["username"] == "khach.moi"


@pytest.mark.parametrize(
    ("password", "fragment"),
    [
        ("ngan qua", "ít nhất 15"),
        ("aaaaaaaaaaaaaaaaaaaa", "dễ đoán"),
        ("1234567890123456", "dễ đoán"),
        ("khachkhachkhachkhach", "dễ đoán"),
    ],
)
async def test_register_rejects_weak_passwords(anon, password, fragment):
    resp = await register(anon, "khach", password)
    assert resp.status_code == 400
    assert fragment in resp.json()["detail"]


async def test_register_duplicate_username(anon):
    assert (await register(anon)).status_code == 201
    async with new_client() as other:
        assert (await register(other, "KHACH")).status_code == 409


async def test_register_can_be_disabled(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_registration", False)
    assert (await register(anon)).status_code == 403


async def test_login_errors_are_identical(anon):
    await make_user("nhanvien")
    wrong = await anon.post("/api/auth/login", json={"username": "nhanvien", "password": "x" * 20})
    missing = await anon.post("/api/auth/login", json={"username": "khongco", "password": "x" * 20})
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()


async def test_account_locks_after_repeated_failures(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "login_max_failures", 3)
    await make_user("nhanvien")
    for _ in range(3):
        await anon.post("/api/auth/login", json={"username": "nhanvien", "password": "x" * 20})
    # Đúng mật khẩu vẫn bị từ chối khi đang khóa, cùng một câu báo
    resp = await anon.post("/api/auth/login", json={"username": "nhanvien", "password": PASSWORD})
    assert resp.status_code == 401


async def test_ip_limit_on_failed_logins(anon, monkeypatch):
    from app.routers import auth as auth_router

    monkeypatch.setattr(auth_router.LOGIN_FAILURES, "limit", 2)
    for _ in range(2):
        await anon.post("/api/auth/login", json={"username": "a" * 5, "password": "x" * 20})
    resp = await anon.post("/api/auth/login", json={"username": "a" * 5, "password": "x" * 20})
    assert resp.status_code == 429


async def test_logout_ends_session_on_server(anon):
    await make_user("nhanvien")
    await login(anon, "nhanvien")
    token = anon.cookies.get("session")
    assert (await anon.post("/api/auth/logout")).status_code == 204
    # Cookie cũ dùng lại cũng không còn giá trị
    async with new_client() as c:
        c.cookies.set("session", token)
        assert (await c.get("/api/auth/me")).json()["user"] is None


async def test_unsafe_request_needs_csrf_token(client):
    del client.headers["X-CSRF-Token"]
    assert (await client.post("/api/conversations", json={})).status_code == 403
    client.headers["X-CSRF-Token"] = "sai"
    assert (await client.post("/api/conversations", json={})).status_code == 403


async def test_cross_site_requests_blocked(client):
    resp = await client.post(
        "/api/conversations", json={}, headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert resp.status_code == 403
    resp = await client.post("/api/conversations", json={}, headers={"Origin": "http://evil.test"})
    assert resp.status_code == 403
    resp = await client.post("/api/conversations", json={}, headers={"Origin": "http://test"})
    assert resp.status_code == 201


async def test_change_password_signs_out_other_devices(client, login_as):
    async with login_as("admin_a") as other_device:
        resp = await client.post(
            "/api/auth/password",
            json={"current_password": "sai mat khau hien tai roi", "new_password": NEW_PASSWORD},
        )
        assert resp.status_code == 400
        resp = await client.post(
            "/api/auth/password",
            json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        )
        assert resp.status_code == 200
        client.headers["X-CSRF-Token"] = resp.json()["csrf_token"]
        assert (await other_device.get("/api/conversations")).status_code == 401
    # Máy đang dùng nhận phiên mới, vẫn làm việc được
    assert (await client.get("/api/conversations")).status_code == 200
    async with new_client() as c:
        await login(c, "admin_a", NEW_PASSWORD)


async def test_admin_created_account_must_change_password(client, login_as):
    resp = await client.post(
        "/api/admin/users",
        json={"username": "nv1", "display_name": "Nhân viên 1", "password": PASSWORD},
    )
    assert resp.status_code == 201
    async with login_as("nv1") as nv:
        me = (await nv.get("/api/auth/me")).json()
        assert me["user"]["must_change_password"] is True
        assert (await nv.get("/api/conversations")).status_code == 403
        resp = await nv.post(
            "/api/auth/password",
            json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        )
        nv.headers["X-CSRF-Token"] = resp.json()["csrf_token"]
        assert (await nv.get("/api/conversations")).status_code == 200


async def test_free_account_chat_only_with_daily_limit(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "daily_messages_user", 1)
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER))
    me = (await register(anon)).json()
    anon.headers["X-CSRF-Token"] = me["csrf_token"]
    cid = (await anon.post("/api/conversations", json={})).json()["id"]
    url = f"/api/conversations/{cid}/messages"
    # Chế độ Tài liệu cần thuộc một cửa hàng
    resp = await anon.post(url, json={"message": "Đổi trả?", "mode": "docs"})
    assert resp.status_code == 403
    assert (await anon.post(url, json={"message": "Chào", "mode": "chat"})).status_code == 200
    resp = await anon.post(url, json={"message": "Chào lần nữa", "mode": "chat"})
    assert resp.status_code == 429
    assert (await anon.get("/api/auth/me")).json()["daily_used"] == 1


async def test_cli_allows_only_one_platform_admin(monkeypatch):
    monkeypatch.setenv("LLM_NEW_PASSWORD", PASSWORD)
    await cli.create_platform_admin("root")
    with pytest.raises(SystemExit):
        await cli.create_platform_admin("root2")
    async with new_client() as c:
        me = await login(c, "root")
        assert me["user"]["role"] == "platform_admin"
        assert me["daily_limit"] is None


async def test_platform_admin_chooses_workspace(monkeypatch):
    ws = await make_workspace("Cửa hàng B")
    await make_user("root", platform_admin=True)
    async with new_client() as c:
        await login(c, "root")
        # Chưa chọn workspace: không vào được kho
        assert (await c.get("/api/stores")).status_code == 403
        me = (await c.put("/api/auth/workspace", json={"workspace_id": str(ws)})).json()
        assert me["workspace"]["name"] == "Cửa hàng B"
        assert (await c.get("/api/stores")).status_code == 200
        # Đổi mật khẩu cấp phiên mới nhưng vẫn ở workspace đang chọn (kết quả trả về cũng vậy)
        body = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        me = (await c.post("/api/auth/password", json=body)).json()
        assert me["workspace"]["name"] == "Cửa hàng B"


async def test_daily_limit_not_reset_by_delete_or_regenerate(anon, monkeypatch):
    """Lỗi cũ: số câu đếm từ bảng messages, nên xóa hội thoại thì về 0 và Tạo lại không tính."""
    monkeypatch.setattr(get_settings(), "daily_messages_user", 2)
    monkeypatch.setattr(core_client, "stream_answer", fake_core(DOCS_ANSWER))
    me = (await register(anon)).json()
    anon.headers["X-CSRF-Token"] = me["csrf_token"]
    cid = (await anon.post("/api/conversations", json={})).json()["id"]
    url = f"/api/conversations/{cid}/messages"
    assert (await anon.post(url, json={"message": "Chào", "mode": "chat"})).status_code == 200
    # Tạo lại cũng tốn một lượt gọi Gemini nên phải tính
    body = {"message": "Chào", "mode": "chat", "regenerate": True}
    assert (await anon.post(url, json=body)).status_code == 200
    assert (await anon.get("/api/auth/me")).json()["daily_used"] == 2
    # Xóa hội thoại không trả lại lượt đã dùng
    assert (await anon.delete(f"/api/conversations/{cid}")).status_code == 204
    cid = (await anon.post("/api/conversations", json={})).json()["id"]
    resp = await anon.post(
        f"/api/conversations/{cid}/messages", json={"message": "Lại", "mode": "chat"}
    )
    assert resp.status_code == 429
