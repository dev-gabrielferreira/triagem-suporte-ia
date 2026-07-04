# 02 — Arquitetura

## Princípio central: núcleo como biblioteca, API e interface como cascas finas

O coração do sistema é uma **biblioteca Python testável** (`src/suporte/`). A API
REST (`api.py`) e a interface web (`app.py`) são **cascas finas** por cima — não
contêm regra de negócio nova. Isso traz duas vantagens diretas:

1. **Testes rápidos:** a suíte chama o núcleo direto, com um LLM fake, sem subir
   servidor nem tocar a rede (CA08).
2. **Integração real em produção:** a mesma lógica que os testes exercitam é a
   que roda atrás da API.

A lógica crítica do negócio (elevar prioridade de tickets críticos, disparar
revisão humana) fica isolada em `rules.py`, **determinística e independente do
modelo** — para ser previsível e auditável.

## Diagrama de componentes

```
                        ┌───────────── cascas finas ─────────────┐
   CLI (cli.py) ───┐    │   api.py (FastAPI)     app.py (Streamlit)│
                   │    └───────────┬───────────────────┬─────────┘
                   │                │                   │
                   ▼                ▼                   ▼
              ┌──────────────────────────────────────────────┐
              │              factory.py                       │  monta o pipeline
              │  (escolhe origem do modelo: demo/compart./BYOK)│  e injeta dependências
              └───────────────────────┬──────────────────────┘
                                      ▼
              ┌──────────────────────────────────────────────┐
              │                 pipeline.py                   │  orquestra o fluxo
              │  ingestão → classificação → deflexão → regras │  + métricas
              └───┬─────────┬──────────┬──────────┬───────────┘
                  ▼         ▼          ▼          ▼
            classifier  faq_matcher  rules     (métricas)
                  │         │
                  ▼         ▼
            llm_client   embeddings        ◄── models.py (contratos Pydantic)
            (+ratelimit) (local/fake)      ◄── config.py (config.yaml, faq.yaml)
```

## O que cada peça resolve

| Camada | Módulos | Responsabilidade |
|---|---|---|
| **Contratos** | `models.py` | Tipos validados que circulam por todo o sistema e viram os schemas da API. |
| **Configuração** | `config.py` + `data/*.yaml` | Listas fechadas (temas/áreas), limiar, termos críticos, banco de FAQ. |
| **Entrada** | `ingest.py` | Lê tickets de CSV/pasta/texto e normaliza em `Ticket`. |
| **Inteligência** | `classifier.py`, `faq_matcher.py`, `embeddings.py`, `llm_client.py` | Classifica, busca FAQ e confirma; fala com o LLM. |
| **Regras** | `rules.py` | Rede de segurança determinística (críticos, revisão). |
| **Controle** | `ratelimit.py` | Limitador da chave compartilhada. |
| **Orquestração** | `pipeline.py` | Junta tudo, processa lotes, calcula métricas, exporta. |
| **Montagem** | `factory.py` | Decide a origem do modelo e injeta as dependências reais. |
| **Demo** | `demo.py` | LLM offline determinístico (sem rede) para experimentar e testar. |
| **Avaliação** | `evaluate.py` | Mede acurácia/deflexão contra um gold rotulado. |
| **Cascas** | `api.py`, `app.py`, `cli.py` | Exposição REST, web e linha de comando. |

## Decisão-chave: injeção de dependências

O `Pipeline` recebe um **`ClienteLLM`** e um **backend de `Embeddings`** por
construtor. Isso permite trocar implementações sem mexer na lógica:

- Em **produção**: cliente HTTP real (compatível com OpenAI) + embeddings locais.
- Em **demo**: `DemoLLM` heurístico + `EmbeddingsFake`.
- Em **testes**: `FakeLLM` com respostas canned + `EmbeddingsFake`.

A "origem do modelo" (provedor gratuito, BYOK ou Ollama local) é **só
configuração** — muda `base_url`/`model`/`api_key` e nada mais no código (RNF03).

## Por que essa separação importa para um portfólio

Ela demonstra, em código, três competências de engenharia: **inversão de
dependências** (núcleo não conhece a casca), **separação de responsabilidades**
(regra de negócio fora do modelo) e **testabilidade** (tudo roda sem rede). Veja
os trade-offs detalhados em [09 — Decisões técnicas](09-testes-e-decisoes.md).

## Próximo documento

→ [03 — Módulos, parte por parte](03-modulos.md).
