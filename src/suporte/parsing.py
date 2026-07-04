"""Utilitário de parsing de JSON vindo do LLM, tolerante a ruído comum."""

from __future__ import annotations

import json
import re


class ErroParsing(ValueError):
    """A resposta do LLM não pôde ser interpretada como JSON válido."""


_CERCA = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def extrair_json(bruto: str) -> dict:
    """Extrai um objeto JSON de uma resposta de LLM.

    Lida com cercas de código (```json ... ```) e com texto antes/depois do
    objeto, pegando o primeiro bloco ``{ ... }`` balanceado.
    """
    if bruto is None:
        raise ErroParsing("resposta vazia")

    texto = bruto.strip()

    cerca = _CERCA.search(texto)
    if cerca:
        texto = cerca.group(1).strip()

    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        dados = _json_do_primeiro_objeto(texto)

    if not isinstance(dados, dict):
        raise ErroParsing("JSON não é um objeto")
    return dados


def _json_do_primeiro_objeto(texto: str) -> dict:
    inicio = texto.find("{")
    if inicio == -1:
        raise ErroParsing("nenhum objeto JSON encontrado")
    profundidade = 0
    for i in range(inicio, len(texto)):
        if texto[i] == "{":
            profundidade += 1
        elif texto[i] == "}":
            profundidade -= 1
            if profundidade == 0:
                try:
                    return json.loads(texto[inicio : i + 1])
                except json.JSONDecodeError as exc:
                    raise ErroParsing(str(exc)) from exc
    raise ErroParsing("objeto JSON não balanceado")
