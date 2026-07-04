"""Testes do limitador da chave compartilhada (CA09)."""

import pytest

from suporte.ratelimit import LimiteExcedido, RateLimiter


class RelogioFake:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora

    def avancar(self, s: float) -> None:
        self.agora += s


def test_permite_ate_o_maximo_e_depois_bloqueia():
    rl = RateLimiter(maximo=3, janela_s=60, _relogio=RelogioFake())
    for _ in range(3):
        rl.registrar()
    with pytest.raises(LimiteExcedido) as exc:
        rl.registrar()
    # Mensagem orienta o BYOK (CA09).
    assert "BYOK" in str(exc.value)


def test_janela_desliza_e_libera_orcamento():
    relogio = RelogioFake()
    rl = RateLimiter(maximo=2, janela_s=10, _relogio=relogio)
    rl.registrar()
    rl.registrar()
    assert rl.permitido() is False
    relogio.avancar(11)  # expira as marcas antigas
    assert rl.permitido() is True
    rl.registrar()  # não levanta


def test_permitido_nao_consome():
    rl = RateLimiter(maximo=1, janela_s=10, _relogio=RelogioFake())
    assert rl.permitido() is True
    assert rl.permitido() is True
    rl.registrar()
    assert rl.permitido() is False
