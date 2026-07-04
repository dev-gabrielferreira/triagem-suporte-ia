# Implantação (servidor próprio)

Sobe o serviço no VPS (Hostinger KVM 2 — 2 vCPU, 8 GB, sem GPU) com **Docker
Compose + Caddy (HTTPS automático) + domínio**. A API e a interface ficam em
**rede privada**; só o Caddy publica as portas 80/443. As chamadas entre
serviços usam o `SERVICE_TOKEN`.

```
┌─────────── Internet ───────────┐
│   APP_DOMAIN        API_DOMAIN  │
└───────┬─────────────────┬──────┘
        ▼                 ▼
     ┌──────────── Caddy ───────────┐   :80 / :443  (HTTPS automático)
     └───────┬─────────────────┬────┘
             ▼                 ▼
        app (Streamlit)    api (FastAPI)        rede privada "interna"
          :8501              :8000
```

## Pré-requisitos

1. VPS com Docker e plugin Compose (`docker compose version`).
2. Um domínio com **DNS** apontando para o IP do VPS:
   - `APP_DOMAIN` → interface (Streamlit)
   - `API_DOMAIN` → API (Swagger em `/docs`)
3. Portas **80** e **443** abertas no firewall (Caddy precisa delas para o ACME).

## Passos

```bash
git clone <repo> && cd <repo>
cp .env.example .env          # preencha LLM_*, SERVICE_TOKEN, *_DOMAIN, ACME_EMAIL
bash deploy/deploy.sh         # um comando: build + up -d + status
```

Ou manualmente (a partir da raiz do repositório, com `--env-file` para que os
domínios sejam interpolados do `.env`):

```bash
docker compose --env-file .env -f deploy/docker-compose.yml up -d --build
docker compose --env-file .env -f deploy/docker-compose.yml ps
```

O Caddy emite os certificados TLS automaticamente no primeiro acesso aos
domínios. Logs: `docker compose logs -f caddy`.

## Verificação pós-deploy

```bash
curl https://API_DOMAIN/healthz                      # {"status":"ok"}
curl -X POST https://API_DOMAIN/triar \
  -H "X-Service-Token: $SERVICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id":"t1","texto":"Esqueci minha senha"}'     # ResultadoTriagem
```
Abra `https://APP_DOMAIN` (interface) e `https://API_DOMAIN/docs` (Swagger).

## Origem do modelo

- **Padrão:** provedor compatível com OpenAI (gratuito + limitador) via `LLM_*`.
  Sem `LLM_BASE_URL`, sobe em **modo demo offline** (sem rede).
- **BYOK:** o usuário cola a própria chave na interface (só na sessão).
- **Embeddings:** por padrão a imagem é leve (backend fake). Para busca semântica
  real, suba com `INSTALL_EMBEDDINGS=true` e `EMBED_MODEL` definido — atenção:
  `torch` é pesado e o KVM 2 não tem GPU.

## LLM local (Ollama)

Alternativa ao provedor de API: rodar o LLM **localmente via Ollama**, que expõe
um endpoint compatível com OpenAI — então só muda a configuração, não o código
(RNF03).

1. Descomente o serviço `ollama` (e o volume `ollama_models`) no `docker-compose.yml`.
2. No `.env`:
   ```
   LLM_BASE_URL=http://ollama:11434/v1
   LLM_MODEL=llama3.2:3b
   LLM_API_KEY=ollama
   ```
3. Suba e baixe o modelo:
   ```bash
   docker compose up -d --build
   docker compose exec ollama ollama pull llama3.2:3b
   ```

> **Ciente do hardware:** o KVM 2 (2 vCPU, 8 GB, **sem GPU**) só roda modelos
> pequenos — mais lentos e menos confiáveis em JSON/abstenção. Por isso o padrão
> do projeto é **API gratuita + BYOK**; o Ollama é uma opção, não o caminho feliz.
> Os embeddings, esses sim, já rodam locais em CPU sem problema.

## Operação

- **Atualizar:** `git pull && docker compose up -d --build` (rebuild + restart).
- **Logs:** `docker compose logs -f api app`.
- **Backup:** o único estado é o volume `caddy_data` (certificados). Inclua-o na
  rotina de backup; FAQ e config vêm do repositório.
- **Rollback:** `git checkout <tag-anterior> && docker compose up -d --build`.
- **Atualizações automáticas:** descomente o serviço `watchtower` no compose
  (recomendado com registro de imagens).

## Implantação conjunta com os outros projetos

Para compartilhar uma rede entre stacks, marque a rede `interna` como
`external: true` no `docker-compose.yml` e crie-a uma vez
(`docker network create interna`). As superfícies públicas continuam atrás do
Caddy; as chamadas internas seguem autenticadas por `SERVICE_TOKEN`.
