import httpx


async def test_wrong_password_then_lockout(client):
    body = {"email": "admin@example.com", "password": "nope"}
    for _ in range(5):
        assert (await client.post("/api/auth/login", json=body)).status_code == 401
    assert (await client.post("/api/auth/login", json=body)).status_code == 429


async def test_everything_needs_sign_in(client):
    for path in (
        "/api/providers",
        "/api/keys",
        "/api/chat/models",
        "/api/chat/conversations",
        "/api/runs",
        "/api/logs",
        "/api/logs/filters",
        "/api/settings",
        "/api/health/overview",
    ):
        assert (await client.get(path)).status_code == 401, path


async def test_viewer_can_read_but_not_change(admin):
    body = {"email": "Viewer@example.com", "password": "a-long-password", "role": "viewer"}
    assert (await admin.post("/api/users", json=body)).status_code == 201
    await admin.post("/api/auth/logout")
    assert (await admin.get("/api/auth/me")).status_code == 401
    await admin.post("/api/auth/login", json=body)
    assert (await admin.get("/api/providers")).status_code == 200
    settings = (await admin.get("/api/settings")).json()
    assert (await admin.put("/api/settings", json=settings)).status_code == 403
    assert (await admin.get("/api/keys")).status_code == 403


async def test_last_admin_is_protected(admin):
    me = (await admin.get("/api/auth/me")).json()
    assert (await admin.patch(f"/api/users/{me['id']}", json={"role": "viewer"})).status_code == 409


async def test_csrf_header_required(admin):
    del admin.headers["X-Requested-With"]
    assert (await admin.post("/api/auth/logout")).status_code == 403


async def test_api_key_scope_revoke_and_rate_limit(admin, make_key):
    headers, key = await make_key(scopes=["chat"], limit=2)
    chat = {"messages": [{"role": "user", "content": "hi"}]}
    assert (await admin.post("/v1/agents/1/runs", json={"input": "x"}, headers=headers)).status_code == 403
    assert (await admin.post("/v1/chat/completions", json=chat, headers=headers)).status_code == 200
    assert (await admin.post("/v1/chat/completions", json=chat, headers=headers)).status_code == 200
    assert (await admin.post("/v1/chat/completions", json=chat, headers=headers)).status_code == 429
    await admin.post(f"/api/keys/{key['id']}/revoke")
    assert (await admin.post("/v1/chat/completions", json=chat, headers=headers)).status_code == 401
    assert "key" not in (await admin.get("/api/keys")).json()[0]


async def test_admin_changes_a_person(client, admin):
    sign_in = {"email": "viewer@example.com", "password": "a-long-password"}
    user = (await admin.post("/api/users", json=sign_in)).json()
    url = f"/api/users/{user['id']}"
    assert user["email"] in [u["email"] for u in (await admin.get("/api/users")).json()]
    assert (await admin.patch("/api/users/999", json={"role": "admin"})).status_code == 404
    assert (await admin.patch(url, json={"role": "admin"})).json()["role"] == "admin"

    async with httpx.AsyncClient(transport=client._transport, base_url="http://test", headers=client.headers) as theirs:
        await theirs.post("/api/auth/login", json=sign_in)
        assert (await theirs.get("/api/auth/me")).status_code == 200
        await admin.patch(url, json={"password": "another-long-password"})
        assert (await theirs.get("/api/auth/me")).status_code == 401  # A new password signs them out.
        new = sign_in | {"password": "another-long-password"}
        assert (await theirs.post("/api/auth/login", json=new)).status_code == 200
        assert (await admin.patch(url, json={"is_active": False})).json()["is_active"] is False
        assert (await theirs.get("/api/auth/me")).status_code == 401
        assert (await theirs.post("/api/auth/login", json=new)).status_code == 401


async def test_unknown_api_keys_are_not_found(admin):
    body = {"name": "x", "scopes": ["chat"], "model_ids": [], "rate_limit_per_minute": 1}
    assert (await admin.put("/api/keys/999", json=body)).status_code == 404
    assert (await admin.post("/api/keys/999/revoke")).status_code == 404
