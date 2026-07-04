"""LLM de demonstração offline, determinístico e sem rede.

Serve a dois propósitos:

1. **Demo "clica e roda"**: quando nenhum provedor está configurado, o CLI e a
   interface usam este backend, de modo que dá para experimentar o sistema sem
   chave de API (claramente rotulado como demonstração).
2. **Núcleo dos testes**: a mesma heurística alimenta as fixtures, então a
   suíte exercita um caminho realista (CA08).

Não é um classificador "de verdade" — é uma heurística por palavra-chave, boa
o bastante para demonstrar o fluxo de ponta a ponta.
"""

from __future__ import annotations

import json
import re
import unicodedata

_RE_TICKET = re.compile(r'Ticket:\s*"(.*?)"', re.DOTALL)
_RE_PERGUNTA = re.compile(r'Pergunta:\s*"(.*?)"', re.DOTALL)

# Termos de domínio usados para casar ticket ↔ FAQ na confirmação.
_DOMINIO = {
    "senha", "login", "acessar", "acesso", "fatura", "boleto", "cobranca",
    "pagamento", "relatorio", "exportar", "usuario", "usuarios", "equipe",
    "plano", "planos", "modulo", "upgrade", "contratar", "2fa", "cancelar",
}


def _norm(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _tokens(texto: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _norm(texto)))


def _classificacao(texto: str) -> dict:
    t = _norm(texto)

    def tem(*chaves: str) -> bool:
        return any(_norm(c) in t for c in chaves)

    rascunho = "Obrigado pelo contato; já estamos analisando seu caso."
    if tem("caiu", "parou", "fora do ar", "travou", "produção parada"):
        return _c("Bug / Erro no produto", "Crítica", "Engenharia", 0.93, rascunho)
    if tem("erro", "bug", "500", "não funciona"):
        return _c("Bug / Erro no produto", "Alta", "Engenharia", 0.85, rascunho)
    if tem("senha", "login", "acessar", "acesso"):
        return _c("Acesso e login", "Baixa", "Suporte N1", 0.9, rascunho)
    if tem("fatura", "valor", "cobran", "boleto", "pagamento"):
        return _c("Faturamento", "Alta", "Financeiro", 0.88, rascunho)
    if tem("contratar", "modulo", "plano", "upgrade", "assinar", "integração"):
        return _c("Contratação / Upgrade", "Média", "Comercial", 0.8, rascunho)
    if tem("relatorio", "exportar", "usuario", "equipe"):
        return _c("Dúvida de uso", "Baixa", "Suporte N1", 0.82, rascunho)
    return _c("Outros", "Média", "Suporte N1", 0.5,
              "Pode detalhar um pouco mais a sua solicitação?")


def _c(tema, prioridade, area, conf, rascunho) -> dict:
    return {
        "tema": tema,
        "prioridade": prioridade,
        "area_responsavel": area,
        "resumo": "Resumo sintético do ticket (demo).",
        "contexto_extraido": {},
        "confianca": conf,
        "justificativa": "Classificação heurística (modo demo).",
        "rascunho": rascunho,
    }


def _confirmacao(prompt: str) -> dict:
    perguntas = _RE_PERGUNTA.findall(prompt)
    tickets = _RE_TICKET.findall(prompt)
    if not perguntas or not tickets:
        return {"resolve": False, "confianca": 0.2}
    comuns = (_tokens(tickets[0]) & _tokens(perguntas[0])) & _DOMINIO
    return {"resolve": True, "confianca": 0.95} if comuns else {"resolve": False, "confianca": 0.2}


def responder_demo(prompt: str) -> str:
    """Roteia o prompt para classificação ou confirmação de FAQ."""
    if "FAQ candidata" in prompt:
        return json.dumps(_confirmacao(prompt))
    tickets = _RE_TICKET.findall(prompt)
    return json.dumps(_classificacao(tickets[-1] if tickets else ""))


class DemoLLM:
    """``ClienteLLM`` offline que aplica ``responder_demo``."""

    def completar(
        self, prompt: str, *, json_mode: bool = False, temperatura: float = 0.0
    ) -> str:
        return responder_demo(prompt)
