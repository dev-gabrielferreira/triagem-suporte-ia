"""Montagem do pipeline real a partir de configuração e ambiente.

Concentra a fiação (config + FAQ + embeddings + cliente LLM) e a escolha da
**origem do modelo** (RF19): modo demo offline, provedor compartilhado (com
limitador, RF15) ou BYOK (chave do usuário, só em memória, sem limitador,
RF16). Testes não usam isto: injetam fakes direto no ``Pipeline``.
"""

from __future__ import annotations

import logging
import os
from functools import lru_cache

from .config import carregar_config, carregar_faq, config_llm_do_ambiente
from .demo import DemoLLM
from .embeddings import Embeddings, construir_embeddings
from .llm_client import (
    ClienteComLimite,
    ClienteLLM,
    ClienteOpenAICompat,
    cliente_de_config,
)
from .models import ConfigLLM
from .pipeline import Pipeline
from .ratelimit import RateLimiter, limiter_do_ambiente

logger = logging.getLogger(__name__)

# Rótulos de modo, expostos à UI (nunca incluem segredos).
MODO_DEMO = "demo"
MODO_COMPARTILHADA = "compartilhada"
MODO_BYOK = "byok"


def _carregar_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass


def _provedor_configurado() -> bool:
    return bool(os.getenv("LLM_BASE_URL")) and os.getenv("LLM_DEMO") != "1"


@lru_cache(maxsize=1)
def _embeddings_padrao() -> Embeddings:
    """Backend de embeddings (caro de carregar) reutilizado entre chamadas."""
    return construir_embeddings(os.getenv("EMBED_MODEL") or None)


@lru_cache(maxsize=1)
def limiter_compartilhado() -> RateLimiter:
    """Limitador único e global da chave compartilhada (RF15 / CA09)."""
    return limiter_do_ambiente()


def _cliente_compartilhado_ou_demo() -> ClienteLLM:
    if not _provedor_configurado():
        logger.warning(
            "Nenhum provedor de LLM configurado (LLM_BASE_URL vazio): "
            "usando o modo DEMO offline (heurístico, não é um modelo real)."
        )
        return DemoLLM()
    base = cliente_de_config(config_llm_do_ambiente())
    return ClienteComLimite(base, limiter_compartilhado())


def _cliente_byok(api_key: str) -> ClienteLLM:
    """Cliente com a chave do usuário; sem limitador (RF16).

    Reusa ``base_url``/``model`` do ambiente (o provedor é o mesmo); apenas a
    chave muda. A chave vive só nesta chamada/sessão e nunca é persistida.
    """
    base_url = os.getenv("LLM_BASE_URL")
    if not base_url:
        raise ValueError(
            "BYOK requer um provedor configurado em LLM_BASE_URL/LLM_MODEL."
        )
    cfg = ConfigLLM(
        base_url=base_url,
        model=os.getenv("LLM_MODEL", ""),
        api_key=api_key,
        origem_chave=MODO_BYOK,
    )
    return ClienteOpenAICompat(cfg)


def construir_pipeline(
    cliente: ClienteLLM | None = None, *, byok_key: str | None = None
) -> Pipeline:
    """Monta um ``Pipeline`` pronto para uso.

    - ``byok_key`` definido → usa a chave do usuário, sem limitador.
    - senão → provedor compartilhado (com limitador) ou modo demo offline.
    """
    _carregar_env()
    config = carregar_config()
    faqs = carregar_faq()
    embeddings = _embeddings_padrao()

    if cliente is None:
        cliente = _cliente_byok(byok_key) if byok_key else _cliente_compartilhado_ou_demo()

    return Pipeline(cliente, config, faqs, embeddings)


def info_modo(byok_key: str | None = None) -> dict[str, str]:
    """Descreve o modo ativo para a UI — sem nunca expor a chave."""
    _carregar_env()
    if byok_key:
        return {
            "modo": MODO_BYOK,
            "rotulo": "Sua chave (BYOK)",
            "detalhe": "Usada só nesta sessão, nunca salva nem registrada em log.",
        }
    if not _provedor_configurado():
        return {
            "modo": MODO_DEMO,
            "rotulo": "Demonstração offline",
            "detalhe": "Heurística determinística, sem rede — não é um modelo real.",
        }
    return {
        "modo": MODO_COMPARTILHADA,
        "rotulo": "Provedor gratuito (compartilhado)",
        "detalhe": "Sujeito a limitador e teto de uso; se esgotar, use BYOK.",
    }
