"""Limitador de uso da chave compartilhada (RNF06 / CA09).

Janela deslizante simples: no máximo ``maximo`` chamadas a cada ``janela_s``
segundos. Estourado o limite, levanta ``LimiteExcedido`` com orientação para
o usuário trazer a própria chave (BYOK). O BYOK não passa pelo limitador.
"""

from __future__ import annotations

import os
import time
from collections import deque


class LimiteExcedido(RuntimeError):
    """Limite da chave compartilhada atingido; oriente o uso de BYOK."""

    def __init__(self, maximo: int, janela_s: float) -> None:
        super().__init__(
            f"Limite da chave compartilhada atingido "
            f"({maximo} chamadas/{janela_s:.0f}s). "
            f"Para continuar agora, use sua própria chave (BYOK) — ela é "
            f"usada só na sessão e nunca é salva."
        )
        self.maximo = maximo
        self.janela_s = janela_s


class RateLimiter:
    """Limitador por janela deslizante, thread-naive (suficiente p/ MVP)."""

    def __init__(self, maximo: int, janela_s: float, *, _relogio=time.monotonic):
        self.maximo = maximo
        self.janela_s = janela_s
        self._relogio = _relogio
        self._marcas: deque[float] = deque()

    def _expirar(self, agora: float) -> None:
        limite = agora - self.janela_s
        while self._marcas and self._marcas[0] <= limite:
            self._marcas.popleft()

    def permitido(self) -> bool:
        """True se há orçamento agora (sem consumir)."""
        self._expirar(self._relogio())
        return len(self._marcas) < self.maximo

    def registrar(self) -> None:
        """Consome uma unidade do orçamento ou levanta ``LimiteExcedido``."""
        agora = self._relogio()
        self._expirar(agora)
        if len(self._marcas) >= self.maximo:
            raise LimiteExcedido(self.maximo, self.janela_s)
        self._marcas.append(agora)


def limiter_do_ambiente() -> RateLimiter:
    """Constrói o limitador a partir de ``RATE_LIMIT_*`` (com defaults)."""
    maximo = int(os.getenv("RATE_LIMIT_MAX", "30"))
    janela = float(os.getenv("RATE_LIMIT_JANELA_S", "60"))
    return RateLimiter(maximo, janela)
