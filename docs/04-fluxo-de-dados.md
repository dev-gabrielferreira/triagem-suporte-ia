# 04 — Fluxo de um ticket

Este documento segue **um ticket** da entrada à saída, mostrando quem faz o quê.

## Visão de alto nível

```
Ticket (texto livre)
   │
   ▼
 1. Ingestão        normaliza → objeto Ticket validado
   ▼
 2. Classificação   LLM define tema, prioridade e área (JSON forçado)
   ▼
 3. Deflexão FAQ    busca semântica (embeddings) + confirmação do LLM
   │                 ├─ corresponde, confiança alta → resposta automática
   │                 └─ não → segue para humano com rascunho
   ▼
 4. Regras          termos críticos / limiar de confiança ajustam a decisão
   ▼
 5. Saída           ResultadoTriagem → API / interface / CSV / JSON + métricas
```

## Passo a passo, com código

### 1. Ingestão (`ingest.py`)

Um CSV vira uma lista de `Ticket`:

```python
tickets = ler_csv("data/exemplos/tickets.csv")
# Ticket(id="tk-001", texto="Esqueci minha senha...", canal="email", ...)
```

A interface usa `ler_csv_texto(...)` para um upload em memória, e a API recebe um
`Ticket` já validado pelo corpo da requisição.

### 2. Classificação (`classifier.py` → `llm_client.py`)

`Pipeline.triar` chama `classificar(ticket, cliente, config)`. Ela monta o prompt
(papel, listas fechadas, few-shots), chama o LLM em `json_mode`, e valida a
resposta contra as listas de temas/áreas. Resultado parcial:

```python
ResultadoTriagem(
    tema="Acesso e login", prioridade="Baixa", area_responsavel="Suporte N1",
    tipo_resolucao="Encaminhado para humano",   # padrão; FAQ pode mudar
    resposta="<rascunho>", confianca=0.9, requer_revisao_humana=False, ...
)
```

Se o JSON falhar mesmo após retry, entra o **fallback seguro** (humano, Alta,
revisão, confiança 0) — a saída **sempre** valida contra o schema (CA01).

### 3. Deflexão por FAQ (`faq_matcher.py` → `embeddings.py` + LLM)

```python
correspondencia = deflexionar(ticket, indice, cliente, config)
```

- **Estágio 1 (busca):** o `IndiceFAQ` acha a FAQ mais próxima por cosseno. Para
  "Esqueci minha senha…", a candidata é `faq-001` ("Como redefinir minha senha?").
- **Estágio 2 (confirmação):** o LLM responde `{"resolve": true, "confianca": 0.95}`.
- Como a similaridade passa do limiar **e** a confiança ≥ limiar de negócio, há
  correspondência. O pipeline **sobrescreve** a decisão:

```python
tipo_resolucao = "Resposta automática"
faq_id = "faq-001"
resposta = <resposta oficial da FAQ>
area_responsavel = <área da FAQ>
confianca = 0.95
```

Se a confirmação falhasse (FAQ "parecida porém errada") ou a similaridade fosse
baixa, `deflexionar` devolveria `None` e o ticket seguiria para humano com o
rascunho do passo 2.

### 4. Regras (`rules.py`)

Independentemente do caminho, `aplicar_regras` roda por último:

- Texto contém termo crítico (ex.: "sistema caiu", "produção parada")? →
  prioridade elevada para **no mínimo Alta** (CA02).
- `confianca < limiar`? → `requer_revisao_humana = True` (CA03).

É a rede de segurança determinística: mesmo que o LLM subestime um incidente, a
regra corrige.

### 5. Saída e métricas (`pipeline.py`)

O `ResultadoTriagem` final é devolvido pela API/interface, ou agregado em lote:

```python
resultados, metricas = pipeline.triar_lote(tickets)
# metricas: taxa_deflexao, por_area, por_prioridade, taxa_revisao
```

## Dois exemplos concretos (modo demo)

| Ticket | Caminho | Resultado |
|---|---|---|
| "Esqueci minha senha, como redefinir?" | A — FAQ | `Resposta automática`, `faq-001`, confiança 0.95 |
| "O sistema caiu e parou para todos!" | B — humano | `Bug / Erro no produto`, **Crítica**, Engenharia, revisão |

No segundo, a regra de termo crítico garante prioridade alta mesmo que a
classificação hesitasse.

## Próximo documento

→ [05 — Configuração e modos de modelo](05-configuracao-e-modos.md).
