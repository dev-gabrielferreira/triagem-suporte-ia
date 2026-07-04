#!/usr/bin/env bash
# Implantação em um comando. Rode no VPS, a partir da raiz do repositório:
#   bash deploy/deploy.sh
#
# Faz build da imagem, sobe api+app+caddy e mostra o status. Idempotente:
# rode de novo após `git pull` para atualizar.
set -euo pipefail

# Raiz do repositório (um nível acima deste script).
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "ERRO: .env não encontrado. Crie a partir do modelo:" >&2
  echo "  cp .env.example .env  &&  edite LLM_*, SERVICE_TOKEN, *_DOMAIN, ACME_EMAIL" >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "ERRO: Docker não encontrado. Instale o Docker Engine + plugin Compose." >&2
  exit 1
fi

# --env-file explícito: garante que ${APP_DOMAIN} etc. sejam interpolados a
# partir do .env da raiz, independentemente do diretório do arquivo compose.
COMPOSE="docker compose --env-file .env -f deploy/docker-compose.yml"

echo ">> Subindo a stack (build + up -d)..."
$COMPOSE up -d --build

echo ">> Status dos serviços:"
$COMPOSE ps

cat <<'EOF'

Pronto. Próximos passos:
  - Confira os healthchecks acima ("healthy").
  - Logs:        docker compose -f deploy/docker-compose.yml logs -f api app caddy
  - Interface:   https://$APP_DOMAIN
  - API/Swagger: https://$API_DOMAIN/docs
  (O Caddy emite o certificado TLS no primeiro acesso aos domínios.)
EOF
