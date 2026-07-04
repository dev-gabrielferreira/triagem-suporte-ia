# 08 — Implantação (produção)

Roda no VPS (Hostinger KVM 2 — 2 vCPU, 8 GB, sem GPU) com **Docker Compose +
Caddy (HTTPS automático) + domínio**. Esta página resume; o guia operacional
completo é o [deploy/README.md](../deploy/README.md).

## Topologia

```
        Internet
   APP_DOMAIN   API_DOMAIN
        │            │
        ▼            ▼
     ┌──────── Caddy ────────┐   :80/:443, HTTPS automático (Let's Encrypt)
     └────┬───────────┬──────┘
          ▼           ▼
      app:8501     api:8000       rede privada "interna" (não publica portas)
     (Streamlit)   (FastAPI)
```

Só o **Caddy** publica portas. `api` e `app` ficam em rede privada e conversam
por nome de serviço; chamadas internas são autenticadas por `SERVICE_TOKEN`.

## Os artefatos (`deploy/`)

| Arquivo | Papel |
|---|---|
| `Dockerfile` | Imagem `python:3.11-slim`; instala o pacote (`.[web]`); embeddings locais opcionais via `--build-arg INSTALL_EMBEDDINGS=true`; usuário não-root. |
| `docker-compose.yml` | Serviços `api`, `app`, `caddy` (e `ollama`/`watchtower` comentados); rede privada; healthchecks; `restart: unless-stopped`. |
| `Caddyfile` | Proxy reverso com HTTPS automático por `APP_DOMAIN` / `API_DOMAIN`. |
| `deploy.sh` | Implantação em um comando (build + up + status). |

## Subir (turnkey)

```bash
git clone <repo> && cd <repo>
cp .env.example .env          # preencha LLM_*, SERVICE_TOKEN, *_DOMAIN, ACME_EMAIL
bash deploy/deploy.sh         # build + up -d + status
```

O `deploy.sh` usa `--env-file .env` explícito para que `${APP_DOMAIN}` etc. sejam
interpolados a partir do `.env` da raiz, independentemente do diretório.

## Verificação pós-deploy

```bash
curl https://API_DOMAIN/healthz                      # {"status":"ok"}
curl -X POST https://API_DOMAIN/triar \
  -H "X-Service-Token: $SERVICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id":"t1","texto":"Esqueci minha senha"}'
```
Abra `https://APP_DOMAIN` (interface) e `https://API_DOMAIN/docs` (Swagger).

## Operação

- **Atualizar:** `git pull && bash deploy/deploy.sh` (rebuild + restart).
- **Logs:** `docker compose --env-file .env -f deploy/docker-compose.yml logs -f`.
- **Backup:** o único estado é o volume `caddy_data` (certificados TLS).
- **Atualizações automáticas:** descomente o serviço `watchtower` (RNF08).

## LLM local (Ollama)

Alternativa ao provedor de API, sem mudar código (RNF03):

1. Descomente o serviço `ollama` e o volume `ollama_models` no compose.
2. No `.env`: `LLM_BASE_URL=http://ollama:11434/v1`, `LLM_MODEL=llama3.2:3b`,
   `LLM_API_KEY=ollama`.
3. `docker compose ... up -d --build && docker compose ... exec ollama ollama pull llama3.2:3b`.

> **Ciente do hardware:** o KVM 2 não tem GPU → só modelos pequenos, mais lentos
> e menos confiáveis em JSON. Por isso o padrão do projeto é **API + BYOK**; o
> Ollama é uma opção, não o caminho feliz. Embeddings, esses sim, rodam locais
> em CPU sem problema.

## Nota de validação

Os artefatos de deploy foram validados em **sintaxe** (YAML do compose) e no
**mecanismo de dados** (pacote instalado + `SUPORTE_DATA_DIR`). O `docker compose
build/up` real precisa ser executado no VPS (ou em uma máquina com Docker).

## Próximo documento

→ [09 — Testes e decisões técnicas](09-testes-e-decisoes.md).
