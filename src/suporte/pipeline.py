"""Orquestração: ingestão → classificação → deflexão → regras → saída.

Reúne os módulos do núcleo num fluxo único e calcula as métricas de operação
(RF13). É puro núcleo: recebe um ``ClienteLLM`` injetado (real ou fake), então
roda em teste sem API externa (CA08).
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from pydantic import BaseModel

from .classifier import classificar
from .config import ConfigNegocio
from .embeddings import Embeddings
from .faq_matcher import IndiceFAQ, deflexionar
from .llm_client import ClienteLLM
from .models import ItemFAQ, ResultadoTriagem, Ticket, TipoResolucao
from .rules import aplicar_regras


class Metricas(BaseModel):
    """Métricas agregadas de um lote (RF13)."""

    total: int
    respostas_automaticas: int
    taxa_deflexao: float
    requer_revisao: int
    taxa_revisao: float
    por_area: dict[str, int]
    por_prioridade: dict[str, int]


class Pipeline:
    """Triador completo, com o índice de FAQ pré-computado uma vez."""

    def __init__(
        self,
        cliente: ClienteLLM,
        config: ConfigNegocio,
        faqs: tuple[ItemFAQ, ...],
        embeddings: Embeddings,
    ) -> None:
        self.cliente = cliente
        self.config = config
        self.indice = IndiceFAQ(faqs, embeddings)

    def triar(self, ticket: Ticket) -> ResultadoTriagem:
        """Processa um ticket e devolve a decisão estruturada."""
        resultado = classificar(ticket, self.cliente, self.config)

        correspondencia = deflexionar(
            ticket, self.indice, self.cliente, self.config
        )
        if correspondencia is not None:
            item = correspondencia.item
            resultado = resultado.model_copy(
                update={
                    "tipo_resolucao": TipoResolucao.AUTOMATICA,
                    "faq_id": item.id,
                    "resposta": item.resposta,
                    "area_responsavel": item.area,
                    "confianca": correspondencia.confianca,
                    "justificativa": (
                        f"FAQ {item.id} confirmada pela busca semântica + LLM."
                    ),
                }
            )

        return aplicar_regras(
            resultado,
            ticket.texto,
            self.config.termos_criticos,
            self.config.limiar_confianca,
        )

    def triar_lote(
        self, tickets: list[Ticket]
    ) -> tuple[list[ResultadoTriagem], Metricas]:
        """Processa um lote e devolve resultados + métricas (CA07)."""
        resultados = [self.triar(t) for t in tickets]
        return resultados, calcular_metricas(resultados)


def calcular_metricas(resultados: list[ResultadoTriagem]) -> Metricas:
    """Deflexão, distribuição por área/prioridade e taxa de revisão."""
    total = len(resultados)
    automaticas = sum(
        1 for r in resultados if r.tipo_resolucao == TipoResolucao.AUTOMATICA
    )
    revisao = sum(1 for r in resultados if r.requer_revisao_humana)
    por_area = Counter(r.area_responsavel for r in resultados)
    por_prioridade = Counter(r.prioridade.value for r in resultados)
    return Metricas(
        total=total,
        respostas_automaticas=automaticas,
        taxa_deflexao=(automaticas / total if total else 0.0),
        requer_revisao=revisao,
        taxa_revisao=(revisao / total if total else 0.0),
        por_area=dict(por_area),
        por_prioridade=dict(por_prioridade),
    )


_COLUNAS_CSV = (
    "id",
    "tema",
    "prioridade",
    "area_responsavel",
    "tipo_resolucao",
    "faq_id",
    "confianca",
    "requer_revisao_humana",
    "resumo",
    "resposta",
    "justificativa",
)


def exportar_csv(resultados: list[ResultadoTriagem], caminho: str | Path) -> None:
    """Exporta os resultados em CSV (RF13)."""
    caminho = Path(caminho)
    with caminho.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=_COLUNAS_CSV)
        escritor.writeheader()
        for r in resultados:
            linha = r.model_dump(mode="json")
            escritor.writerow({c: linha.get(c, "") for c in _COLUNAS_CSV})


def exportar_json(
    resultados: list[ResultadoTriagem],
    metricas: Metricas,
    caminho: str | Path,
) -> None:
    """Exporta resultados + métricas em JSON (RF13)."""
    caminho = Path(caminho)
    payload = {
        "resultados": [r.model_dump(mode="json") for r in resultados],
        "metricas": metricas.model_dump(),
    }
    caminho.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
