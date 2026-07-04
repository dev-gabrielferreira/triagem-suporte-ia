"""Classificação de tema, prioridade e área via LLM (RF02–RF04, RF09–RF12).

Monta o prompt (papel, listas fechadas, regras de prioridade, instrução de
JSON estrito e few-shots), chama o LLM com temperatura baixa, faz parse e
retry; persistindo a falha, devolve um fallback seguro que ainda valida
contra o schema (RNF01 / CA01): encaminhar para humano, prioridade Alta,
revisão obrigatória e confiança 0.
"""

from __future__ import annotations

import logging

from .config import ConfigNegocio
from .llm_client import ClienteLLM
from .models import Prioridade, ResultadoTriagem, Ticket, TipoResolucao
from .parsing import ErroParsing, extrair_json

logger = logging.getLogger(__name__)

_FEW_SHOTS = """\
Exemplos (apenas para guiar o formato):

Ticket: "O sistema caiu e parou de funcionar para todos os usuários."
{"tema":"Bug / Erro no produto","prioridade":"Crítica","area_responsavel":"Engenharia","resumo":"Sistema fora do ar afetando todos os usuários.","contexto_extraido":{"escopo":"todos os usuários"},"confianca":0.93,"justificativa":"Indisponibilidade total relatada.","rascunho":"Já estamos verificando a indisponibilidade com prioridade máxima."}

Ticket: "Como faço para redefinir minha senha?"
{"tema":"Acesso e login","prioridade":"Baixa","area_responsavel":"Suporte N1","resumo":"Usuário quer redefinir a senha.","contexto_extraido":{},"confianca":0.9,"justificativa":"Dúvida trivial de acesso.","rascunho":"Use a opção 'Esqueci minha senha' na tela de login."}

Ticket: "Acho que tem algo estranho na minha conta."
{"tema":"Outros","prioridade":"Média","area_responsavel":"Suporte N1","resumo":"Relato vago sobre a conta.","contexto_extraido":{},"confianca":0.45,"justificativa":"Texto ambíguo, pouca informação.","rascunho":"Pode detalhar o que está estranho na sua conta?"}
"""


def montar_prompt_classificacao(ticket: Ticket, config: ConfigNegocio) -> str:
    """Constrói o prompt de classificação (SPEC §8)."""
    temas = ", ".join(f'"{t}"' for t in config.temas)
    areas = ", ".join(f'"{a}"' for a in config.areas)
    return f"""\
Você é um agente de triagem de tickets de suporte ao produto. Classifique o \
ticket abaixo e responda APENAS com um objeto JSON, sem texto fora dele.

Temas possíveis (escolha exatamente um): {temas}.
Áreas possíveis (escolha exatamente uma): {areas}.
Prioridades possíveis: "Baixa", "Média", "Alta", "Crítica".

Regras de prioridade:
- "Crítica": indisponibilidade, perda de dados, impacto em muitos usuários.
- "Alta": bug que bloqueia uma tarefa importante, cobrança incorreta.
- "Média": dúvidas com algum impacto, pedidos não urgentes.
- "Baixa": dúvidas triviais e informativas.

O JSON deve ter exatamente estas chaves:
{{"tema": <um dos temas>, "prioridade": <uma das prioridades>, \
"area_responsavel": <uma das áreas>, "resumo": <no máximo 2 frases>, \
"contexto_extraido": <objeto string→string, pode ser vazio>, \
"confianca": <número entre 0 e 1>, "justificativa": <frase curta>, \
"rascunho": <sugestão de resposta ao cliente>}}

{_FEW_SHOTS}
Agora classifique este ticket:
Ticket: "{ticket.texto}"
"""


def _resultado_de_json(dados: dict, ticket: Ticket, config: ConfigNegocio) -> ResultadoTriagem:
    """Valida o JSON do LLM contra as listas fechadas e monta o resultado."""
    tema = dados.get("tema")
    area = dados.get("area_responsavel")
    if tema not in config.temas:
        raise ErroParsing(f"tema fora da lista: {tema!r}")
    if area not in config.areas:
        raise ErroParsing(f"área fora da lista: {area!r}")

    contexto = dados.get("contexto_extraido") or {}
    contexto = {str(k): str(v) for k, v in dict(contexto).items()}

    return ResultadoTriagem(
        id=ticket.id,
        tema=tema,
        prioridade=Prioridade(dados["prioridade"]),
        area_responsavel=area,
        tipo_resolucao=TipoResolucao.HUMANO,  # default; FAQ pode sobrescrever
        faq_id=None,
        resposta=str(dados.get("rascunho", "")).strip(),
        contexto_extraido=contexto,
        resumo=str(dados.get("resumo", "")).strip(),
        confianca=float(dados["confianca"]),
        requer_revisao_humana=False,  # rules.py decide pelo limiar
        justificativa=str(dados.get("justificativa", "")).strip(),
    )


def _fallback(ticket: Ticket, config: ConfigNegocio) -> ResultadoTriagem:
    """Resultado seguro quando o LLM falha de forma persistente (RNF01)."""
    area = "Suporte N1" if "Suporte N1" in config.areas else config.areas[0]
    return ResultadoTriagem(
        id=ticket.id,
        tema="Outros" if "Outros" in config.temas else config.temas[-1],
        prioridade=Prioridade.ALTA,
        area_responsavel=area,
        tipo_resolucao=TipoResolucao.HUMANO,
        faq_id=None,
        resposta="",
        contexto_extraido={},
        resumo="Não foi possível classificar automaticamente.",
        confianca=0.0,
        requer_revisao_humana=True,
        justificativa="Falha de formato do modelo após novas tentativas; "
        "encaminhado para revisão humana.",
    )


def classificar(
    ticket: Ticket,
    cliente: ClienteLLM,
    config: ConfigNegocio,
    *,
    max_tentativas: int = 2,
) -> ResultadoTriagem:
    """Classifica um ticket, com retry e fallback (CA01)."""
    prompt = montar_prompt_classificacao(ticket, config)
    for tentativa in range(1, max_tentativas + 1):
        try:
            bruto = cliente.completar(prompt, json_mode=True, temperatura=0.0)
            dados = extrair_json(bruto)
            return _resultado_de_json(dados, ticket, config)
        except (ErroParsing, KeyError, ValueError) as exc:
            logger.warning(
                "Classificação inválida (tentativa %d/%d): %s",
                tentativa,
                max_tentativas,
                exc,
            )
    return _fallback(ticket, config)
