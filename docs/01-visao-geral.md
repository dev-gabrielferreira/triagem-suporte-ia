# 01 — Visão geral

## Em uma frase

Um serviço que recebe **tickets de suporte em texto livre**, decide entre
**responder automaticamente** (quando é uma dúvida frequente conhecida) ou
**rotear para a área certa com um rascunho**, sempre devolvendo um registro
**estruturado, validado e explicável** — exposto como API REST, interface web e CLI.

## O problema

Uma operação de suporte recebe tickets o dia inteiro, por vários canais, todos
na mesma fila e com conteúdo heterogêneo: "esqueci a senha", "a fatura veio
errada", "o relatório não exporta", "quero contratar um módulo", "o sistema
travou". Antes de qualquer atendimento, alguém precisa **ler, avaliar urgência,
encaminhar e responder** — e boa parte das respostas é repetida todo dia.

Isso gera três custos: **tempo de primeira resposta alto**, **roteamento
inconsistente** (ticket vai para a área errada e volta) e **time qualificado
preso no repetitivo**.

## A solução

Para cada ticket, o agente produz uma decisão com dois caminhos possíveis:

- **Caminho A — Resposta automática (deflexão).** Se o ticket corresponde a uma
  FAQ conhecida e a confiança é alta, o sistema entrega a resposta oficial
  pronta, citando a `faq_id` de origem. Resolve sem ocupar ninguém.
- **Caminho B — Roteamento qualificado.** Se não é FAQ (ou a confiança é baixa),
  ele classifica tema, define prioridade, encaminha para a área certa, extrai
  contexto e redige um rascunho — entregando tudo mastigado para o atendente.

| Campo | Exemplo A (FAQ) | Exemplo B (humano) |
|---|---|---|
| Tema | Acesso e login | Bug / Erro no produto |
| Prioridade | Baixa | Alta |
| Área | Suporte N1 | Engenharia |
| Tipo de resolução | Resposta automática | Encaminhado para humano |
| Resposta | "Para redefinir sua senha…" | *(rascunho sugerido)* |
| Confiança | 0.95 | 0.71 |
| Requer revisão | Não | Sim |

O foco **não** é "um chatbot que conversa" — é **um processo de negócio
transformado em um fluxo automatizado, mensurável e confiável**, exposto como
serviço para outros sistemas consumirem.

## Por que a deflexão é em dois estágios

A etapa de FAQ usa **busca semântica + confirmação pelo LLM** de propósito:

- Busca semântica sozinha traz a FAQ "parecida porém errada".
- LLM solto "inventa política" que não existe.
- Os dois juntos entregam **só resposta oficial, e só quando cabe**.

## O que está dentro e fora do escopo (MVP)

**Dentro:** ingestão por CSV/pasta; classificação de tema/prioridade/área;
deflexão por FAQ; extração de contexto; rascunho; saída JSON/CSV com métricas;
rede de segurança por regras; API REST com token; interface web; embeddings
locais; LLM via API/BYOK/local.

**Fora:** integração com e-mail/ticketing real; envio automático sem revisão;
RAG sobre documentação extensa; fine-tuning; multiusuário.

## Próximo documento

→ [02 — Arquitetura](02-arquitetura.md): como essas ideias viram componentes.
