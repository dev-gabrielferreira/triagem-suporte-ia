"""Testes do cliente LLM: fake e não-vazamento da chave (CA10)."""

import logging

import pytest

from suporte.llm_client import (
    ClienteComLimite,
    ClienteOpenAICompat,
    ErroLLM,
    FakeLLM,
)
from suporte.models import ConfigLLM
from suporte.ratelimit import LimiteExcedido, RateLimiter

CHAVE_SECRETA = "sk-byok-super-secreta-123456"


def test_fake_consome_respostas_em_ordem_e_registra_chamadas():
    fake = FakeLLM(["um", "dois"])
    assert fake.completar("p1") == "um"
    assert fake.completar("p2") == "dois"
    assert fake.chamadas == ["p1", "p2"]


def test_fake_com_responder_callable():
    fake = FakeLLM(responder=lambda p: p.upper())
    assert fake.completar("oi") == "OI"


def test_repr_do_cliente_mascara_a_chave():
    cfg = ConfigLLM(
        base_url="https://api.exemplo/v1",
        model="m",
        api_key=CHAVE_SECRETA,
        origem_chave="byok",
    )
    cliente = ClienteOpenAICompat(cfg)
    texto = repr(cliente)
    assert CHAVE_SECRETA not in texto
    assert "***" in texto


def test_chave_byok_nao_aparece_em_log(caplog):
    cfg = ConfigLLM(
        base_url="http://127.0.0.1:1",  # endereço que falha rápido
        model="m",
        api_key=CHAVE_SECRETA,
        origem_chave="byok",
    )
    cliente = ClienteOpenAICompat(cfg, timeout=0.1, max_tentativas=1)
    with caplog.at_level(logging.WARNING):
        try:
            cliente.completar("qualquer prompt")
        except Exception:
            pass
    assert CHAVE_SECRETA not in caplog.text


class _RespFake:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code

    def raise_for_status(self):
        raise AssertionError("não deveria ser chamado para 4xx")

    def json(self):
        return {}


def test_nao_repete_em_erro_4xx(monkeypatch):
    import suporte.llm_client as mod

    chamadas = {"n": 0}

    def fake_post(*args, **kwargs):
        chamadas["n"] += 1
        return _RespFake(401)

    # httpx é importado tardiamente dentro de completar; injeta um stub.
    import httpx

    monkeypatch.setattr(httpx, "post", fake_post)
    cfg = ConfigLLM(base_url="https://api.x/v1", model="m", api_key="k")
    cliente = mod.ClienteOpenAICompat(cfg, max_tentativas=3)
    with pytest.raises(ErroLLM):
        cliente.completar("oi")
    assert chamadas["n"] == 1  # não repetiu o 401


def test_cliente_com_limite_delega_e_passa_argumentos():
    base = FakeLLM(responder=lambda p: f"resp:{p}")
    limitado = ClienteComLimite(base, RateLimiter(maximo=10, janela_s=60))
    assert limitado.completar("oi", json_mode=True, temperatura=0.0) == "resp:oi"
    assert base.chamadas == ["oi"]


def test_cliente_com_limite_bloqueia_ao_estourar():
    base = FakeLLM(["a", "b", "c"])
    limitado = ClienteComLimite(base, RateLimiter(maximo=2, janela_s=60))
    limitado.completar("1")
    limitado.completar("2")
    with pytest.raises(LimiteExcedido):
        limitado.completar("3")
    # A 3ª chamada nem chega ao cliente base.
    assert base.chamadas == ["1", "2"]
