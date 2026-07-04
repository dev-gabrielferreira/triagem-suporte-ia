"""Cliente LLM compatível com OpenAI, injetável e com fake para testes.

A origem do modelo (gratuito, BYOK ou local via Ollama) é só configuração:
muda ``base_url``/``model``/``api_key`` em ``ConfigLLM`` e nada mais no código
(RNF03). A chave nunca é registrada em log nem exposta em ``repr`` (RNF02/CA10).
"""

from __future__ import annotations

import json
import logging
import time
from typing import Protocol, runtime_checkable

from .models import ConfigLLM
from .ratelimit import RateLimiter

logger = logging.getLogger(__name__)


class ErroLLM(RuntimeError):
    """Falha ao obter resposta do LLM após as tentativas."""


@runtime_checkable
class ClienteLLM(Protocol):
    """Interface mínima que o pipeline consome (permite fake nos testes)."""

    def completar(
        self, prompt: str, *, json_mode: bool = False, temperatura: float = 0.0
    ) -> str:
        """Devolve o texto de resposta do modelo para um único prompt."""
        ...


class ClienteOpenAICompat:
    """Cliente real contra qualquer endpoint compatível com OpenAI.

    Usa ``/chat/completions``. Faz retry com backoff exponencial em falhas
    transitórias de rede/servidor. A ``api_key`` fica encapsulada e jamais
    aparece em ``repr`` ou em log.
    """

    def __init__(
        self,
        config: ConfigLLM,
        *,
        timeout: float = 30.0,
        max_tentativas: int = 3,
    ) -> None:
        self._config = config
        self._timeout = timeout
        self._max_tentativas = max_tentativas

    def __repr__(self) -> str:  # nunca vaza a chave (CA10)
        return (
            f"ClienteOpenAICompat(base_url={self._config.base_url!r}, "
            f"model={self._config.model!r}, origem_chave="
            f"{self._config.origem_chave!r}, api_key='***')"
        )

    def completar(
        self, prompt: str, *, json_mode: bool = False, temperatura: float = 0.0
    ) -> str:
        import httpx  # import tardio: núcleo importável sem a dependência

        url = f"{self._config.base_url.rstrip('/')}/chat/completions"
        corpo: dict = {
            "model": self._config.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperatura,
        }
        if json_mode:
            corpo["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {self._config.api_key}"}

        ultimo_erro: Exception | None = None
        for tentativa in range(1, self._max_tentativas + 1):
            try:
                resp = httpx.post(
                    url, json=corpo, headers=headers, timeout=self._timeout
                )
                # 4xx (exceto 429) é erro do pedido — não adianta repetir.
                if 400 <= resp.status_code < 500 and resp.status_code != 429:
                    raise ErroLLM(
                        f"Requisição rejeitada pelo provedor (HTTP "
                        f"{resp.status_code}). Verifique a chave/modelo."
                    )
                resp.raise_for_status()
                dados = resp.json()
                return dados["choices"][0]["message"]["content"]
            except ErroLLM:
                raise
            except Exception as exc:  # noqa: BLE001 — registra causa sem a chave
                ultimo_erro = exc
                # Atenção: logamos só o tipo/mensagem do erro, nunca o header.
                logger.warning(
                    "Falha na chamada ao LLM (tentativa %d/%d): %s",
                    tentativa,
                    self._max_tentativas,
                    exc,
                )
                if tentativa < self._max_tentativas:
                    time.sleep(min(2 ** (tentativa - 1), 8))

        raise ErroLLM(
            f"LLM indisponível após {self._max_tentativas} tentativas"
        ) from ultimo_erro


class FakeLLM:
    """LLM falso e determinístico para testes (CA08).

    Aceita uma lista de respostas (consumidas em ordem) ou um callable que
    recebe o prompt e devolve a resposta. Permite simular JSON válido,
    JSON inválido (para exercitar retry) e abstenção.
    """

    def __init__(
        self,
        respostas: list[str] | None = None,
        *,
        responder=None,
    ) -> None:
        self._respostas = list(respostas or [])
        self._responder = responder
        self.chamadas: list[str] = []

    def completar(
        self, prompt: str, *, json_mode: bool = False, temperatura: float = 0.0
    ) -> str:
        self.chamadas.append(prompt)
        if self._responder is not None:
            return self._responder(prompt)
        if self._respostas:
            return self._respostas.pop(0)
        return json.dumps({})


class ClienteComLimite:
    """Decora um ``ClienteLLM`` aplicando um limitador antes de cada chamada.

    Usado só no caminho da **chave compartilhada** (RF15): se o orçamento da
    janela estourar, ``RateLimiter.registrar`` levanta ``LimiteExcedido`` com
    orientação ao BYOK (CA09). O BYOK não passa por aqui.
    """

    def __init__(self, base: ClienteLLM, limiter: RateLimiter) -> None:
        self._base = base
        self._limiter = limiter

    def completar(
        self, prompt: str, *, json_mode: bool = False, temperatura: float = 0.0
    ) -> str:
        self._limiter.registrar()  # pode levantar LimiteExcedido
        return self._base.completar(
            prompt, json_mode=json_mode, temperatura=temperatura
        )


def cliente_de_config(config: ConfigLLM) -> ClienteLLM:
    """Fábrica do cliente real a partir da configuração."""
    return ClienteOpenAICompat(config)
