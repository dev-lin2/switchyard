"""Checks /v1 against its own Swagger description. New endpoints are picked up without changing this file."""

import pytest
import requests
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis import checks

from app.main import app
from app.modules.public.schemas import ChatOut

schema = schemathesis.openapi.from_asgi("/openapi.json", app)
OPERATIONS = [
    (f"{method.upper()} {path}", operation)
    for path, methods in app.openapi()["paths"].items()
    for method, operation in methods.items()
]


@pytest.fixture
async def headers(admin, make_key):
    model = (await admin.get("/api/models")).json()[0]
    await admin.post("/api/agents", json={"name": "Helper", "instructions": "Help.", "model_id": model["id"]})
    headers, _ = await make_key(limit=10_000)
    await admin.post("/v1/agents/1/runs", json={"input": "go"}, headers=headers)
    return headers


@schema.parametrize()
@settings(max_examples=25, deadline=None, derandomize=True, suppress_health_check=[HealthCheck.function_scoped_fixture])
async def test_replies_match_the_reference(case, headers, client):
    """Sends generated requests, good and bad. Every reply must be one the reference describes, and never a crash."""
    # Schemathesis describes requests for the requests library, so that library encodes them, files included.
    sent = requests.Request(**case.as_transport_kwargs(base_url="http://test", headers=headers)).prepare()
    response = await client.request(sent.method, sent.url, headers=dict(sent.headers), content=sent.body)
    case.validate_response(
        response,
        checks=[
            checks.not_a_server_error,
            checks.status_code_conformance,
            checks.content_type_conformance,
            checks.response_schema_conformance,
        ],
    )


@pytest.mark.parametrize("name,operation", OPERATIONS, ids=[name for name, _ in OPERATIONS])
def test_app_endpoint_is_documented(name, operation):
    assert " /v1/" in name, "Only the app API belongs in the reference."
    assert operation.get("tags"), "Add tags=[...] to the route."
    assert operation.get("description"), "Add a docstring that says what it does."
    assert operation.get("security") == [{"HTTPBearer": []}], "Put it on the public router, so Authorize works."


async def test_swagger_page_opens(client):
    assert (await client.get("/docs")).status_code == 200


async def test_chat_answer_matches_its_documentation(admin, headers):
    body = {"messages": [{"role": "user", "content": "Hi"}]}
    answer = (await admin.post("/v1/chat/completions", json=body, headers=headers)).json()
    assert ChatOut.model_validate(answer).model_dump(exclude_none=True) == answer
