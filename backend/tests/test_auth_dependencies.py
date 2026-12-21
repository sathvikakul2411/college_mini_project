from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jose import jwt

from app.config.settings import settings
from app.routes import documents
from app.utils import dependencies
from app.utils.security import create_token


@pytest.fixture
def client(monkeypatch):
    app = FastAPI()
    app.include_router(documents.router)
    monkeypatch.setattr(settings, "JWT_SECRET", "test-only-secret")
    monkeypatch.setattr(settings, "JWT_ALGORITHM", "HS256")
    return TestClient(app)


def test_upload_requires_bearer_authentication(client):
    response = client.post(
        "/api/documents/upload",
        files={"file": ("paper.pdf", b"%PDF-1.4")},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_upload_rejects_non_bearer_authentication(client):
    response = client.post(
        "/api/documents/upload",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
        files={"file": ("paper.pdf", b"%PDF-1.4")},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token_kind",
    ["invalid", "expired", "malformed_subject"],
)
def test_upload_rejects_invalid_expired_or_malformed_tokens(client, token_kind):
    if token_kind == "invalid":
        token = "not-a-jwt"
    elif token_kind == "expired":
        token = jwt.encode(
            {
                "sub": str(ObjectId()),
                "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
            },
            "test-only-secret",
            algorithm="HS256",
        )
    else:
        token = create_token({"sub": "not-an-object-id"})

    response = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("paper.pdf", b"%PDF-1.4")},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_upload_bearer_scheme_is_documented_and_authenticated_user_is_passed(
    client, monkeypatch
):
    user_id = ObjectId()
    user = {"_id": user_id, "email": "researcher@example.com", "password_hash": "hidden"}

    class FakeUsers:
        async def find_one(self, query):
            assert query == {"_id": user_id}
            return user.copy()

    monkeypatch.setattr(
        dependencies, "get_database", lambda: SimpleNamespace(users=FakeUsers())
    )
    uploaded = {}

    async def fake_upload_document(file, authenticated_user):
        uploaded["filename"] = file.filename
        uploaded["user"] = authenticated_user
        return {"id": "document-id", "status": "uploading"}

    monkeypatch.setattr(documents.document_service, "upload_document", fake_upload_document)

    response = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {create_token({'sub': str(user_id)})}"},
        files={"file": ("paper.pdf", b"%PDF-1.4")},
    )

    assert response.status_code == 200
    assert response.json() == {"id": "document-id", "status": "uploading"}
    assert uploaded["filename"] == "paper.pdf"
    assert uploaded["user"]["_id"] == user_id
    assert "password_hash" not in uploaded["user"]

    operation = client.app.openapi()["paths"]["/api/documents/upload"]["post"]
    assert operation["security"] == [{"HTTPBearer": []}]
    assert "HTTPBearer" in client.app.openapi()["components"]["securitySchemes"]
    assert not any(
        parameter.get("name") == "authorization"
        for parameter in operation.get("parameters", [])
    )
