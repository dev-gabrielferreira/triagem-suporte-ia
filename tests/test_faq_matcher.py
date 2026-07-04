"""Testes da deflexão em dois estágios (RF05–RF07, CA04)."""

import json

from suporte.faq_matcher import IndiceFAQ, deflexionar
from suporte.llm_client import FakeLLM
from suporte.models import Ticket

from conftest import responder_inteligente


def _indice(faqs, embeddings) -> IndiceFAQ:
    return IndiceFAQ(faqs, embeddings)


def test_busca_recupera_faq_por_parafrase(faqs, embeddings):
    indice = _indice(faqs, embeddings)
    item, sim = indice.candidata("como faço para trocar minha senha de acesso?")
    assert item.id in {"faq-001", "faq-002"}
    assert sim > 0.35


def test_deflexao_confirma_faq_correta(faqs, embeddings, config):
    indice = _indice(faqs, embeddings)
    fake = FakeLLM(responder=responder_inteligente)
    ticket = Ticket(id="t", texto="Esqueci minha senha, como redefinir o acesso?")
    corresp = deflexionar(ticket, indice, fake, config)
    assert corresp is not None
    assert corresp.item.id in {"faq-001", "faq-002"}
    assert corresp.confianca >= config.limiar_confianca


def test_deflexao_rejeita_parecida_porem_errada(faqs, embeddings, config):
    indice = _indice(faqs, embeddings)
    # LLM sempre nega: simula a candidata "parecida porém errada".
    fake = FakeLLM(responder=lambda p: json.dumps({"resolve": False, "confianca": 0.1}))
    ticket = Ticket(id="t", texto="Esqueci minha senha")
    assert deflexionar(ticket, indice, fake, config) is None


def test_deflexao_none_sem_candidata_relevante(faqs, embeddings, config):
    indice = _indice(faqs, embeddings)
    fake = FakeLLM(responder=responder_inteligente)
    ticket = Ticket(id="t", texto="zzzz qqqq wwww nenhum termo conhecido aqui")
    assert deflexionar(ticket, indice, fake, config) is None


def test_indice_vazio_nao_quebra(embeddings, config):
    indice = IndiceFAQ((), embeddings)
    fake = FakeLLM(responder=responder_inteligente)
    assert indice.candidata("qualquer coisa") is None
    assert deflexionar(Ticket(id="t", texto="oi"), indice, fake, config) is None
