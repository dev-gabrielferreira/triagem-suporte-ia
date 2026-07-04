"""Testes de carregamento de configuração e overrides de ambiente."""

from suporte import config as cfg


def test_carregar_config_tem_listas_fechadas():
    c = cfg.carregar_config()
    assert "Suporte N1" in c.areas
    assert "Acesso e login" in c.temas


def test_limiar_confianca_env_sobrescreve_yaml(monkeypatch):
    cfg.carregar_config.cache_clear()
    monkeypatch.setenv("LIMIAR_CONFIANCA", "0.9")
    try:
        assert cfg.carregar_config().limiar_confianca == 0.9
    finally:
        cfg.carregar_config.cache_clear()  # não vaza para outros testes


def test_limiar_confianca_usa_yaml_sem_env(monkeypatch):
    cfg.carregar_config.cache_clear()
    monkeypatch.delenv("LIMIAR_CONFIANCA", raising=False)
    try:
        assert cfg.carregar_config().limiar_confianca == 0.75
    finally:
        cfg.carregar_config.cache_clear()
