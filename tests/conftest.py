"""Fixtures compartilhadas (CA08).

O LLM fake reaproveita a heurística offline empacotada em ``suporte.demo``,
de modo que a suíte exercita o mesmo código do modo demo do CLI/interface.
"""

from __future__ import annotations

import pytest

from suporte.config import ConfigNegocio, carregar_config, carregar_faq
from suporte.demo import responder_demo
from suporte.embeddings import EmbeddingsFake
from suporte.llm_client import FakeLLM
from suporte.pipeline import Pipeline

# Alias mantido por compatibilidade com testes que o importam.
responder_inteligente = responder_demo


@pytest.fixture
def config() -> ConfigNegocio:
    return carregar_config()


@pytest.fixture
def faqs():
    return carregar_faq()


@pytest.fixture
def embeddings() -> EmbeddingsFake:
    return EmbeddingsFake()


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM(responder=responder_demo)


@pytest.fixture
def pipeline(fake_llm, config, faqs, embeddings) -> Pipeline:
    return Pipeline(fake_llm, config, faqs, embeddings)
