# 05 — Configuração e modos de modelo

## Onde mora cada configuração

| Configuração | Arquivo | Exemplos |
|---|---|---|
| Listas fechadas e regras | `data/config.yaml` | temas, áreas, `limiar_confianca`, `termos_criticos` |
| Banco de respostas | `data/faq.yaml` | pares pergunta→resposta com área e tags |
| Segredos e ambiente | `.env` (a partir de `.env.example`) | `LLM_*`, `SERVICE_TOKEN`, domínios |

Temas/áreas/FAQ ficam **fora do código** de propósito: dá para ajustar o
comportamento sem reprogramar nada.

## `config.yaml` (exemplo)

```yaml
temas: ["Acesso e login", "Faturamento", "Bug / Erro no produto", ...]
areas: ["Suporte N1", "Engenharia", "Financeiro", "Sucesso do Cliente", "Comercial"]
limiar_confianca: 0.75
termos_criticos: ["sistema caiu", "produção parada", "perdi dados", ...]
```

- **`limiar_confianca`**: abaixo dele, exige revisão humana e bloqueia resposta
  automática. Pode ser sobrescrito pelo env `LIMIAR_CONFIANCA`.
- **`termos_criticos`**: disparam a elevação de prioridade em `rules.py`.

## `faq.yaml` (exemplo)

```yaml
- id: faq-001
  pergunta: "Como redefinir minha senha?"
  resposta: "Acesse a tela de login e clique em 'Esqueci minha senha'..."
  area: "Suporte N1"
  tags: [acesso, login, senha]
```

Cada resposta automática cita a `faq_id` de origem → **atendimento rastreável**.

## Variáveis de ambiente (`.env`)

| Variável | Para quê |
|---|---|
| `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` | Provedor LLM (compatível com OpenAI). |
| `LLM_DEMO=1` | Força o modo demo offline. |
| `EMBED_MODEL` | Modelo de embeddings local; vazio → backend fake. |
| `SERVICE_TOKEN` | Autenticação da API entre serviços. |
| `LIMIAR_CONFIANCA` | Sobrescreve o limiar do YAML. |
| `RATE_LIMIT_MAX`, `RATE_LIMIT_JANELA_S` | Limitador da chave compartilhada. |
| `APP_DOMAIN`, `API_DOMAIN`, `ACME_EMAIL` | Domínios e HTTPS no deploy. |
| `SUPORTE_DATA_DIR` | Caminho de `data/` (usado no container). |

> **Segredos nunca são versionados.** `.env` está no `.gitignore`; a chave BYOK
> vive só em memória; nada de chave em log (RNF02/CA10).

## Os três modos de modelo

A "origem do modelo" é resolvida pelo `factory.py` e **não muda o código** (RNF03):

### 1. Demo (offline)

Quando `LLM_BASE_URL` está vazio (ou `LLM_DEMO=1`). Usa o `DemoLLM` heurístico,
sem rede. Ideal para experimentar e para o CI. **Não é um modelo real** — é
honesto quanto a isso.

### 2. Compartilhado (provedor gratuito + limitador)

Quando há `LLM_BASE_URL`/`LLM_API_KEY`. As chamadas passam pelo `RateLimiter`
(`ClienteComLimite`); estourado o limite, o erro **orienta o BYOK** (CA09).

### 3. BYOK (sua própria chave)

O usuário fornece a chave (na interface ou via `construir_pipeline(byok_key=...)`).
Usa a chave **só na sessão**, **sem limitador**, e **nunca a persiste nem loga**
(RF16/CA10).

### Opcional: LLM local via Ollama

Como o cliente é compatível com OpenAI, basta apontar
`LLM_BASE_URL=http://ollama:11434/v1`. No VPS sem GPU, modelos locais são
pequenos e menos confiáveis em JSON — por isso o padrão é API+BYOK. Veja
[08 — Deploy](08-deploy.md#llm-local-ollama).

## Como o sistema decide o modo

```
byok_key fornecido?            → BYOK (sem limitador)
LLM_BASE_URL vazio / LLM_DEMO  → Demo (offline)
caso contrário                 → Compartilhado (com limitador)
```

`info_modo()` devolve um rótulo legível para a interface, sempre sem expor a chave.

## Próximo documento

→ [06 — Uso: API, CLI e interface](06-uso-api-cli-interface.md).
