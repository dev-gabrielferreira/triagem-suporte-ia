# 06 — Uso: API, CLI e interface

Três formas de consumir o mesmo núcleo. Todas funcionam em **modo demo** sem
nenhuma chave.

## API REST (FastAPI)

```bash
uvicorn suporte.api:app --reload      # Swagger em http://localhost:8000/docs
```

| Endpoint | Método | Corpo | Resposta |
|---|---|---|---|
| `/healthz` | GET | — | `{"status":"ok"}` (sem token) |
| `/triar` | POST | `Ticket` | `ResultadoTriagem` |
| `/triar/lote` | POST | `list[Ticket]` | `{resultados, metricas}` |
| `/docs` | GET | — | Swagger UI interativo |

**Autenticação:** header `X-Service-Token` igual ao `SERVICE_TOKEN` do ambiente.
Sem token → **401**; corpo fora do schema → **422** (validação Pydantic/FastAPI).

```bash
# Triar um ticket
curl -X POST http://localhost:8000/triar \
  -H "X-Service-Token: $SERVICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id":"t1","texto":"Esqueci minha senha, como redefinir?"}'
```

```json
{
  "id": "t1",
  "tema": "Acesso e login",
  "prioridade": "Baixa",
  "area_responsavel": "Suporte N1",
  "tipo_resolucao": "Resposta automática",
  "faq_id": "faq-001",
  "resposta": "Acesse a tela de login e clique em 'Esqueci minha senha'...",
  "confianca": 0.95,
  "requer_revisao_humana": false,
  "justificativa": "FAQ faq-001 confirmada pela busca semântica + LLM."
}
```

> **Princípio:** a API é uma casca fina (RNF11). Os testes chamam o núcleo direto
> com um LLM fake, então não é preciso subir o servidor para testar a lógica.

## CLI

```bash
# Processa um lote → CSV (ou .json) + métricas no terminal
python -m suporte processar data/exemplos/tickets.csv --saida resultado.csv

# Avaliação rotulada (acurácia + deflexão)
python -m suporte avaliar data/avaliacao/rotulos.csv
```

Saída típica do `processar`:

```
Processados 10 tickets -> resultado.csv
  Respostas automáticas: 2 (deflexão 20%)
  Requerem revisão: 0 (0%)
  Por área: {'Suporte N1': 3, 'Financeiro': 2, 'Engenharia': 3, 'Comercial': 2}
  Por prioridade: {'Baixa': 3, 'Alta': 4, 'Crítica': 1, 'Média': 2}
```

## Interface web (Streamlit)

```bash
streamlit run app.py
```

Duas abas:

- **Triar um ticket:** botões de exemplo prontos para clicar, área de texto livre,
  e o resultado estruturado (tema, prioridade, área, confiança, badge de
  deflexão, rascunho, contexto, justificativa).
- **Lote + métricas:** processa o CSV de exemplo ou um **upload**, e mostra
  métricas + gráficos (por área/prioridade) + tabela de resultados.

Na barra lateral:

- **Modo atual** (demo / compartilhado / BYOK), via `info_modo()`.
- **Campo BYOK** (`type="password"`): a chave fica **só na sessão**, com aviso
  explícito de que nunca é salva nem registrada. Os testes verificam que ela
  **não vaza** para a tela (CA10).

## Próximo documento

→ [07 — Avaliação rotulada](07-avaliacao.md).
