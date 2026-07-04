"""Testes dos contratos Pydantic (§6 / CA01 parcial)."""

import pytest
from pydantic import ValidationError

from suporte.models import (
    Prioridade,
    ResultadoTriagem,
    Ticket,
    TipoResolucao,
)


def _resultado(**overrides) -> ResultadoTriagem:
    base = dict(
        id="tk-1",
        tema="Acesso e login",
        prioridade=Prioridade.BAIXA,
        area_responsavel="Suporte N1",
        tipo_resolucao=TipoResolucao.HUMANO,
        resposta="ok",
        resumo="resumo",
        confianca=0.5,
        requer_revisao_humana=False,
        justificativa="porque sim",
    )
    base.update(overrides)
    return ResultadoTriagem(**base)


def test_enums_tem_valores_em_portugues():
    assert Prioridade.CRITICA.value == "Crítica"
    assert TipoResolucao.AUTOMATICA.value == "Resposta automática"


@pytest.mark.parametrize("valor", [-0.01, 1.01, 2.0])
def test_confianca_fora_da_faixa_e_rejeitada(valor):
    with pytest.raises(ValidationError):
        _resultado(confianca=valor)


def test_confianca_nos_limites_e_aceita():
    assert _resultado(confianca=0.0).confianca == 0.0
    assert _resultado(confianca=1.0).confianca == 1.0


def test_ticket_minimo_valido():
    t = Ticket(id="x", texto="oi")
    assert t.canal is None and t.recebido_em is None


def test_contexto_extraido_default_independente():
    a, b = _resultado(), _resultado()
    a.contexto_extraido["k"] = "v"
    assert b.contexto_extraido == {}
