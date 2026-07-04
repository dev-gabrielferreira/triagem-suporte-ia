"""Testes da seleção de origem do modelo no factory (RF15/RF16/RF19)."""

import pytest

from suporte import factory
from suporte.demo import DemoLLM
from suporte.llm_client import ClienteComLimite, ClienteOpenAICompat
from suporte.models import Ticket


@pytest.fixture(autouse=True)
def _ambiente_limpo(monkeypatch):
    # Isola cada teste do .env real e dos caches do factory.
    monkeypatch.setattr(factory, "_carregar_env", lambda: None)
    for var in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_DEMO", "EMBED_MODEL"):
        monkeypatch.delenv(var, raising=False)
    factory._embeddings_padrao.cache_clear()
    factory.limiter_compartilhado.cache_clear()
    yield
    factory._embeddings_padrao.cache_clear()
    factory.limiter_compartilhado.cache_clear()


def test_info_modo_demo_sem_provedor():
    assert factory.info_modo()["modo"] == factory.MODO_DEMO


def test_info_modo_compartilhada_com_provedor(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://api.exemplo/v1")
    assert factory.info_modo()["modo"] == factory.MODO_COMPARTILHADA


def test_info_modo_byok_nao_expoe_chave():
    info = factory.info_modo(byok_key="sk-secreta-xyz")
    assert info["modo"] == factory.MODO_BYOK
    assert "sk-secreta-xyz" not in str(info)


def test_pipeline_demo_usa_demollm():
    pipeline = factory.construir_pipeline()
    assert isinstance(pipeline.cliente, DemoLLM)


def test_pipeline_compartilhado_aplica_limitador(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://api.exemplo/v1")
    monkeypatch.setenv("LLM_MODEL", "m")
    pipeline = factory.construir_pipeline()
    assert isinstance(pipeline.cliente, ClienteComLimite)


def test_pipeline_byok_sem_limitador(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://api.exemplo/v1")
    monkeypatch.setenv("LLM_MODEL", "m")
    pipeline = factory.construir_pipeline(byok_key="sk-do-usuario")
    # BYOK não passa pelo limitador (RF16).
    assert isinstance(pipeline.cliente, ClienteOpenAICompat)
    assert not isinstance(pipeline.cliente, ClienteComLimite)


def test_byok_sem_provedor_levanta_erro():
    with pytest.raises(ValueError):
        factory.construir_pipeline(byok_key="sk-do-usuario")


def test_pipeline_demo_tria_ponta_a_ponta():
    # Garante que o caminho do factory (demo) realmente classifica.
    pipeline = factory.construir_pipeline()
    r = pipeline.triar(Ticket(id="t", texto="Esqueci minha senha, como redefinir?"))
    assert r.tipo_resolucao.value == "Resposta automática"
