"""Testes de ingestão de tickets (RF01)."""

from pathlib import Path

from suporte.ingest import ler_csv, ler_csv_texto, ler_pasta

CSV_EXEMPLO = Path(__file__).resolve().parents[1] / "data" / "exemplos" / "tickets.csv"


def test_le_csv_de_exemplo():
    tickets = ler_csv(CSV_EXEMPLO)
    assert len(tickets) == 10
    assert tickets[0].id == "tk-001"
    assert "senha" in tickets[0].texto.lower()
    assert tickets[0].canal == "email"


def test_pula_linhas_com_texto_vazio(tmp_path):
    csv = tmp_path / "t.csv"
    csv.write_text(
        "id,texto\n" "a,Tenho uma dúvida\n" "b,\n" "c,   \n",
        encoding="utf-8",
    )
    tickets = ler_csv(csv)
    assert [t.id for t in tickets] == ["a"]


def test_le_csv_de_texto_em_memoria():
    # Simula um CSV vindo de upload na interface (string, não caminho).
    conteudo = "id,texto\nu1,Esqueci a senha\nu2,Erro ao exportar\n"
    tickets = ler_csv_texto(conteudo)
    assert [t.id for t in tickets] == ["u1", "u2"]
    assert tickets[1].texto == "Erro ao exportar"


def test_le_pasta_de_txt(tmp_path):
    (tmp_path / "001.txt").write_text("Primeiro ticket", encoding="utf-8")
    (tmp_path / "002.txt").write_text("Segundo ticket", encoding="utf-8")
    (tmp_path / "vazio.txt").write_text("   ", encoding="utf-8")
    tickets = ler_pasta(tmp_path)
    assert [t.id for t in tickets] == ["001", "002"]
