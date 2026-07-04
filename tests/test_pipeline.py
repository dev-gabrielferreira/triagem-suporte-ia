"""Testes de integração do pipeline com LLM fake (CA01, CA02, CA04–CA08)."""

import csv
from pathlib import Path

from suporte.ingest import ler_csv
from suporte.models import Prioridade, ResultadoTriagem, Ticket, TipoResolucao
from suporte.pipeline import exportar_csv, exportar_json

CSV_EXEMPLO = Path(__file__).resolve().parents[1] / "data" / "exemplos" / "tickets.csv"


def test_lote_de_exemplo_valida_todos_contra_o_schema(pipeline):
    tickets = ler_csv(CSV_EXEMPLO)
    resultados, metricas = pipeline.triar_lote(tickets)
    # CA01: tudo valida; CA07: N entradas → N registros.
    assert all(isinstance(r, ResultadoTriagem) for r in resultados)
    assert len(resultados) == len(tickets) == metricas.total


def test_temas_e_areas_dentro_das_listas(pipeline, config):
    tickets = ler_csv(CSV_EXEMPLO)
    resultados, _ = pipeline.triar_lote(tickets)
    for r in resultados:  # CA06
        assert r.tema in config.temas
        assert r.area_responsavel in config.areas


def test_ticket_de_faq_vira_resposta_automatica(pipeline):
    # CA04: FAQ confirmada → automática, com faq_id e resposta da FAQ.
    ticket = Ticket(id="t", texto="Esqueci minha senha, como faço para redefinir?")
    r = pipeline.triar(ticket)
    assert r.tipo_resolucao == TipoResolucao.AUTOMATICA
    assert r.faq_id is not None
    assert r.resposta.strip()
    assert r.requer_revisao_humana is False


def test_ticket_sem_faq_vai_para_humano(pipeline, config):
    # CA05: sem FAQ → humano, área válida, rascunho não vazio.
    ticket = Ticket(id="t", texto="Gostaria de deixar um feedback sobre a nova interface")
    r = pipeline.triar(ticket)
    assert r.tipo_resolucao == TipoResolucao.HUMANO
    assert r.area_responsavel in config.areas
    assert r.resposta.strip()


def test_ticket_critico_eleva_prioridade(pipeline):
    # CA02: termo crítico → prioridade Alta ou Crítica.
    ticket = Ticket(
        id="t",
        texto="O sistema caiu e parou de funcionar para todos os usuários!",
    )
    r = pipeline.triar(ticket)
    assert r.prioridade in {Prioridade.ALTA, Prioridade.CRITICA}


def test_metricas_consistentes(pipeline):
    tickets = ler_csv(CSV_EXEMPLO)
    _, m = pipeline.triar_lote(tickets)
    assert 0.0 <= m.taxa_deflexao <= 1.0
    assert 0.0 <= m.taxa_revisao <= 1.0
    assert sum(m.por_area.values()) == m.total
    assert sum(m.por_prioridade.values()) == m.total


def test_exportacoes_csv_e_json(pipeline, tmp_path):
    tickets = ler_csv(CSV_EXEMPLO)
    resultados, metricas = pipeline.triar_lote(tickets)

    csv_path = tmp_path / "out.csv"
    json_path = tmp_path / "out.json"
    exportar_csv(resultados, csv_path)
    exportar_json(resultados, metricas, json_path)

    with csv_path.open(encoding="utf-8", newline="") as f:
        linhas = list(csv.reader(f))
    assert len(linhas) == len(resultados) + 1  # + cabeçalho
    assert json_path.exists() and json_path.stat().st_size > 0
