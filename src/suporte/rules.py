"""Rede de segurança por regras, determinística e independente do modelo.

A lógica crítica do negócio (elevar prioridade de tickets críticos e
disparar revisão humana abaixo do limiar) fica aqui, fora do LLM, para ser
previsível e testável (SPEC §7, CA02, CA03).
"""

from __future__ import annotations

import unicodedata

from .models import Prioridade, ResultadoTriagem

# Ordem de severidade para comparações "no mínimo Alta".
_ORDEM = {
    Prioridade.BAIXA: 0,
    Prioridade.MEDIA: 1,
    Prioridade.ALTA: 2,
    Prioridade.CRITICA: 3,
}


def _normalizar(texto: str) -> str:
    """Minúsculas e sem acentos, para casar termos de forma robusta."""
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def contem_termo_critico(texto: str, termos_criticos: list[str]) -> bool:
    """True se o texto contém qualquer termo crítico (comparação sem acento)."""
    alvo = _normalizar(texto)
    return any(_normalizar(termo) in alvo for termo in termos_criticos)


def elevar_para_no_minimo(atual: Prioridade, minima: Prioridade) -> Prioridade:
    """Devolve a maior entre ``atual`` e ``minima`` na escala de severidade."""
    return atual if _ORDEM[atual] >= _ORDEM[minima] else minima


def aplicar_regras(
    resultado: ResultadoTriagem,
    texto_ticket: str,
    termos_criticos: list[str],
    limiar_confianca: float,
) -> ResultadoTriagem:
    """Aplica a rede de segurança sobre uma decisão já produzida.

    - Termo crítico no texto → prioridade elevada para no mínimo Alta (CA02).
    - Confiança abaixo do limiar → ``requer_revisao_humana = True`` (CA03).

    Não muta o objeto recebido: devolve uma cópia ajustada.
    """
    dados = resultado.model_dump()

    if contem_termo_critico(texto_ticket, termos_criticos):
        dados["prioridade"] = elevar_para_no_minimo(
            resultado.prioridade, Prioridade.ALTA
        )

    if resultado.confianca < limiar_confianca:
        dados["requer_revisao_humana"] = True

    return ResultadoTriagem.model_validate(dados)
