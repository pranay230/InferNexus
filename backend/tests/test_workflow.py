import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_infernexus.db"
os.environ["INFERNEXUS_SECRET_KEY"] = "test-secret-key-for-tests-only"
from app.main import app
from app.database import Base, engine
import app.main as main


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    return TestClient(app)


def auth(client, email="admin@example.com"):
    response = client.post("/api/auth/register", json={"email": email, "password": "correct-horse-battery"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}, response.json()


def test_registration_login_and_admin_endpoint_permissions(client):
    headers, user = auth(client)
    assert user["user"]["role"] == "admin"
    assert client.get("/api/auth/me", headers=headers).json()["email"] == "admin@example.com"
    assert client.post("/api/auth/login", json={"email":"admin@example.com", "password":"wrong-password"}).status_code == 401
    response = client.post("/api/endpoints", headers=headers, json={"name":"Local", "provider":"ollama", "base_url":"http://localhost:11434"})
    assert response.status_code == 200
    assert response.json()["provider"] == "ollama"


def test_discovery_approval_and_conversation_ownership(client, monkeypatch):
    headers, _ = auth(client)
    endpoint = client.post("/api/endpoints", headers=headers, json={"name":"Local", "provider":"ollama", "base_url":"http://ollama:11434"}).json()

    class FakeProvider:
        async def discover(self):
            return [{"name":"qwen2.5:3b", "details":{"family":"qwen2", "parameter_size":"3B"}}]

    monkeypatch.setattr(main, "provider_for", lambda *_: FakeProvider())
    result = client.post(f"/api/endpoints/{endpoint['id']}/discover", headers=headers)
    assert result.json()["discovered"] == 1
    model = client.get("/api/admin/models", headers=headers).json()[0]
    assert client.get("/api/models", headers=headers).json() == []
    assert client.patch(f"/api/models/{model['id']}", headers=headers, json={"approved":True}).status_code == 200
    assert len(client.get("/api/models", headers=headers).json()) == 1
    conversation = client.post("/api/conversations", headers=headers, json={"model_id":model["id"]}).json()

    other_headers, _ = auth(client, "other@example.com")
    assert client.get(f"/api/conversations/{conversation['id']}", headers=other_headers).status_code == 404


def test_dashboard_reads_persisted_database(client):
    headers, _ = auth(client)
    response = client.get("/api/dashboard/summary", headers=headers)
    assert response.status_code == 200
    assert response.json()["requests"] == 0
    assert response.json()["success_rate"] == 100.0
