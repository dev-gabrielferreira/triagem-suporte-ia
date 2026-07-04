"""Testes da rede de segurança por regras (CA02, CA03)."""

from suporte.models import Prioridade, ResultadoTriagem, TipoResolucao
from suporte.rules import (
    aplicar_regras,
    contem_termo_critico,
    elevar_para_no_minimo,
)

TERMOS = ["sistema caiu", "perdi dados", "urgente"]


def _resultado(prioridade=Prioridade.BAIXA, confianca=0.9) -> ResultadoTriagem:
    return ResultadoTriagem(
        id="tk-1",
        tema="Outros",
        prioridade=prioridade,
        area_responsavel="Suporte N1",
        tipo_resolucao=TipoResolucao.HUMANO,
        resposta="x",
        resumo="y",
        confianca=confianca,
        requer_revisao_humana=False,
        justificativa="z",
    )


def test_detecta_termo_critico_ignorando_acentos_e_caixa():
    assert contem_termo_critico("O SISTEMA CAIU agora", TERMOS)
    assert contem_termo_critico("é urgênte demais", ["urgente"])
    assert not contem_termo_critico("tudo certo por aqui", TERMOS)


def test_elevar_para_no_minimo():
    assert elevar_para_no_minimo(Prioridade.BAIXA, Prioridade.ALTA) == Prioridade.ALTA
    assert elevar_para_no_minimo(Prioridade.CRITICA, Prioridade.ALTA) == Prioridade.CRITICA


def test_termo_critico_eleva_para_no_minimo_alta():
    r = aplicar_regras(_resultado(Prioridade.BAIXA), "o sistema caiu", TERMOS, 0.75)
    assert r.prioridade in {Prioridade.ALTA, Prioridade.CRITICA}


def test_critico_nao_rebaixa_prioridade_existente():
    r = aplicar_regras(_resultado(Prioridade.CRITICA), "urgente!!!", TERMOS, 0.75)
    assert r.prioridade == Prioridade.CRITICA


def test_confianca_abaixo_do_limiar_dispara_revisao():
    r = aplicar_regras(_resultado(confianca=0.4), "tudo ok", TERMOS, 0.75)
    assert r.requer_revisao_humana is True


def test_confianca_acima_do_limiar_nao_dispara_revisao():
    r = aplicar_regras(_resultado(confianca=0.9), "tudo ok", TERMOS, 0.75)
    assert r.requer_revisao_humana is False


def test_aplicar_regras_nao_muta_original():
    original = _resultado(Prioridade.BAIXA, confianca=0.1)
    aplicar_regras(original, "sistema caiu", TERMOS, 0.75)
    assert original.prioridade == Prioridade.BAIXA
    assert original.requer_revisao_humana is False
