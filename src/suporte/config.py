"""Carregamento de configuração: listas fechadas, FAQ e variáveis de ambiente.

Temas, áreas, limiar, termos críticos e o banco de FAQ ficam fora do código
(``data/config.yaml`` e ``data/faq.yaml``). Segredos vêm do ambiente (RNF02):
chave do LLM e ``SERVICE_TOKEN`` nunca são versionados.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from .models import ConfigLLM, ItemFAQ

# Diretório de dados: env SUPORTE_DATA_DIR tem prioridade (necessário quando o
# pacote roda instalado, ex.: no container). Senão, usa data/ na raiz do repo
# (.../src/suporte/config.py sobe 3 níveis).
def _dir_dados_padrao() -> Path:
    env = os.getenv("SUPORTE_DATA_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data"


_DIR_DADOS = _dir_dados_padrao()


class ConfigNegocio(BaseModel):
    """Parâmetros de negócio e listas fechadas (SPEC §6)."""

    temas: list[str]
    areas: list[str]
    limiar_confianca: float = Field(ge=0, le=1, default=0.75)
    termos_criticos: list[str] = Field(default_factory=list)


def _carregar_yaml(caminho: Path):
    with caminho.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=None)
def carregar_config(caminho: str | Path | None = None) -> ConfigNegocio:
    """Lê e valida ``config.yaml``. Resultado é cacheado por caminho.

    O env ``LIMIAR_CONFIANCA``, se definido, tem prioridade sobre o YAML.
    """
    caminho = Path(caminho) if caminho else _DIR_DADOS / "config.yaml"
    dados = _carregar_yaml(caminho)
    config = ConfigNegocio.model_validate(dados)
    bruto = os.getenv("LIMIAR_CONFIANCA")
    if bruto:
        config = config.model_copy(update={"limiar_confianca": float(bruto)})
    return config


@lru_cache(maxsize=None)
def carregar_faq(caminho: str | Path | None = None) -> tuple[ItemFAQ, ...]:
    """Lê e valida ``faq.yaml``; cada item vira um ``ItemFAQ`` (RF05).

    Retorna uma tupla (imutável/hasheável) para ser compatível com o cache.
    """
    caminho = Path(caminho) if caminho else _DIR_DADOS / "faq.yaml"
    dados = _carregar_yaml(caminho) or []
    itens = [ItemFAQ.model_validate(item) for item in dados]
    return tuple(itens)


def config_llm_do_ambiente() -> ConfigLLM:
    """Monta ``ConfigLLM`` a partir do ambiente (provedor compartilhado)."""
    return ConfigLLM(
        base_url=os.getenv("LLM_BASE_URL", ""),
        model=os.getenv("LLM_MODEL", ""),
        api_key=os.getenv("LLM_API_KEY", ""),
        origem_chave="compartilhada",
    )
