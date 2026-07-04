"""Deflexão por FAQ em dois estágios (RF05–RF07, CA04).

1. **Busca semântica** (embeddings locais): recupera a FAQ candidata mais
   próxima do ticket, entendendo paráfrases.
2. **Confirmação pelo LLM**: pergunta se a candidata realmente resolve o
   ticket (sim/não + confiança).

Os dois juntos evitam a FAQ "parecida porém errada" (busca sozinha) e a
política inventada (LLM solto): só entra resposta automática oficial, e só
quando cabe.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from .config import ConfigNegocio
from .embeddings import Embeddings, similaridade_cosseno
from .llm_client import ClienteLLM
from .models import ItemFAQ, Ticket
from .parsing import ErroParsing, extrair_json

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CorrespondenciaFAQ:
    """FAQ confirmada como resposta para o ticket."""

    item: ItemFAQ
    confianca: float


class IndiceFAQ:
    """Pré-computa os vetores das FAQs para reuso entre tickets."""

    def __init__(self, faqs: tuple[ItemFAQ, ...], embeddings: Embeddings) -> None:
        self.faqs = faqs
        self.embeddings = embeddings
        textos = [f"{f.pergunta} {' '.join(f.tags)}" for f in faqs]
        self._vetores = embeddings.encode(textos) if faqs else []

    def candidata(self, texto_ticket: str) -> tuple[ItemFAQ, float] | None:
        """Estágio 1: melhor candidata por similaridade de cosseno."""
        if not self.faqs:
            return None
        vetor = self.embeddings.encode([texto_ticket])[0]
        melhor_i, melhor_sim = -1, -1.0
        for i, vfaq in enumerate(self._vetores):
            sim = similaridade_cosseno(vetor, vfaq)
            if sim > melhor_sim:
                melhor_i, melhor_sim = i, sim
        return self.faqs[melhor_i], melhor_sim


def _prompt_confirmacao(ticket: Ticket, item: ItemFAQ) -> str:
    return f"""\
Você decide se uma resposta de FAQ resolve um ticket de suporte. Responda \
APENAS com JSON no formato {{"resolve": true|false, "confianca": <0..1>}}.

Ticket: "{ticket.texto}"

FAQ candidata:
Pergunta: "{item.pergunta}"
Resposta: "{item.resposta}"

A resposta da FAQ resolve diretamente o que o ticket pede?
"""


def confirmar(
    ticket: Ticket, item: ItemFAQ, cliente: ClienteLLM
) -> tuple[bool, float]:
    """Estágio 2: o LLM confirma se a FAQ resolve o ticket."""
    try:
        bruto = cliente.completar(
            _prompt_confirmacao(ticket, item), json_mode=True, temperatura=0.0
        )
        dados = extrair_json(bruto)
        return bool(dados.get("resolve", False)), float(dados.get("confianca", 0.0))
    except (ErroParsing, KeyError, ValueError, TypeError) as exc:
        logger.warning("Confirmação de FAQ inválida: %s", exc)
        return False, 0.0


def deflexionar(
    ticket: Ticket,
    indice: IndiceFAQ,
    cliente: ClienteLLM,
    config: ConfigNegocio,
    *,
    limiar_similaridade: float = 0.35,
) -> CorrespondenciaFAQ | None:
    """Tenta resolver o ticket por FAQ; devolve a correspondência ou None.

    Só aceita quando a busca traz uma candidata acima do limiar de
    similaridade **e** o LLM confirma com confiança ≥ limiar de negócio.
    """
    candidata = indice.candidata(ticket.texto)
    if candidata is None:
        return None
    item, similaridade = candidata
    if similaridade < limiar_similaridade:
        return None

    resolve, confianca = confirmar(ticket, item, cliente)
    if resolve and confianca >= config.limiar_confianca:
        return CorrespondenciaFAQ(item=item, confianca=confianca)
    return None
