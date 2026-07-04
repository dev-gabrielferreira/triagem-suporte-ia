"""Smoke da interface Streamlit via AppTest (roda o script headless)."""

import pytest

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest  # noqa: E402

APP = "app.py"


def test_app_inicia_sem_excecao():
    at = AppTest.from_file(APP).run()
    assert at.exception == []
    # Título e abas presentes.
    assert any("Triagem" in m.value for m in at.title)


def test_triagem_de_ticket_de_faq_no_app(monkeypatch):
    # Sem provedor → modo demo offline (determinístico).
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    at = AppTest.from_file(APP).run()
    at.text_area(key="texto_ticket").set_value(
        "Esqueci minha senha, como faço para redefinir?"
    ).run()
    at.button(key="btn_triar").click().run()
    assert at.exception == []
    # A resposta automática (deflexão) gera um st.success.
    textos_sucesso = " ".join(s.value for s in at.success)
    assert "automática" in textos_sucesso.lower()


def test_byok_nao_aparece_na_tela(monkeypatch):
    at = AppTest.from_file(APP).run()
    at.text_input(key="byok_key").set_value("sk-chave-secreta-do-usuario").run()
    assert at.exception == []
    # A chave não deve vazar para markdown/caption renderizados.
    blob = " ".join(m.value for m in at.markdown)
    assert "sk-chave-secreta-do-usuario" not in blob
