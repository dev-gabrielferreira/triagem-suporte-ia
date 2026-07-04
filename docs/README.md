# Documentação — Agente de Triagem de Tickets

Documentação técnica do projeto, explicada **parte por parte**. Comece pela
Visão Geral e siga a ordem; cada arquivo é independente, mas eles se encadeiam.

| # | Documento | O que cobre |
|---|---|---|
| 01 | [Visão geral](01-visao-geral.md) | O problema, a solução, e o que o sistema faz em uma frase. |
| 02 | [Arquitetura](02-arquitetura.md) | Princípio núcleo/casca, diagrama de componentes, por que cada peça existe. |
| 03 | [Módulos, parte por parte](03-modulos.md) | Cada arquivo de `src/suporte/` explicado: responsabilidade, entradas/saídas, decisões. |
| 04 | [Fluxo de um ticket](04-fluxo-de-dados.md) | A jornada de um ticket pelo pipeline, passo a passo, com exemplo real. |
| 05 | [Configuração e modos de modelo](05-configuracao-e-modos.md) | `.env`, `config.yaml`, `faq.yaml`; modos demo / compartilhado / BYOK. |
| 06 | [Uso: API, CLI e interface](06-uso-api-cli-interface.md) | Endpoints, comandos e a interface web, com exemplos prontos. |
| 07 | [Avaliação rotulada](07-avaliacao.md) | Como medimos acurácia e deflexão; métricas e como ler o relatório. |
| 08 | [Implantação (produção)](08-deploy.md) | Docker Compose + Caddy + VPS; turnkey e operação. |
| 09 | [Testes e decisões técnicas](09-testes-e-decisoes.md) | Estratégia de testes, mapa critério→teste, e os porquês de cada escolha. |

## Mapa rápido do repositório

```
.
├── src/suporte/        # o núcleo (biblioteca testável)
├── app.py              # interface web (Streamlit) — casca fina
├── data/               # config.yaml, faq.yaml, exemplos e gold de avaliação
├── tests/              # suíte pytest (LLM fake, sem rede)
├── deploy/             # Dockerfile, docker-compose.yml, Caddyfile, deploy.sh
├── docs/               # esta documentação
├── .github/workflows/  # CI
├── README.md           # apresentação do projeto
└── SPEC.md             # especificação (contratos, requisitos, critérios)
```

> Referência normativa: requisitos (RF/RNF) e critérios de aceitação (CA)
> citados aqui vivem no [SPEC.md](../SPEC.md).
