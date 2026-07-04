"""Testes da casca de API REST (CA11), com pipeline fake injetado."""

import pytest
from fastapi.testclient import TestClient

from suporte.api import app, obter_pipeline
from suporte.pipeline import Pipeline

TOKEN = "token-de-teste"


@pytest.fixture
def client(fake_llm, config, faqs, embeddings, monkeypatch):
    monkeypatch.setenv("SERVICE_TOKEN", TOKEN)
    pipeline = Pipeline(fake_llm, config, faqs, embeddings)
    app.dependency_overrides[obter_pipeline] = lambda: pipeline
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_healthz_nao_exige_token(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_triar_com_token_devolve_resultado(client):
    resp = client.post(
        "/triar",
        headers={"X-Service-Token": TOKEN},
        json={"id": "tk-1", "texto": "Esqueci minha senha, como redefinir?"},
    )
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["id"] == "tk-1"
    assert corpo["tipo_resolucao"] == "Resposta automática"
    assert corpo["faq_id"]


def test_triar_sem_token_retorna_401(client):
    resp = client.post("/triar", json={"id": "x", "texto": "oi"})
    assert resp.status_code == 401


def test_triar_token_invalido_retorna_401(client):
    resp = client.post(
        "/triar",
        headers={"X-Service-Token": "errado"},
        json={"id": "x", "texto": "oi"},
    )
    assert resp.status_code == 401


def test_corpo_invalido_retorna_422(client):
    # Falta o campo obrigatório "texto".
    resp = client.post(
        "/triar", headers={"X-Service-Token": TOKEN}, json={"id": "x"}
    )
    assert resp.status_code == 422


def test_triar_lote_devolve_metricas(client):
    resp = client.post(
        "/triar/lote",
        headers={"X-Service-Token": TOKEN},
        json=[
            {"id": "a", "texto": "Esqueci minha senha"},
            {"id": "b", "texto": "O sistema caiu e parou tudo"},
        ],
    )
    assert resp.status_code == 200
    corpo = resp.json()
    assert len(corpo["resultados"]) == 2
    assert corpo["metricas"]["total"] == 2


def test_openapi_disponivel(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    assert "/triar" in resp.json()["paths"]
