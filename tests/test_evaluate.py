"""Testes do harness de avaliação rotulada (Fase 4)."""

from pathlib import Path

from suporte.evaluate import (
    ItemRotulado,
    RelatorioAvaliacao,
    avaliar,
    carregar_rotulos,
    formatar_relatorio,
)

ROTULOS = Path(__file__).resolve().parents[1] / "data" / "avaliacao" / "rotulos.csv"


def test_carregar_rotulos_parseia_deflexao():
    itens = carregar_rotulos(ROTULOS)
    assert len(itens) == 10
    por_id = {i.id: i for i in itens}
    assert por_id["av-001"].deflexao is True
    assert por_id["av-003"].deflexao is False
    assert por_id["av-003"].prioridade == "Crítica"


def test_avaliacao_metricas_em_faixa(pipeline):
    rel = avaliar(carregar_rotulos(ROTULOS), pipeline)
    assert rel.total == 10
    for acc in (rel.acuracia_tema, rel.acuracia_area, rel.acuracia_prioridade):
        assert 0.0 <= acc <= 1.0
    for metr in (rel.deflexao_precisao, rel.deflexao_recall, rel.deflexao_f1):
        assert 0.0 <= metr <= 1.0
    # A matriz de confusão soma o total.
    assert rel.deflexao_vp + rel.deflexao_fp + rel.deflexao_vn + rel.deflexao_fn == 10


def test_avaliacao_demo_tem_qualidade_razoavel(pipeline):
    # Não é um modelo real, mas a heurística deve acertar a maioria dos temas.
    rel = avaliar(carregar_rotulos(ROTULOS), pipeline)
    assert rel.acuracia_tema >= 0.7
    assert rel.deflexao_recall >= 0.5


def test_metricas_perfeitas_quando_modelo_bate_no_gold():
    rel = RelatorioAvaliacao(
        total=2,
        acuracia_tema=1.0,
        acuracia_area=1.0,
        acuracia_prioridade=1.0,
        deflexao_vp=1,
        deflexao_fp=0,
        deflexao_vn=1,
        deflexao_fn=0,
    )
    assert rel.deflexao_precisao == 1.0
    assert rel.deflexao_recall == 1.0
    assert rel.deflexao_f1 == 1.0


def test_formatar_relatorio_inclui_secoes(pipeline):
    texto = formatar_relatorio(avaliar(carregar_rotulos(ROTULOS), pipeline))
    assert "Acurácia de tema" in texto
    assert "Deflexão" in texto
