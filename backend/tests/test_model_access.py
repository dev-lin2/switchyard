URL = "/v1/chat/completions"
USER = {"role": "user", "content": "hi"}


async def add_model(admin, name="qwen", provider="Local Ollama") -> int:
    providers = {p["name"]: p["id"] for p in (await admin.get("/api/providers")).json()}
    if provider not in providers:
        body = {"name": provider, "base_url": "http://other:11434"}
        providers[provider] = (await admin.post("/api/providers", json=body)).json()["id"]
    body = {"provider_id": providers[provider], "name": name, "num_ctx": 16384}
    return (await admin.post("/api/models", json=body)).json()["id"]


async def ids(admin, headers) -> list[str]:
    return [m["id"] for m in (await admin.get("/v1/models", headers=headers)).json()["data"]]


async def test_named_model_works_without_the_task_prompt(admin, make_key, fake):
    chat = next(e for e in (await admin.get("/api/endpoints")).json() if e["task"] == "chat")
    await admin.put("/api/endpoints/chat", json=chat | {"prompt": "Be formal."})
    headers, _ = await make_key(models=[await add_model(admin)])
    assert await ids(admin, headers) == ["chat", "qwen"]
    data = (await admin.post(URL, json={"model": "qwen", "messages": [USER]}, headers=headers)).json()
    assert data["model"] == "qwen" and [m.role for m in fake.seen[-1][1]] == ["user"]
    await admin.post(URL, json={"model": "chat", "messages": [USER]}, headers=headers)
    assert [m.role for m in fake.seen[-1][1]] == ["system", "user"]
    assert (await admin.get("/api/logs")).json()[1]["task"] == "direct"


async def test_model_details(admin, make_key):
    headers, _ = await make_key(scopes=[], models=[await add_model(admin, "org/qwen:8b")])
    data = (await admin.get("/v1/models/org/qwen:8b", headers=headers)).json()
    assert (data["id"], data["type"], data["context_length"]) == ("org/qwen:8b", "model", 16384)
    assert (await admin.get("/v1/models/nope", headers=headers)).status_code == 404


async def test_forbidden_and_unknown_models_look_the_same(admin, make_key, fake):
    await add_model(admin, "secret")
    headers, _ = await make_key()
    for name in ("secret", "no-such-model"):
        response = await admin.post(URL, json={"model": name, "messages": [USER]}, headers=headers)
        assert (response.status_code, response.json()["error"]["code"]) == (404, "model_not_found")
        assert (await admin.get(f"/v1/models/{name}", headers=headers)).status_code == 404
    assert fake.seen == []


async def test_disabled_models_cannot_be_used(admin, make_key):
    id_ = await add_model(admin)
    headers, _ = await make_key(scopes=[], models=[id_])
    model = next(m for m in (await admin.get("/api/models")).json() if m["id"] == id_)
    await admin.put(f"/api/models/{id_}", json=model | {"enabled": False})
    assert await ids(admin, headers) == []
    assert (await admin.post(URL, json={"model": "qwen", "messages": [USER]}, headers=headers)).status_code == 404


async def test_same_name_on_two_servers(admin, make_key):
    models = [await add_model(admin), await add_model(admin, provider="Other")]
    headers, _ = await make_key(scopes=[], models=models)
    assert await ids(admin, headers) == ["Local Ollama/qwen", "Other/qwen"]
    response = await admin.post(URL, json={"model": "qwen", "messages": [USER]}, headers=headers)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "model_ambiguous")
    # The full name keeps working when the other model goes away.
    await admin.delete(f"/api/models/{models[0]}")
    assert await ids(admin, headers) == ["qwen"]
    for name in ("Other/qwen", "qwen"):
        response = await admin.post(URL, json={"model": name, "messages": [USER]}, headers=headers)
        assert response.status_code == 200, name


async def test_a_model_cannot_pose_as_a_task(admin, make_key, fake):
    headers, _ = await make_key(scopes=[], models=[await add_model(admin, "coding")])
    assert await ids(admin, headers) == ["Local Ollama/coding"]
    assert (await admin.post(URL, json={"model": "coding", "messages": [USER]}, headers=headers)).status_code == 403


async def test_editing_a_key(admin, make_key):
    id_ = await add_model(admin)
    headers, key = await make_key()
    path, body = f"/api/keys/{key['id']}", {"name": "app", "scopes": [], "model_ids": [id_]}
    assert (await admin.put(path, json=body)).json()["model_ids"] == [id_]
    assert await ids(admin, headers) == ["qwen"]
    assert (await admin.put(path, json=body | {"model_ids": [999]})).status_code == 404
    assert (await admin.put(path, json=body | {"model_ids": []})).status_code == 422
    assert (await admin.delete(f"/api/models/{id_}")).status_code == 204
    assert await ids(admin, headers) == []
    await admin.post(f"{path}/revoke")
    assert (await admin.put(path, json=body)).status_code == 409


async def test_only_admins_edit_keys(admin, make_key):
    _, key = await make_key()
    viewer = {"email": "viewer@example.com", "password": "a-long-password"}
    await admin.post("/api/users", json=viewer)
    await admin.post("/api/auth/login", json=viewer)
    assert (await admin.put(f"/api/keys/{key['id']}", json={"name": "x", "scopes": ["chat"]})).status_code == 403
