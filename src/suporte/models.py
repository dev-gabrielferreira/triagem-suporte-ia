"""Contratos Pydantic do sistema (SPEC §6).

Estes modelos são a única fonte de verdade dos dados que circulam entre
ingestão, classificação, deflexão e saída — e também viram, sem retrabalho,
os schemas da API REST (FastAPI) e da documentação OpenAPI.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Prioridade(str, Enum):
    """Prioridade atribuída ao ticket (RF03)."""

    BAIXA = "Baixa"
    MEDIA = "Média"
    ALTA = "Alta"
    CRITICA = "Crítica"


class TipoResolucao(str, Enum):
    """Caminho de resolução do ticket (RF07/RF08)."""

    AUTOMATICA = "Resposta automática"
    HUMANO = "Encaminhado para humano"


class Ticket(BaseModel):
    """Ticket de suporte em texto livre, já normalizado (RF01)."""

    id: str
    texto: str
    canal: str | None = None
    remetente: str | None = None
    assunto: str | None = None
    recebido_em: datetime | None = None


class ItemFAQ(BaseModel):
    """Par pergunta → resposta curado do banco de FAQ (RF05)."""

    id: str
    pergunta: str
    resposta: str
    area: str
    tags: list[str] = Field(default_factory=list)

    @field_validator("pergunta", "resposta")
    @classmethod
    def _normalizar_texto(cls, valor: str) -> str:
        # Escalares YAML dobrados (">") deixam espaços/quebras nas pontas.
        return " ".join(valor.split())


class ResultadoTriagem(BaseModel):
    """Decisão estruturada produzida para cada ticket (RF02–RF12).

    Toda saída do pipeline valida contra este contrato; em caso de falha
    de formato persistente, o pipeline aplica um fallback que continua
    aderente a este schema (RNF01 / CA01).
    """

    id: str
    tema: str
    prioridade: Prioridade
    area_responsavel: str
    tipo_resolucao: TipoResolucao
    faq_id: str | None = None
    resposta: str
    contexto_extraido: dict[str, str] = Field(default_factory=dict)
    resumo: str
    confianca: float = Field(ge=0, le=1)
    requer_revisao_humana: bool
    justificativa: str


class ConfigLLM(BaseModel):
    """Configuração do cliente LLM compatível com OpenAI (RF19 / RNF03).

    A origem do modelo é só configuração: trocar entre provedor gratuito,
    BYOK ou local (Ollama) não muda nada fora de ``llm_client``/config.
    """

    base_url: str
    model: str
    api_key: str
    # "compartilhada" | "byok" | "local"
    origem_chave: str = "compartilhada"
