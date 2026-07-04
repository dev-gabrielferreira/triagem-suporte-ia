# 03 — Módulos, parte por parte

Cada arquivo de `src/suporte/`, explicado: **o que faz**, **o que recebe/devolve**
e **as decisões** por trás dele. A ordem segue as dependências (de baixo para
cima).

---

## `models.py` — os contratos

Define os tipos Pydantic que circulam por todo o sistema. São a **única fonte de
verdade** dos dados e viram, sem retrabalho, os schemas da API/OpenAPI.

- **`Prioridade`** (enum): `Baixa`, `Média`, `Alta`, `Crítica`.
- **`TipoResolucao`** (enum): `Resposta automática`, `Encaminhado para humano`.
- **`Ticket`**: o ticket de entrada (`id`, `texto`, e opcionais `canal`,
  `remetente`, `assunto`, `recebido_em`).
- **`ItemFAQ`**: par pergunta→resposta curado (`id`, `pergunta`, `resposta`,
  `area`, `tags`). Um *validator* normaliza espaços/quebras de linha em
  `pergunta`/`resposta` (escalares YAML dobrados deixam `\n` nas pontas).
- **`ResultadoTriagem`**: a decisão estruturada de saída. Campo `confianca` é
  validado em `[0,1]` (`Field(ge=0, le=1)`).
- **`ConfigLLM`**: configuração do cliente (`base_url`, `model`, `api_key`,
  `origem_chave`).

**Decisão:** contratos Pydantic v2 garantem que toda saída valide contra um
schema (CA01) e que a API ganhe documentação automática de graça.

---

## `config.py` — configuração e dados externos

Carrega o que fica **fora do código**: listas fechadas, parâmetros e o banco de FAQ.

- **`ConfigNegocio`**: `temas`, `areas`, `limiar_confianca`, `termos_criticos`.
- **`carregar_config()`**: lê `config.yaml` e valida. O env `LIMIAR_CONFIANCA`,
  se definido, **sobrescreve** o valor do YAML.
- **`carregar_faq()`**: lê `faq.yaml`, validando cada item em `ItemFAQ`; devolve
  uma **tupla** (imutável/hasheável, compatível com cache).
- **`config_llm_do_ambiente()`**: monta `ConfigLLM` a partir das variáveis `LLM_*`.
- **Diretório de dados:** o env **`SUPORTE_DATA_DIR`** tem prioridade; isso é o
  que faz o pacote funcionar **instalado** (em container), onde o caminho
  relativo ao código não apontaria mais para `data/`.

**Decisão:** `@lru_cache` evita reler/revalidar YAML a cada chamada. Temas/áreas
fora da lista são rejeitados (CA06).

---

## `ingest.py` — entrada de tickets

Normaliza dados heterogêneos em `Ticket` validados.

- **`ler_csv(caminho)`**: lê CSV com cabeçalho (mínimo `id`, `texto`); campos
  opcionais vazios viram `None`; pula linhas sem texto.
- **`ler_csv_texto(conteudo)`**: mesma lógica, mas a partir de uma **string em
  memória** (ex.: upload na interface) — sem tocar o disco.
- **`ler_pasta(caminho)`**: cada arquivo `.txt` vira um `Ticket`.

**Decisão:** a lógica de parsing de linhas é compartilhada (`_tickets_de_linhas`)
entre o leitor de arquivo e o de texto, evitando duplicação.

---

## `embeddings.py` — busca semântica

Converte textos em vetores para a busca da FAQ. Backend **configurável**.

- **`Embeddings`** (Protocol): `encode(textos) -> list[list[float]]`.
- **`EmbeddingsLocais`**: backend real (CPU) via `sentence-transformers`, com
  **import tardio** (o núcleo continua importável sem a dependência pesada).
- **`EmbeddingsFake`**: determinístico, saco-de-palavras com **hash estável**
  (`hashlib.md5`, independente de `PYTHONHASHSEED` → reprodutível). Paráfrases
  que compartilham vocabulário ganham cosseno alto — basta para validar a lógica.
- **`similaridade_cosseno(a, b)`** e **`construir_embeddings(modelo)`** (fábrica:
  nome de modelo → local; vazio → fake).

**Decisão:** embeddings locais por padrão (CPU, custo zero, dados na máquina,
RNF03); o fake evita baixar modelos em dev/CI.

---

## `llm_client.py` — falando com o LLM

Cliente compatível com OpenAI, **injetável**, com fake para testes.

- **`ClienteLLM`** (Protocol): `completar(prompt, *, json_mode, temperatura) -> str`.
- **`ClienteOpenAICompat`**: chama `/chat/completions` via `httpx`. Faz **retry
  com backoff** em falhas transitórias, mas **falha rápido em 4xx** (exceto 429)
  — uma chave/modelo inválidos não melhoram repetindo. A `api_key` **nunca**
  aparece em `repr` nem em log (mascarada como `***`, CA10).
- **`ClienteComLimite`**: decorator que aplica um `RateLimiter` antes de cada
  chamada — usado **só** no caminho da chave compartilhada.
- **`FakeLLM`**: respostas canned (em ordem) ou um `responder(prompt)`; registra
  as chamadas. É o que torna o pipeline testável sem rede.

**Decisão:** encapsular a chave e mascará-la atende RNF02/CA10; o decorator de
limite mantém o limitador fora da lógica de negócio (composição limpa).

---

## `ratelimit.py` — controle da chave compartilhada

- **`RateLimiter(maximo, janela_s)`**: janela deslizante simples. `registrar()`
  consome uma unidade ou levanta `LimiteExcedido`; `permitido()` consulta sem
  consumir.
- **`LimiteExcedido`**: a mensagem **orienta o BYOK** (CA09).
- **`limiter_do_ambiente()`**: constrói a partir de `RATE_LIMIT_MAX`/`_JANELA_S`.

**Decisão:** o relógio é injetável (`_relogio`), o que torna o teste de
expiração de janela determinístico, sem `sleep`.

---

## `parsing.py` — JSON tolerante a ruído

- **`extrair_json(bruto)`**: extrai um objeto JSON de uma resposta de LLM,
  lidando com cercas de código (```` ```json ```` ) e texto antes/depois do
  objeto (pega o primeiro `{...}` balanceado).
- **`ErroParsing`**: levantado quando nada interpretável é encontrado.

**Decisão:** modelos nem sempre respeitam "responda só JSON"; este utilitário
absorve o ruído comum antes do retry.

---

## `classifier.py` — classificação (tema, prioridade, área)

- **`montar_prompt_classificacao(ticket, config)`**: monta o prompt com papel,
  listas fechadas de temas/áreas, regras de prioridade, instrução de JSON
  estrito e **2–3 few-shots** (crítico/trivial/ambíguo).
- **`classificar(ticket, cliente, config, *, max_tentativas=2)`**: chama o LLM,
  faz parse + valida contra as listas; em falha persistente devolve um
  **fallback seguro** (encaminhar humano, prioridade Alta, revisão, confiança 0)
  que ainda valida contra o schema (RNF01/CA01).

**Decisão:** tudo que sai do classificador é `ResultadoTriagem` com
`tipo_resolucao = HUMANO` por padrão; a deflexão por FAQ pode sobrescrever
depois. Temperatura 0 e few-shots aumentam a consistência do JSON.

---

## `faq_matcher.py` — deflexão em dois estágios

- **`IndiceFAQ`**: pré-computa os vetores das FAQs uma vez (reuso entre tickets).
  `candidata(texto)` faz o **estágio 1** (melhor candidata por cosseno).
- **`confirmar(ticket, item, cliente)`**: **estágio 2** — o LLM decide se a FAQ
  *resolve mesmo* o ticket (`{"resolve": bool, "confianca": float}`).
- **`deflexionar(...)`**: só devolve uma `CorrespondenciaFAQ` quando a busca
  passa do limiar de similaridade **e** o LLM confirma com confiança ≥ o limiar
  de negócio. Caso contrário, `None` (segue para humano).

**Decisão:** os dois estágios evitam a FAQ "parecida porém errada" e a "política
inventada" — só entra resposta oficial, e só quando cabe (CA04).

---

## `rules.py` — rede de segurança determinística

- **`contem_termo_critico(texto, termos)`**: casa termos sem acento/caixa.
- **`aplicar_regras(resultado, texto, termos_criticos, limiar)`**: eleva a
  prioridade para **no mínimo Alta** se há termo crítico (CA02) e marca
  **`requer_revisao_humana`** quando a confiança fica abaixo do limiar (CA03).
  Não muta o objeto recebido — devolve uma cópia ajustada.

**Decisão:** essa lógica é **independente do LLM** e 100% testável sem mocks —
é a "rede de segurança" que garante comportamento previsível em casos críticos.

---

## `pipeline.py` — orquestração e métricas

- **`Pipeline(cliente, config, faqs, embeddings)`**: monta o `IndiceFAQ` uma vez.
- **`triar(ticket)`**: classifica → tenta deflexão (se confirmada, sobrescreve
  para resposta automática, com `faq_id` e a resposta oficial) → aplica regras.
- **`triar_lote(tickets)`**: processa o lote e devolve resultados + **`Metricas`**.
- **`calcular_metricas(...)`**: taxa de deflexão, distribuição por área e
  prioridade, taxa de revisão (RF13).
- **`exportar_csv` / `exportar_json`**: saída em arquivo.

**Decisão:** é **puro núcleo** — recebe um `ClienteLLM` injetado, então roda em
teste de ponta a ponta sem API real (CA01, CA04, CA05, CA07, CA08).

---

## `factory.py` — montagem e origem do modelo

Concentra a fiação e decide a **origem do modelo** (RF19):

- **`construir_pipeline(cliente=None, *, byok_key=None)`**: monta um `Pipeline`
  pronto. Com `byok_key`, usa a chave do usuário **sem limitador**; senão,
  provedor compartilhado **com limitador** ou **modo demo** offline.
- **`info_modo(byok_key=None)`**: descreve o modo ativo para a UI **sem nunca
  expor a chave**.
- Embeddings e limitador compartilhado são **singletons** (`lru_cache`), para
  não recarregar o modelo a cada interação.

**Decisão:** esse é o único lugar que conhece o ambiente; o núcleo permanece
agnóstico. BYOK não passa pelo limitador (RF16).

---

## `demo.py` — LLM offline determinístico

- **`DemoLLM`** / **`responder_demo(prompt)`**: heurística por palavra-chave que
  responde tanto à classificação quanto à confirmação de FAQ, **sem rede**.

Serve a dois propósitos: a demo "clica e roda" sem chave, e o **núcleo das
fixtures de teste** (a suíte exercita o mesmo código). Não é um classificador
"de verdade" — é honesto sobre isso.

---

## `evaluate.py` — avaliação rotulada

- **`ItemRotulado`**: uma linha do gold (texto + classificação humana esperada).
- **`avaliar(rotulos, pipeline)`**: roda o pipeline e agrega **acurácia de
  tema/área/prioridade** e a **deflexão como matriz de confusão**
  (VP/FP/VN/FN → precisão/recall/F1).
- **`carregar_rotulos` / `formatar_relatorio`**: I/O e relatório legível.

**Decisão:** roda com qualquer `Pipeline` (incl. demo), então funciona em CI sem
provedor externo. Detalhes em [07 — Avaliação](07-avaliacao.md).

---

## `api.py`, `cli.py` (e `app.py`) — as cascas finas

- **`api.py`** (FastAPI): `POST /triar`, `POST /triar/lote`, `GET /healthz`,
  `/docs` automático; auth por `X-Service-Token` comparado em **tempo constante**
  (`hmac.compare_digest`). O pipeline é uma dependência sobrescrevível nos testes.
- **`cli.py`**: subcomandos `processar` (lote → CSV/JSON + métricas) e `avaliar`.
- **`app.py`** (Streamlit): interface web — detalhada em
  [06 — Uso](06-uso-api-cli-interface.md).

**Decisão:** nenhuma regra de negócio nova aqui (RNF11) — só exposição.

## Próximo documento

→ [04 — Fluxo de um ticket](04-fluxo-de-dados.md).
