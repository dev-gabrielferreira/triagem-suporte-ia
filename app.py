"""Interface web (Streamlit) — Fase 2.

Demonstração ao vivo da triagem: exemplos prontos para clicar, opção de usar a
própria chave (BYOK, só na sessão), resultado estruturado e métricas de lote.
A origem do modelo (demo offline, provedor compartilhado ou BYOK) é resolvida
pela ``factory``; a chave BYOK fica apenas em ``st.session_state`` e nunca é
persistida nem registrada em log (RF16 / CA10).

Rodar: ``streamlit run app.py``
"""

from __future__ import annotations

import streamlit as st

from suporte.factory import construir_pipeline, info_modo
from suporte.ingest import ler_csv, ler_csv_texto
from suporte.models import ResultadoTriagem, Ticket
from suporte.ratelimit import LimiteExcedido

EXEMPLOS = {
    "🔑 Acesso (FAQ)": "Esqueci minha senha e não consigo entrar. Como redefinir?",
    "💸 Fatura": "A fatura deste mês veio com um valor diferente do contratado.",
    "🔥 Crítico": "O sistema caiu e parou de funcionar para todos os usuários, produção parada!",
    "🛒 Comercial": "Gostaria de contratar um módulo adicional de relatórios.",
    "❓ Ambíguo": "Acho que tem algo estranho na minha conta.",
}

st.set_page_config(page_title="Triagem de Tickets", page_icon="🎫", layout="wide")


def _chave_byok() -> str | None:
    return (st.session_state.get("byok_key") or "").strip() or None


def _badge_prioridade(prioridade: str) -> str:
    cores = {"Baixa": "🟢", "Média": "🟡", "Alta": "🟠", "Crítica": "🔴"}
    return f"{cores.get(prioridade, '⚪')} {prioridade}"


def mostrar_resultado(r: ResultadoTriagem) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tema", r.tema)
    c2.metric("Prioridade", _badge_prioridade(r.prioridade.value))
    c3.metric("Área", r.area_responsavel)
    c4.metric("Confiança", f"{r.confianca:.0%}")

    if r.tipo_resolucao.value == "Resposta automática":
        st.success(f"✅ Resposta automática (deflexão) — FAQ `{r.faq_id}`")
    else:
        st.info("👤 Encaminhado para humano (com rascunho sugerido)")
    if r.requer_revisao_humana:
        st.warning("⚠️ Requer revisão humana.")

    st.markdown("**Resposta / rascunho:**")
    st.write(r.resposta or "_(sem rascunho)_")
    if r.contexto_extraido:
        st.markdown("**Contexto extraído:**")
        st.json(r.contexto_extraido)
    st.caption(f"Resumo: {r.resumo}")
    st.caption(f"Justificativa: {r.justificativa}")


def triar_com_tratamento(tickets: list[Ticket]):
    """Tria um ou mais tickets, traduzindo erros conhecidos para a UI."""
    byok = _chave_byok()
    try:
        pipeline = construir_pipeline(byok_key=byok)
        resultados = [pipeline.triar(t) for t in tickets]
        from suporte.pipeline import calcular_metricas

        return resultados, calcular_metricas(resultados), None
    except LimiteExcedido as exc:
        return None, None, ("limite", str(exc))
    except ValueError as exc:
        return None, None, ("config", str(exc))
    except Exception as exc:  # falha de rede/provedor
        return None, None, ("erro", f"Falha ao chamar o provedor: {exc}")


# ─── Sidebar: origem do modelo / BYOK ──────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Origem do modelo")
    modo = info_modo(_chave_byok())
    st.markdown(f"**Modo atual:** {modo['rotulo']}")
    st.caption(modo["detalhe"])
    st.divider()
    st.subheader("🔐 Use sua própria chave (BYOK)")
    st.text_input(
        "Chave de API",
        type="password",
        key="byok_key",
        placeholder="sk-...",
        help="Usada só nesta sessão. Nunca é salva em disco nem em log.",
    )
    if _chave_byok():
        st.success("BYOK ativo — usado só nesta sessão.")
    st.caption("Todos os dados de exemplo são sintéticos.")


# ─── Conteúdo principal ─────────────────────────────────────────────────────
st.title("🎫 Agente de Triagem de Tickets")
st.caption("Classifica, roteia e responde por FAQ — saída estruturada e auditável.")

aba_unico, aba_lote = st.tabs(["Triar um ticket", "Lote + métricas"])

with aba_unico:
    st.write("Clique em um exemplo ou escreva o seu:")
    colunas = st.columns(len(EXEMPLOS))
    for coluna, (rotulo, texto) in zip(colunas, EXEMPLOS.items()):
        if coluna.button(rotulo, use_container_width=True):
            st.session_state["texto_ticket"] = texto

    texto = st.text_area(
        "Texto do ticket",
        key="texto_ticket",
        height=140,
        placeholder="Descreva o problema...",
    )

    if st.button("Triar", type="primary", key="btn_triar") and (texto or "").strip():
        with st.spinner("Processando..."):
            resultados, _, erro = triar_com_tratamento(
                [Ticket(id="web-1", texto=texto.strip())]
            )
        if erro:
            tipo, msg = erro
            (st.warning if tipo == "limite" else st.error)(msg)
        else:
            mostrar_resultado(resultados[0])

with aba_lote:
    st.write("Processe um lote de tickets de exemplo e veja as métricas agregadas.")
    arquivo = st.file_uploader("CSV de tickets (id, texto, ...)", type="csv")

    if st.button("Processar lote", type="primary", key="btn_lote"):
        if arquivo is not None:
            tickets = ler_csv_texto(arquivo.getvalue().decode("utf-8-sig"))
        else:
            tickets = ler_csv("data/exemplos/tickets.csv")

        with st.spinner(f"Processando {len(tickets)} tickets..."):
            resultados, metricas, erro = triar_com_tratamento(tickets)

        if erro:
            tipo, msg = erro
            (st.warning if tipo == "limite" else st.error)(msg)
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Tickets", metricas.total)
            m2.metric("Deflexão automática", f"{metricas.taxa_deflexao:.0%}")
            m3.metric("Requerem revisão", f"{metricas.taxa_revisao:.0%}")
            m4.metric("Respostas automáticas", metricas.respostas_automaticas)

            cg1, cg2 = st.columns(2)
            cg1.markdown("**Por área**")
            cg1.bar_chart(metricas.por_area)
            cg2.markdown("**Por prioridade**")
            cg2.bar_chart(metricas.por_prioridade)

            st.markdown("**Resultados**")
            st.dataframe(
                [
                    {
                        "id": r.id,
                        "tema": r.tema,
                        "prioridade": r.prioridade.value,
                        "área": r.area_responsavel,
                        "resolução": r.tipo_resolucao.value,
                        "faq_id": r.faq_id or "",
                        "confiança": round(r.confianca, 2),
                        "revisão": r.requer_revisao_humana,
                    }
                    for r in resultados
                ],
                use_container_width=True,
                hide_index=True,
            )
