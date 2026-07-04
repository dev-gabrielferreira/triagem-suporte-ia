"""Testes do classificador: prompt, parsing, retry e fallback (CA01)."""

import json

from suporte.classifier import classificar, montar_prompt_classificacao
from suporte.llm_client import FakeLLM
from suporte.models import Prioridade, Ticket, TipoResolucao


def _ticket() -> Ticket:
    return Ticket(id="tk-1", texto="Não consigo acessar minha conta")


def test_prompt_inclui_listas_fechadas(config):
    prompt = montar_prompt_classificacao(_ticket(), config)
    assert "Acesso e login" in prompt
    assert "Engenharia" in prompt
    assert "JSON" in prompt


def test_classificacao_valida(config):
    resposta = json.dumps(
        {
            "tema": "Acesso e login",
            "prioridade": "Baixa",
            "area_responsavel": "Suporte N1",
            "resumo": "Usuário sem acesso.",
            "contexto_extraido": {"conta": "bloqueada"},
            "confianca": 0.9,
            "justificativa": "Acesso.",
            "rascunho": "Use 'Esqueci minha senha'.",
        }
    )
    fake = FakeLLM([resposta])
    r = classificar(_ticket(), fake, config)
    assert r.tema == "Acesso e login"
    assert r.prioridade == Prioridade.BAIXA
    assert r.tipo_resolucao == TipoResolucao.HUMANO
    assert r.contexto_extraido == {"conta": "bloqueada"}
    assert r.resposta == "Use 'Esqueci minha senha'."


def test_json_com_cerca_de_codigo_e_parseado(config):
    bruto = "```json\n" + json.dumps(
        {
            "tema": "Outros",
            "prioridade": "Média",
            "area_responsavel": "Suporte N1",
            "resumo": "r",
            "contexto_extraido": {},
            "confianca": 0.6,
            "justificativa": "j",
            "rascunho": "ras",
        }
    ) + "\n```"
    r = classificar(_ticket(), FakeLLM([bruto]), config)
    assert r.tema == "Outros"


def test_retry_recupera_apos_lixo(config):
    bom = json.dumps(
        {
            "tema": "Acesso e login",
            "prioridade": "Baixa",
            "area_responsavel": "Suporte N1",
            "resumo": "r",
            "contexto_extraido": {},
            "confianca": 0.9,
            "justificativa": "j",
            "rascunho": "ras",
        }
    )
    fake = FakeLLM(["isto não é json", bom])
    r = classificar(_ticket(), fake, config, max_tentativas=2)
    assert r.tema == "Acesso e login"
    assert len(fake.chamadas) == 2


def test_tema_fora_da_lista_cai_no_fallback(config):
    ruim = json.dumps(
        {
            "tema": "Categoria Inexistente",
            "prioridade": "Baixa",
            "area_responsavel": "Suporte N1",
            "resumo": "r",
            "contexto_extraido": {},
            "confianca": 0.9,
            "justificativa": "j",
            "rascunho": "ras",
        }
    )
    fake = FakeLLM([ruim, ruim])
    r = classificar(_ticket(), fake, config, max_tentativas=2)
    # Fallback seguro (RNF01): humano, prioridade alta, revisão, confiança 0.
    assert r.tipo_resolucao == TipoResolucao.HUMANO
    assert r.prioridade == Prioridade.ALTA
    assert r.requer_revisao_humana is True
    assert r.confianca == 0.0
    assert r.tema in config.temas
    assert r.area_responsavel in config.areas
