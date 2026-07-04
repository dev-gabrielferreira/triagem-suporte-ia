# SPEC — Agente de Triagem e Atendimento Automático de Tickets de Suporte

Documento de especificação (spec-driven development). Define **o que** o sistema faz e **como sabemos que está certo** antes de escrever código.

Versão: 0.4 · Autor: Gabriel Ferreira

> **Mudanças v0.3 → v0.4:**
> - **API-first:** o pipeline passa a ser exposto como **API REST (FastAPI)** com OpenAPI/Swagger automático e autenticação por token — é a superfície que o agente (Projeto 4) consome (RF18, RNF11, módulo `api.py`).
> - **Estratégia de modelos:** **embeddings locais por padrão** (CPU); LLM principal via **API gratuita + BYOK** por padrão, com **local via Ollama** como opção configurável (RF19, RNF03 revisado).

---

## 1. Visão geral e objetivo

Agente que recebe tickets de suporte em texto livre e decide entre **responder automaticamente** (FAQ conhecida) ou **rotear para a área certa com rascunho**, sempre com registro estruturado, validado e explicável — disponível como **API REST**, interface web e CLI.

**Objetivo mensurável do MVP:** processar tickets devolvendo, para cada um, um registro que (a) valida 100% contra o schema, (b) resolve por FAQ os de alta confiança, (c) roteia os demais — e (d) é acessível por uma API REST documentada.

## 2. Escopo

**Dentro do escopo (MVP):** entrada via CSV/pasta; classificação de tema/prioridade/área; deflexão por FAQ (busca semântica + confirmação); extração de contexto; rascunho quando não há FAQ; saída JSON/CSV com métricas; rede de segurança por regras; sinalização de revisão; **API REST (FastAPI) com auth por token**; interface web; **embeddings locais**; LLM via API gratuita/BYOK/local.

**Fora do escopo:** integração com e-mail/ticketing real; envio automático sem revisão; busca em documentação extensa (Projeto 2); fine-tuning; multiusuário.

## 3. Usuários e cenários

- **Atendente / coordenador:** triagem do dia, métricas de carga.
- **Sistema externo / agente (Projeto 4):** consome a **API REST** para triar tickets programaticamente.
- **Recrutador / visitante:** demo pública (Streamlit) ou Swagger (`/docs`), com provedor gratuito ou BYOK.

## 4. Requisitos funcionais (RF)

- **RF01** — Aceitar um ticket em texto livre.
- **RF02** — Classificar em **um tema** de lista fechada configurável.
- **RF03** — Atribuir **prioridade** {Baixa, Média, Alta, Crítica}.
- **RF04** — Determinar a **área responsável** (lista configurável).
- **RF05** — Consultar o **banco de FAQ** e identificar correspondência.
- **RF06** — Correspondência em **dois estágios**: busca semântica (embeddings) + confirmação pelo LLM.
- **RF07** — FAQ confirmada + confiança alta → `tipo_resolucao = "Resposta automática"`, resposta oficial e `faq_id`.
- **RF08** — Sem FAQ aplicável → `tipo_resolucao = "Encaminhado para humano"`, área + rascunho.
- **RF09** — Extrair **contexto estruturado** quando presente.
- **RF10** — **Resumo** de no máximo duas frases.
- **RF11** — **Confiança** [0,1]; `requer_revisao_humana = true` abaixo do limiar.
- **RF12** — **Justificativa** da decisão.
- **RF13** — Processar **lotes**, exportar CSV/JSON e reportar **métricas**.
- **RF14** — **Rede de segurança por regras** (termos críticos elevam prioridade).
- **RF15 (provedor gratuito + limitador)** — Demo ao vivo contra provedor gratuito/baixo custo, com **limitador** e **teto de gasto**.
- **RF16 (BYOK)** — Chave do usuário usada **só na sessão**; nunca persistida nem em log.
- **RF17** — Expor como **CLI** e **interface web**.
- **RF18 (API REST)** — Expor o pipeline como **API REST (FastAPI)**: `POST /triar`, `POST /triar/lote`, `GET /healthz`, **documentação OpenAPI/Swagger automática em `/docs`**, com **autenticação por token**.
- **RF19 (origem do modelo configurável)** — Suportar LLM via **API gratuita, BYOK ou local (Ollama, endpoint compatível com OpenAI)**; **embeddings locais por padrão**, com backend configurável.

## 5. Requisitos não-funcionais (RNF)

- **RNF01 — Confiabilidade de formato:** saída valida contra Pydantic; falha → retry e fallback (marca revisão).
- **RNF02 — Segurança de segredos:** chave compartilhada só em env; BYOK só em memória; `SERVICE_TOKEN` em env; nada em log.
- **RNF03 — Portabilidade e origem do modelo:** cliente compatível com OpenAI (`base_url`+`model`+`api_key`); trocar entre gratuito/BYOK/local não muda nada fora de `llm_client`/config. **Embeddings locais por padrão** (CPU); LLM principal padrão API+BYOK, **local via Ollama como opção** (no KVM 2 o LLM local é limitado a modelos pequenos).
- **RNF04 — Testabilidade:** pipeline roda com LLM fake; API testada com cliente HTTP (httpx) sem subir infraestrutura externa.
- **RNF05 — Reprodutibilidade:** `requirements.txt` fixo; Docker; instruções no README.
- **RNF06 — Controle de custo:** limitador + teto de gasto; lote com modelo barato.
- **RNF07 — Privacidade (LGPD):** exemplos sintéticos; tiers gratuitos podem treinar com prompts — dados pessoais reais não devem ser enviados (BYOK/local mitigam).
- **RNF08 — Implantação:** VPS com Docker, Caddy (HTTPS), backups e atualizações automáticas.
- **RNF11 — API como casca fina:** o núcleo é uma biblioteca testável; `api.py` é uma casca fina por cima (sem regra de negócio nova); chamadas entre serviços autenticadas por token; contratos Pydantic = schemas da API.

## 6. Contratos de dados

```python
class Prioridade(str, Enum):
    BAIXA="Baixa"; MEDIA="Média"; ALTA="Alta"; CRITICA="Crítica"

class TipoResolucao(str, Enum):
    AUTOMATICA="Resposta automática"; HUMANO="Encaminhado para humano"

class Ticket(BaseModel):
    id: str
    texto: str
    canal: str | None = None
    remetente: str | None = None
    assunto: str | None = None
    recebido_em: datetime | None = None

class ItemFAQ(BaseModel):
    id: str; pergunta: str; resposta: str; area: str; tags: list[str] = []

class ResultadoTriagem(BaseModel):
    id: str
    tema: str
    prioridade: Prioridade
    area_responsavel: str
    tipo_resolucao: TipoResolucao
    faq_id: str | None = None
    resposta: str
    contexto_extraido: dict[str, str] = {}
    resumo: str
    confianca: float = Field(ge=0, le=1)
    requer_revisao_humana: bool
    justificativa: str

class ConfigLLM(BaseModel):
    base_url: str; model: str; api_key: str
    origem_chave: str = "compartilhada"   # "compartilhada" | "byok" | "local"
```

Temas, áreas e o banco de FAQ ficam em config (`config.yaml`, `faq.yaml`).

## 7. Arquitetura e componentes

| Módulo | Responsabilidade |
|---|---|
| `models.py` | Contratos Pydantic. |
| `ingest.py` | Lê tickets de CSV/pasta. |
| `embeddings.py` | Embeddings multilíngues **locais** (CPU); backend configurável. |
| `llm_client.py` | Cliente compatível com OpenAI (gratuito/BYOK/local); injetável como fake. |
| `classifier.py` | Prompt, classificação, parsing, retry. |
| `faq_matcher.py` | Busca semântica + confirmação pelo LLM. |
| `rules.py` | Rede de segurança por regras. |
| `ratelimit.py` | Limitador da chave compartilhada. |
| `pipeline.py` | Orquestra ingestão → classificação → deflexão → saída + métricas. |
| `api.py` | **Casca de API REST (FastAPI):** endpoints, `/docs`, auth por token. |
| `app.py` | Interface Streamlit. |

**Princípio:** núcleo = biblioteca; `api.py` e `app.py` = cascas finas. Regra crítica em `rules.py`, determinística e testável.

## 8. Design do prompt

Classificação: papel; lista de temas/áreas; regras de prioridade; instrução de responder só JSON aderente ao schema; 2–3 few-shots (crítico/trivial/ambíguo); o ticket. Confirmação de FAQ: ticket + FAQ candidata → resolve? (sim/não + confiança) em JSON. Temperatura baixa; JSON mode quando suportado.

## 9. Tratamento de erros e validação

- Saída não-JSON/ inválida → retry; persistindo → fallback (encaminhar para humano, prioridade Alta, revisão, confiança 0).
- Tema/área fora da lista → rejeição Pydantic.
- Falha de rede/API/limite → backoff; estourado o limite da chave compartilhada → orienta BYOK.
- **API:** requisição sem token válido → 401; corpo fora do schema → 422 (validação Pydantic/FastAPI).

## 10. Critérios de aceitação

- **CA01** — Toda saída valida contra `ResultadoTriagem` (após retry/fallback): 100% do lote.
- **CA02** — Termo crítico → `prioridade ∈ {Alta, Crítica}`.
- **CA03** — `confianca < limiar` → `requer_revisao_humana == true`.
- **CA04** — FAQ confirmada → `tipo_resolucao == "Resposta automática"`, `faq_id` e resposta da FAQ.
- **CA05** — Sem FAQ → `tipo_resolucao == "Encaminhado para humano"`, área válida, rascunho não vazio.
- **CA06** — `tema` e `area_responsavel` nas listas configuradas.
- **CA07** — CSV de N linhas → N registros + métricas.
- **CA08** — Pipeline roda com LLM fake, sem API real.
- **CA09** — Limite da chave compartilhada excedido → bloqueio com orientação ao BYOK.
- **CA10** — Chave de BYOK não persistida nem em log.
- **CA11 (API)** — `POST /triar` com token válido devolve `ResultadoTriagem`; sem token → 401; corpo inválido → 422; `/docs` serve o Swagger.
- **CA12** — Nenhum segredo no repositório.

## 11. Plano de testes

- **Unitários:** `models`; `rules`; `ingest`; `classifier` (parsing/retry com fake); `faq_matcher` (confirma certa, rejeita "parecida porém errada"); `ratelimit` (CA09); `llm_client` (não loga BYOK — CA10).
- **API:** testes com cliente HTTP (httpx) sobre o `api.py` usando o núcleo com LLM fake → CA11.
- **Integração:** `pipeline` end-to-end com LLM fake → CA01, CA04, CA05, CA07, CA08.

## 12. Implantação (servidor próprio)

VPS (Hostinger KVM 2). Docker Compose sobe o serviço (API + app); Caddy faz HTTPS. Em implantação conjunta com os outros projetos: **rede privada do Compose**, chamadas entre serviços por **token**, superfícies públicas atrás do Caddy. Embeddings locais; LLM via API/BYOK (local via Ollama opcional). Limitador, teto de gasto, backup e atualizações automáticas. Dados sintéticos.

## 13. Roadmap (faseado)

- **Fase 1 — MVP + API.** Núcleo (`models`, `ingest`, `embeddings` locais, `llm_client`, `classifier`, `faq_matcher`, `rules`, `pipeline`) + **`api.py` (FastAPI)** + CLI; FAQ e tickets sintéticos; README + SPEC. **→ candidatável.**
- **Fase 2 — Interface + API ao vivo.** Streamlit + provedor gratuito + limitador + BYOK; testes de API e de `ratelimit`.
- **Fase 3 — Produção.** Docker Compose + Caddy + domínio + HTTPS no VPS; em rede privada quando junto aos outros serviços.
- **Fase 4 — Diferenciais.** Avaliação rotulada (acurácia/deflexão); opção de LLM local (Ollama) documentada; CI.

## 14. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| LLM alucina/ quebra formato | JSON forçado + validação + retry + fallback |
| Resposta automática errada | Deflexão em dois estágios + limiar |
| Decisão crítica errada | Regras (`rules.py`) independentes do modelo |
| Custo de API na demo | Provedor gratuito + limitador + teto de gasto + BYOK |
| LLM local fraco no KVM 2 | Padrão API+BYOK; local (Ollama) só como opção, ciente do hardware |
| Vazamento de segredo | Chave/token em env; BYOK em memória; `.gitignore` |
| API exposta sem proteção | Auth por token + validação de schema (FastAPI) + rede privada no Compose |
| Dados pessoais no modelo | Sintéticos; BYOK/local; aviso LGPD |
