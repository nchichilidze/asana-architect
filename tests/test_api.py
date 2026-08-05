from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["ASANA_ARCHITECT_LLM"] = "heuristic"

from asana_architect import db as db_module
from asana_architect.models import Base
from asana_architect.seed.loader import seed_database
from asana_architect.web.app import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", future=True)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    monkeypatch.setattr(db_module, "_engine", engine)
    monkeypatch.setattr(db_module, "_SessionLocal", SessionLocal)
    monkeypatch.setattr(db_module, "DEFAULT_DB_PATH", db_path)

    session = SessionLocal()
    seed_database(session)
    session.close()

    with TestClient(app) as test_client:
        yield test_client


def test_index_serves_chat_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Asana Architect" in response.text
    assert 'id="prompt"' in response.text


def test_api_generate_returns_sequence(client):
    response = client.post(
        "/api/generate",
        json={"prompt": "20 minute gentle flow with hip openers"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "heuristic"
    assert "hip_opener" in payload["intent"]["focus_tags"]
    assert payload["intent"]["target_duration_minutes"] == 20
    assert "mountain_pose" in payload["sequence"]
    assert "savasana" in payload["sequence"]
    assert "Total:" in payload["sequence"]


def test_api_generate_rejects_empty_prompt(client):
    response = client.post("/api/generate", json={"prompt": "   "})
    assert response.status_code == 422
