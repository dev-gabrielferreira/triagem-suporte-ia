"""Avaliação contra um conjunto rotulado (roadmap Fase 4).

Mede a qualidade da triagem comparando a saída do pipeline com rótulos humanos:
acurácia de tema, área e prioridade, e a qualidade da **deflexão** (responder
por FAQ) como precisão/recall/F1. Roda com qualquer ``Pipeline`` (incl. demo),
então funciona em CI sem provedor externo.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from .models import Ticket, TipoResolucao
from .pipeline import Pipeline


class ItemRotulado(BaseModel):
    """Uma linha do gold: ticket + classificação esperada (humana)."""

    id: str
    texto: str
    tema: str
    area: str
    prioridade: str
    deflexao: bool  # True = deveria ser resolvido por resposta automática


@dataclass
class RelatorioAvaliacao:
    total: int
    acuracia_tema: float
    acuracia_area: float
    acuracia_prioridade: float
    # Deflexão como classificação binária (positivo = resposta automática).
    deflexao_vp: int
    deflexao_fp: int
    deflexao_vn: int
    deflexao_fn: int
    erros: list[str] = field(default_factory=list)

    @property
    def deflexao_precisao(self) -> float:
        denom = self.deflexao_vp + self.deflexao_fp
        return self.deflexao_vp / denom if denom else 0.0

    @property
    def deflexao_recall(self) -> float:
        denom = self.deflexao_vp + self.deflexao_fn
        return self.deflexao_vp / denom if denom else 0.0

    @property
    def deflexao_f1(self) -> float:
        p, r = self.deflexao_precisao, self.deflexao_recall
        return 2 * p * r / (p + r) if (p + r) else 0.0


_VERDADE = {"sim", "true", "1", "verdadeiro", "x"}


def carregar_rotulos(caminho: str | Path) -> list[ItemRotulado]:
    """Lê o CSV de rótulos (id, texto, tema, area, prioridade, deflexao)."""
    caminho = Path(caminho)
    with caminho.open("r", encoding="utf-8-sig", newline="") as f:
        linhas = list(csv.DictReader(f))
    return [
        ItemRotulado(
            id=l["id"],
            texto=l["texto"],
            tema=l["tema"].strip(),
            area=l["area"].strip(),
            prioridade=l["prioridade"].strip(),
            deflexao=l["deflexao"].strip().lower() in _VERDADE,
        )
        for l in linhas
    ]


def avaliar(rotulos: list[ItemRotulado], pipeline: Pipeline) -> RelatorioAvaliacao:
    """Roda o pipeline em cada rótulo e agrega as métricas."""
    acertos = {"tema": 0, "area": 0, "prioridade": 0}
    vp = fp = vn = fn = 0
    erros: list[str] = []

    for g in rotulos:
        r = pipeline.triar(Ticket(id=g.id, texto=g.texto))

        ok_tema = r.tema == g.tema
        ok_area = r.area_responsavel == g.area
        ok_prio = r.prioridade.value == g.prioridade
        acertos["tema"] += ok_tema
        acertos["area"] += ok_area
        acertos["prioridade"] += ok_prio

        deflexao_modelo = r.tipo_resolucao == TipoResolucao.AUTOMATICA
        if deflexao_modelo and g.deflexao:
            vp += 1
        elif deflexao_modelo and not g.deflexao:
            fp += 1
        elif not deflexao_modelo and not g.deflexao:
            vn += 1
        else:
            fn += 1

        if not (ok_tema and ok_area and ok_prio and deflexao_modelo == g.deflexao):
            erros.append(
                f"{g.id}: tema {r.tema!r} (esp. {g.tema!r})"
                f" | area {r.area_responsavel!r} (esp. {g.area!r})"
                f" | prio {r.prioridade.value!r} (esp. {g.prioridade!r})"
                f" | deflexao {deflexao_modelo} (esp. {g.deflexao})"
            )

    n = len(rotulos)
    return RelatorioAvaliacao(
        total=n,
        acuracia_tema=acertos["tema"] / n if n else 0.0,
        acuracia_area=acertos["area"] / n if n else 0.0,
        acuracia_prioridade=acertos["prioridade"] / n if n else 0.0,
        deflexao_vp=vp,
        deflexao_fp=fp,
        deflexao_vn=vn,
        deflexao_fn=fn,
        erros=erros,
    )


def formatar_relatorio(rel: RelatorioAvaliacao) -> str:
    """Texto legível do relatório, para o CLI."""
    linhas = [
        f"Avaliação sobre {rel.total} tickets rotulados:",
        f"  Acurácia de tema:       {rel.acuracia_tema:.0%}",
        f"  Acurácia de área:       {rel.acuracia_area:.0%}",
        f"  Acurácia de prioridade: {rel.acuracia_prioridade:.0%}",
        f"  Deflexão  precisão={rel.deflexao_precisao:.0%}"
        f"  recall={rel.deflexao_recall:.0%}  F1={rel.deflexao_f1:.0%}"
        f"  (VP={rel.deflexao_vp} FP={rel.deflexao_fp}"
        f" VN={rel.deflexao_vn} FN={rel.deflexao_fn})",
    ]
    if rel.erros:
        linhas.append(f"  Divergências ({len(rel.erros)}):")
        linhas.extend(f"    - {e}" for e in rel.erros)
    return "\n".join(linhas)
