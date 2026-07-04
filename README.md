# Agente de Triagem e Atendimento Automático de Tickets de Suporte

Sistema que recebe tickets de suporte ao produto em texto livre, **classifica e roteia** cada um para a área correta e, quando o ticket é uma dúvida frequente, **responde automaticamente** a partir de um banco de respostas curado — tudo de forma estruturada, validada e auditável. Disponível como **API REST**, como interface web e como CLI.

> Status: MVP em construção · Stack: Python · FastAPI · LLM via API compatível com OpenAI · embeddings locais · Pydantic · Streamlit · Docker · hospedado em VPS próprio

**Demonstração ao vivo:** *(adicionar aqui o link, ex.: https://triagem.seudominio.com.br)*

---

## O problema

Uma operação de suporte ao produto recebe tickets o dia inteiro, por vários canais (e-mail, formulário no site, chat, dentro do próprio produto), e todos caem na mesma fila. O conteúdo é heterogêneo: na mesma fila convivem "esqueci minha senha", "a fatura veio com valor errado", "o relatório não exporta", "quero contratar mais um módulo" e "o sistema travou e parei de trabalhar".

Antes de qualquer atendimento começar, alguém precisa fazer um trabalho invisível e repetitivo:

1. **Ler** cada ticket e entender do que se trata.
2. **Avaliar** a urgência e a gravidade.
3. **Encaminhar** para a área certa — N1, Engenharia, Financeiro, Sucesso do Cliente, Comercial.
4. **Responder** — e boa parte das respostas é a mesma coisa, escrita de novo, todo dia.

Esse gargalo de triagem gera três custos concretos:

- **Tempo de primeira resposta alto.** Enquanto o ticket espera para ser lido e roteado, o SLA corre. Em picos de volume, a fila simplesmente cresce.
- **Roteamento inconsistente.** Tickets vão para a área errada e voltam, gerando retrabalho e atrito.
- **Time qualificado preso no repetitivo.** Uma fatia grande dos tickets são perguntas frequentes com resposta conhecida.

O objetivo do sistema é **tirar a triagem do colo do humano** e **resolver sozinho o que é resolvível**, deixando para as pessoas só o que realmente precisa de julgamento.

## A solução

Para cada ticket, o agente produz uma decisão estruturada com duas saídas possíveis:

**Caminho A — Resposta automática (deflexão).** Se o ticket corresponde a uma dúvida frequente conhecida e a confiança é alta, o sistema recupera a resposta oficial do banco e a entrega pronta. Resolve o ticket sem ocupar ninguém.

**Caminho B — Roteamento qualificado.** Se não é FAQ, ou a confiança é baixa, ele **classifica o tema, define a prioridade, encaminha para a área certa, extrai o contexto e redige um rascunho**, entregando tudo mastigado para o atendente.

| Campo | Exemplo (A) | Exemplo (B) |
|---|---|---|
| Tema | Acesso e login | Bug / Erro no produto |
| Prioridade | Baixa | Alta |
| Área responsável | Suporte N1 | Engenharia |
| Tipo de resolução | Resposta automática | Encaminhado para humano |
| Resposta | "Para redefinir sua senha…" | *(rascunho sugerido)* |
| Confiança | 0.94 | 0.71 |
| Requer revisão | Não | Sim |

O foco não é "um chatbot que conversa" — é **um processo de negócio transformado em um fluxo automatizado, mensurável e confiável**, exposto como serviço para outros sistemas consumirem.

## Como funciona

```
Ticket (texto livre)
   │
   ▼
 1. Ingestão       normaliza → objeto Ticket validado
   ▼
 2. Classificação  LLM define tema, prioridade e área (JSON forçado)
   ▼
 3. Deflexão FAQ   busca semântica (embeddings locais) + confirmação do LLM
   │                ├─ corresponde, confiança alta → resposta automática
   │                └─ não → segue para humano com rascunho
   ▼
 4. Decisão & saída  registro estruturado → API / painel / CSV / JSON
```

A deflexão (etapa 3) é em dois estágios de propósito: **busca semântica** (entende paráfrases) + **confirmação pelo LLM** ("esta resposta resolve mesmo este ticket?"). Busca sozinha traz a FAQ "parecida porém errada"; LLM solto inventa política. Os dois juntos entregam só resposta oficial, e só quando cabe.

## Banco de respostas (FAQ)

Conjunto curado de pares pergunta → resposta, com área e etiquetas, fora do código (`faq.yaml`):

```yaml
- id: faq-001
  pergunta: "Como redefinir minha senha?"
  resposta: "Acesse a tela de login, clique em 'Esqueci minha senha' e..."
  area: "Suporte N1"
  tags: [acesso, login, senha]
```

Cada resposta automática cita a `faq_id` de origem — atendimento **rastreável**. Este banco é uma versão enxuta de *retrieval*; a evolução natural (Projeto 2) é um RAG sobre documentação técnica completa.

## API REST

O pipeline é exposto como **API REST com FastAPI**, que é a superfície de integração com outros sistemas (inclusive o agente do Projeto 4). A documentação **OpenAPI/Swagger é gerada automaticamente** em `/docs`, e os contratos Pydantic do projeto viram os schemas da API sem retrabalho.

```
POST /triar           # corpo: Ticket → resposta: ResultadoTriagem
POST /triar/lote      # lista de Tickets → lista de ResultadoTriagem + métricas
GET  /healthz         # verificação de saúde
GET  /docs            # Swagger UI (interativo)
```

As chamadas entre serviços são autenticadas por um **token** (cabeçalho), e o **núcleo continua sendo uma biblioteca testável** — a API é uma casca fina por cima, então os testes chamam o núcleo direto, sem subir servidor.

## Estratégia de modelos (custo, privacidade e o hardware do VPS)

Como o cliente é **compatível com OpenAI**, a origem do modelo é só configuração — não muda o código:

- **Embeddings: locais por padrão.** A busca da FAQ usa um modelo de embeddings multilíngue rodando **localmente em CPU** (sentence-transformers). É leve, roda bem no VPS, tem custo zero e mantém os dados na máquina.
- **LLM principal: API gratuita + BYOK por padrão; local como opção.** A classificação/redação usa um provedor de tier gratuito (com limitador e teto de gasto), e o usuário pode usar a própria chave (BYOK). Rodar o LLM **localmente via Ollama** (que expõe endpoint compatível com OpenAI) é uma opção de configuração. No KVM 2 (2 vCPU, 8 GB, sem GPU), porém, o LLM local fica restrito a modelos pequenos — mais lentos e menos confiáveis em JSON/abstenção — então o **padrão é API + BYOK**.

## Testar online

Demonstração em servidor próprio, com domínio e HTTPS, **respostas ao vivo (sem mocks)**:

- **Padrão (gratuito, com limite):** provedor de tier gratuito/baixo custo, com **limitador** e **teto de gasto**.
- **Use sua própria chave (BYOK):** usada **só na sessão**, por HTTPS, **nunca salva nem em log**.

Tickets de exemplo são entradas prontas para clicar; o processamento é real. Todos os dados são **sintéticos**.

## Arquitetura

| Módulo | Responsabilidade |
|---|---|
| `models.py` | Contratos Pydantic: `Ticket`, `ItemFAQ`, `ResultadoTriagem`, `ConfigLLM`. |
| `ingest.py` | Lê tickets de CSV / pasta e normaliza em `Ticket`. |
| `embeddings.py` | Embeddings multilíngues **locais** (CPU) para a busca da FAQ; backend configurável. |
| `llm_client.py` | Cliente compatível com OpenAI (`base_url`+`model`+`api_key`); API gratuita, BYOK ou local (Ollama); injetável como fake. |
| `classifier.py` | Prompt, classificação de tema/prioridade/área, parsing e retry. |
| `faq_matcher.py` | Busca semântica no banco + confirmação pelo LLM. |
| `rules.py` | Rede de segurança por regras (escalonamento, gatilho de revisão). |
| `ratelimit.py` | Limitador da chave compartilhada. |
| `pipeline.py` | Orquestra ingestão → classificação → deflexão → saída + métricas. |
| `api.py` | **Casca de API REST (FastAPI)** sobre o pipeline; endpoints + `/docs` + auth por token. |
| `app.py` | Interface Streamlit (exemplos, BYOK, resultado, métricas). |

**Princípio de design:** o núcleo é uma biblioteca; a API e a interface são cascas finas por cima. A lógica crítica (prioridade de críticos, gatilho de revisão) fica em `rules.py`, determinística e testável.

## Stack técnica

- **Python 3.11+**
- **FastAPI + uvicorn** para a API REST (OpenAPI/Swagger automático)
- **LLM via API compatível com OpenAI** — gratuito, BYOK ou local (Ollama); saída estruturada (JSON)
- **Embeddings locais** (sentence-transformers, CPU) para a busca da FAQ
- **Pydantic** para validar contratos (e gerar os schemas da API)
- **Streamlit** para a interface · **Docker + Docker Compose** e **Caddy** (HTTPS automático)
- **pytest** (com LLM fake) · **httpx** para testes da API · **python-dotenv** para segredos

## Como rodar localmente

```bash
git clone https://github.com/dev-gabriel-ferreira/triagem-suporte-ia.git
cd triagem-suporte-ia
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                 # configure o provedor

# CLI (lote)
python -m suporte processar data/exemplos/tickets.csv --saida resultado.csv

# Avaliação rotulada (acurácia de tema/área/prioridade + deflexão)
python -m suporte avaliar data/avaliacao/rotulos.csv

# API REST (Swagger em http://localhost:8000/docs)
uvicorn suporte.api:app --reload

# interface web
streamlit run app.py
```

`.env` (origem do modelo é só configuração):

```
LLM_BASE_URL=...      # endpoint compatível com OpenAI (gratuito, BYOK ou Ollama local)
LLM_MODEL=...         # nome do modelo (configurável)
LLM_API_KEY=...       # só no .env, nunca versionado
EMBED_MODEL=...       # modelo de embeddings multilíngue LOCAL (padrão)
SERVICE_TOKEN=...     # token de autenticação da API entre serviços
```

## Estrutura do projeto

```
triagem-suporte-ia/
├── src/suporte/
│   ├── models.py
│   ├── ingest.py
│   ├── embeddings.py
│   ├── llm_client.py
│   ├── classifier.py
│   ├── faq_matcher.py
│   ├── rules.py
│   ├── ratelimit.py
│   ├── pipeline.py
│   └── api.py            # API REST (FastAPI)
├── app.py
├── data/
│   ├── exemplos/tickets.csv
│   └── faq.yaml
├── deploy/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── Caddyfile
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
├── SPEC.md
└── README.md
```

## Implantação (servidor próprio)

Roda no VPS (Hostinger KVM 2 — 2 vCPU, 8 GB RAM, 80 GB NVMe) com **Docker Compose + Caddy (HTTPS automático) + domínio**. O serviço sobe em contêiner; em uma implantação conjunta com os outros projetos, fica numa **rede privada do Compose** e as chamadas entre serviços usam **token**. Limitador, teto de gasto, backup e atualizações automáticas mantêm a operação saudável.

## Decisões técnicas

- **API-first com FastAPI.** O pipeline vira um serviço REST com `/docs` automático — superfície de integração e demonstração de consumo de APIs. Contratos Pydantic viram schemas da API de graça.
- **Núcleo como biblioteca; API/interface como cascas finas.** Mantém os testes rápidos (chamam o núcleo direto) e a integração real em produção.
- **Embeddings locais por padrão.** Leves em CPU, custo zero, dados na máquina.
- **LLM via API/BYOK por padrão, local como opção.** Honesto quanto ao hardware: no KVM 2, LLM local só roda modelos pequenos e fracos em JSON/abstenção.
- **Deflexão em duas camadas + saída estruturada + regras de negócio separadas do modelo.**

## Métricas que o sistema acompanha

Taxa de deflexão · distribuição por área · taxa de revisão humana · distribuição de prioridade.

## Limitações e próximos passos

- Há um conjunto rotulado inicial (`data/avaliacao/rotulos.csv`) e um harness (`python -m suporte avaliar`) que mede acurácia de tema/área/prioridade e a qualidade da deflexão (precisão/recall/F1); o próximo passo é ampliar o gold e medir contra o provedor real (não só o modo demo).
- A ingestão cobre CSV/texto; integração com e-mail/ticketing real fica para depois.
- **Privacidade (LGPD):** exemplos sintéticos; tiers gratuitos podem usar prompts para treino — dados pessoais reais não devem ser enviados (o BYOK e o LLM local ajudam aqui).

Requisitos, contratos, critérios de aceitação e roadmap no [SPEC.md](SPEC.md).

## Documentação

Documentação técnica detalhada, explicada **parte por parte**, em
[`docs/`](docs/README.md): [visão geral](docs/01-visao-geral.md) ·
[arquitetura](docs/02-arquitetura.md) · [módulos](docs/03-modulos.md) ·
[fluxo de um ticket](docs/04-fluxo-de-dados.md) ·
[configuração e modos](docs/05-configuracao-e-modos.md) ·
[uso (API/CLI/UI)](docs/06-uso-api-cli-interface.md) ·
[avaliação](docs/07-avaliacao.md) · [deploy](docs/08-deploy.md) ·
[testes e decisões](docs/09-testes-e-decisoes.md).

## Sobre

Projeto de portfólio de Gabriel Ferreira — Engenharia de Controle e Automação (UFOP), com atuação como técnico de manutenção de sistemas de automação predial. Em transição para a área de Dados/IA.
[LinkedIn](https://linkedin.com/in/dev-gabriel-ferreira)
