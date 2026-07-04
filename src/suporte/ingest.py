"""Ingestão de tickets a partir de CSV ou pasta de arquivos (RF01).

Normaliza linhas heterogêneas em objetos ``Ticket`` validados. Campos
opcionais vazios viram ``None``.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from pathlib import Path

from .models import Ticket

_CAMPOS_OPCIONAIS = ("canal", "remetente", "assunto", "recebido_em")


def _linha_para_ticket(linha: dict[str, str], indice: int) -> Ticket:
    dados: dict[str, object] = {
        "id": (linha.get("id") or f"tk-{indice:04d}").strip(),
        "texto": (linha.get("texto") or "").strip(),
    }
    for campo in _CAMPOS_OPCIONAIS:
        valor = (linha.get(campo) or "").strip()
        if valor:
            dados[campo] = valor
    return Ticket.model_validate(dados)


def _tickets_de_linhas(linhas: Iterable[dict[str, str]]) -> list[Ticket]:
    return [
        _linha_para_ticket(linha, i)
        for i, linha in enumerate(linhas, start=1)
        if (linha.get("texto") or "").strip()
    ]


def ler_csv(caminho: str | Path) -> list[Ticket]:
    """Lê um CSV com cabeçalho (mínimo: ``id``, ``texto``) → lista de Tickets."""
    caminho = Path(caminho)
    with caminho.open("r", encoding="utf-8-sig", newline="") as f:
        return _tickets_de_linhas(csv.DictReader(f))


def ler_csv_texto(conteudo: str) -> list[Ticket]:
    """Lê tickets de um CSV já em memória (ex.: upload na interface)."""
    return _tickets_de_linhas(csv.DictReader(io.StringIO(conteudo)))


def ler_pasta(caminho: str | Path, *, padrao: str = "*.txt") -> list[Ticket]:
    """Lê uma pasta de arquivos de texto; cada arquivo vira um Ticket."""
    caminho = Path(caminho)
    tickets: list[Ticket] = []
    for arquivo in sorted(caminho.glob(padrao)):
        texto = arquivo.read_text(encoding="utf-8").strip()
        if texto:
            tickets.append(Ticket(id=arquivo.stem, texto=texto))
    return tickets
