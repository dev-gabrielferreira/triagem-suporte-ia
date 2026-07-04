# 09 — Testes e decisões técnicas

## Estratégia de testes

O princípio "núcleo como biblioteca" paga aqui: **tudo roda sem rede**. A suíte
(`pytest`) usa um **LLM fake** (a heurística de `demo.py`) e **embeddings fake**,
então é rápida, determinística e não gasta API.

```bash
pytest -q          # ~70 testes, sem rede
```

| Arquivo de teste | Cobre |
|---|---|
| `test_models.py` | Validação de faixa de `confianca`, enums, defaults independentes. |
| `test_config.py` | Listas fechadas; override de `LIMIAR_CONFIANCA` pelo env. |
| `test_ingest.py` | CSV de arquivo, CSV de texto (upload), pasta de `.txt`, linhas vazias. |
| `test_rules.py` | Termo crítico eleva prioridade; limiar dispara revisão; não muta o original. |
| `test_llm_client.py` | Fake; chave mascarada/não logada; **sem retry em 4xx**; limitador no wrapper. |
| `test_ratelimit.py` | Bloqueio ao estourar (orienta BYOK); janela deslizante com relógio fake. |
| `test_classifier.py` | Prompt com listas; parse de JSON com cerca; retry; fallback seguro. |
| `test_faq_matcher.py` | Busca por paráfrase; confirma a certa; rejeita "parecida porém errada". |
| `test_pipeline.py` | Ponta a ponta: schema válido, FAQ→automática, sem FAQ→humano, métricas, export. |
| `test_factory.py` | Seleção de modo (demo/compartilhado/BYOK); limitador só no compartilhado. |
| `test_api.py` | 200 com token, 401 sem, 422 inválido, `/healthz`, OpenAPI. |
| `test_app.py` | Smoke do Streamlit via `AppTest`: inicia sem exceção; BYOK não vaza na tela. |
| `test_evaluate.py` | Métricas em faixa; qualidade razoável do demo; relatório. |

## Mapa critério de aceitação → teste

| CA | O que exige | Onde é verificado |
|---|---|---|
| CA01 | Toda saída valida contra o schema (após retry/fallback) | `test_classifier`, `test_pipeline` |
| CA02 | Termo crítico → prioridade Alta/Crítica | `test_rules`, `test_pipeline` |
| CA03 | `confianca < limiar` → revisão humana | `test_rules` |
| CA04 | FAQ confirmada → resposta automática + `faq_id` | `test_faq_matcher`, `test_pipeline` |
| CA05 | Sem FAQ → humano, área válida, rascunho não vazio | `test_pipeline` |
| CA06 | Tema/área dentro das listas | `test_pipeline`, `test_config` |
| CA07 | CSV de N linhas → N registros + métricas | `test_pipeline` |
| CA08 | Pipeline roda com LLM fake, sem API real | toda a suíte |
| CA09 | Limite excedido → bloqueio com orientação ao BYOK | `test_ratelimit`, `test_llm_client` |
| CA10 | Chave BYOK não persistida nem logada | `test_llm_client`, `test_app` |
| CA11 | API: 200/401/422, `/docs` | `test_api` |
| CA12 | Nenhum segredo no repositório | `.gitignore` + revisão |

## CI

`.github/workflows/ci.yml` roda em **Python 3.11 e 3.12**: instala `-e .[web,dev]`,
roda `pytest` e a avaliação rotulada. A instalação **editável** faz `suporte`
resolver para `src/`, então `python -m suporte avaliar` acha `data/` sem
configuração extra.

## Decisões técnicas e trade-offs

- **API-first com FastAPI.** O pipeline vira serviço REST com `/docs` automático.
  Contratos Pydantic viram schemas da API de graça.
- **Núcleo como biblioteca; API/interface como cascas finas.** Testes rápidos
  (chamam o núcleo direto) e integração real em produção.
- **Deflexão em duas camadas.** Busca semântica entende paráfrases; a confirmação
  do LLM evita a FAQ "parecida porém errada". Um sem o outro falha.
- **Regras separadas do modelo.** A lógica crítica (`rules.py`) é determinística
  e testável sem mocks — rede de segurança independente do LLM.
- **Embeddings locais por padrão; fake em dev/CI.** Custo zero, dados na máquina;
  o fake evita baixar modelos pesados.
- **LLM via API/BYOK por padrão, local como opção.** Honesto quanto ao hardware:
  no KVM 2, LLM local só roda modelos pequenos e fracos em JSON/abstenção.
- **Modo demo offline empacotado.** A demo "clica e roda" sem chave, e a mesma
  heurística alimenta os testes — um código, dois usos.
- **Hash estável no embedding fake.** Reprodutibilidade (RNF05) e CI estável.
- **Segredos só em ambiente/memória.** Chave mascarada em `repr`/log; token
  comparado em tempo constante; `.env` no `.gitignore`.

## Limitações conhecidas

- A qualidade "real" depende do provedor plugado; o demo é heurístico.
- O gold de avaliação é pequeno (ponto de partida).
- Ingestão cobre CSV/texto; integração com e-mail/ticketing real fica para depois.
- O `RateLimiter` é simples (janela deslizante, processo único), suficiente para o MVP.

## Fim

Voltar ao [índice da documentação](README.md).
