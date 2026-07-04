"""Embeddings para a busca semântica da FAQ; backend configurável (RF19).

Padrão de produção: modelo multilíngue **local em CPU** (sentence-transformers),
importado de forma tardia para que o núcleo continue importável (e testável)
sem a dependência pesada. Em dev/CI usa-se ``EmbeddingsFake``, determinístico
e sem download, baseado em saco-de-palavras com hashing.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from typing import Protocol, runtime_checkable


@runtime_checkable
class Embeddings(Protocol):
    """Converte textos em vetores densos."""

    def encode(self, textos: list[str]) -> list[list[float]]:
        ...


def similaridade_cosseno(a: list[float], b: list[float]) -> float:
    """Cosseno entre dois vetores; 0.0 se algum tiver norma nula."""
    produto = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return produto / (na * nb)


def _tokenizar(texto: str) -> list[str]:
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", sem_acento)


class EmbeddingsFake:
    """Embedding determinístico por saco-de-palavras com hashing.

    Paráfrases que compartilham vocabulário ganham cosseno alto, o que basta
    para validar a lógica do ``faq_matcher`` sem baixar modelos.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def _balde(self, token: str) -> int:
        # Hash estável (independe de PYTHONHASHSEED) → resultados reprodutíveis.
        digest = hashlib.md5(token.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big") % self.dim

    def _vetor(self, texto: str) -> list[float]:
        vec = [0.0] * self.dim
        for token in _tokenizar(texto):
            vec[self._balde(token)] += 1.0
        return vec

    def encode(self, textos: list[str]) -> list[list[float]]:
        return [self._vetor(t) for t in textos]


class EmbeddingsLocais:
    """Backend real (CPU) via sentence-transformers, com import tardio."""

    def __init__(self, modelo: str) -> None:
        from sentence_transformers import SentenceTransformer

        self._modelo = SentenceTransformer(modelo, device="cpu")

    def encode(self, textos: list[str]) -> list[list[float]]:
        vetores = self._modelo.encode(textos, normalize_embeddings=True)
        return [list(map(float, v)) for v in vetores]


def construir_embeddings(modelo: str | None) -> Embeddings:
    """Fábrica: nome de modelo → backend local; vazio/None → fake."""
    if modelo:
        return EmbeddingsLocais(modelo)
    return EmbeddingsFake()
