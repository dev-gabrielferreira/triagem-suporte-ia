"""Casca de API REST (FastAPI) sobre o pipeline (RF18 / RNF11 / CA11).

Sem regra de negócio nova: apenas expõe o núcleo como serviço, com
autenticação por token e documentação OpenAPI/Swagger automática em ``/docs``.
Os contratos Pydantic do núcleo viram, sem retrabalho, os schemas da API.
"""

from __future__ import annotations

import hmac
import os
from functools import lru_cache

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel

from .factory import construir_pipeline
from .models import ResultadoTriagem, Ticket
from .pipeline import Metricas, Pipeline

app = FastAPI(
    title="Agente de Triagem de Tickets",
    version="0.4.0",
    description=(
        "Triagem e atendimento automático de tickets de suporte. "
        "Classifica, roteia e responde por FAQ — saída estruturada e auditável."
    ),
)


class RespostaLote(BaseModel):
    """Saída de ``POST /triar/lote``: resultados + métricas agregadas."""

    resultados: list[ResultadoTriagem]
    metricas: Metricas


@lru_cache(maxsize=1)
def _pipeline_padrao() -> Pipeline:
    return construir_pipeline()


def obter_pipeline() -> Pipeline:
    """Dependência do pipeline; sobrescrita nos testes para injetar o fake."""
    return _pipeline_padrao()


def verificar_token(x_service_token: str | None = Header(default=None)) -> None:
    """Auth entre serviços por token no header ``X-Service-Token``.

    Ausente/ inválido → 401 (CA11). O token vive só no ambiente (RNF02).
    """
    esperado = os.getenv("SERVICE_TOKEN")
    # compare_digest evita canal lateral de timing na comparação do token.
    if not esperado or not x_service_token or not hmac.compare_digest(
        x_service_token, esperado
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de serviço ausente ou inválido.",
        )


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Verificação de saúde (não exige token)."""
    return {"status": "ok"}


@app.post("/triar", response_model=ResultadoTriagem, dependencies=[Depends(verificar_token)])
def triar(ticket: Ticket, pipeline: Pipeline = Depends(obter_pipeline)) -> ResultadoTriagem:
    """Tria um único ticket."""
    return pipeline.triar(ticket)


@app.post("/triar/lote", response_model=RespostaLote, dependencies=[Depends(verificar_token)])
def triar_lote(
    tickets: list[Ticket], pipeline: Pipeline = Depends(obter_pipeline)
) -> RespostaLote:
    """Tria um lote de tickets e devolve métricas agregadas."""
    resultados, metricas = pipeline.triar_lote(tickets)
    return RespostaLote(resultados=resultados, metricas=metricas)
