# 07 — Avaliação rotulada

Sem medição, "parece que classifica bem" é só impressão. O harness de avaliação
transforma isso em **números reprodutíveis**.

## O conjunto gold

`data/avaliacao/rotulos.csv` tem tickets com a classificação **correta segundo um
humano**:

```csv
id,texto,tema,area,prioridade,deflexao
av-001,"Esqueci minha senha...",Acesso e login,Suporte N1,Baixa,sim
av-003,"O sistema caiu e parou...",Bug / Erro no produto,Engenharia,Crítica,nao
...
```

- `deflexao = sim` significa "deveria ser resolvido por resposta automática (FAQ)".
- É a "verdade de referência" contra a qual a saída do modelo é comparada.

## O que é medido (`evaluate.py`)

- **Acurácia de tema / área / prioridade**: proporção de acertos exatos.
- **Deflexão como classificação binária** (positivo = resposta automática), com
  matriz de confusão **VP / FP / VN / FN** → **precisão, recall e F1**.
  - **Precisão** alta = quando defletiu, era mesmo FAQ (poucos falsos positivos).
  - **Recall** alto = defletiu a maioria do que dava para defletir.
- **Lista de divergências**: cada ticket em que o modelo discordou do gold, com
  o esperado vs. o obtido — útil para inspecionar erros.

## Rodando

```bash
python -m suporte avaliar              # usa data/avaliacao/rotulos.csv
```

Exemplo de saída (modo demo):

```
Avaliação sobre 10 tickets rotulados:
  Acurácia de tema:       90%
  Acurácia de área:       100%
  Acurácia de prioridade: 90%
  Deflexão  precisão=100%  recall=75%  F1=86%  (VP=3 FP=0 VN=6 FN=1)
  Divergências (3):
    - av-008: tema 'Outros' (esp. 'Acesso e login') | ...
```

## Como ler os números

O modo demo é uma **heurística por palavra-chave**, não um modelo de verdade —
então esses números medem o quanto a heurística bate com o julgamento humano, e
o harness **expõe honestamente** onde ela erra (ex.: "2FA" caindo em "Outros").
Quando você plugar um provedor real (API/BYOK), rode a mesma avaliação para
comparar.

## Por que é reprodutível

O `EmbeddingsFake` usa um **hash estável** (`hashlib.md5`), não o `hash()` do
Python (que é randomizado por processo). Isso garante o **mesmo resultado a cada
execução** (RNF05) — essencial para a avaliação e para o CI não "piscarem".

## Próximos passos da avaliação

- Ampliar o gold (mais tickets, casos de borda).
- Medir contra o provedor real, não só o demo.
- Acompanhar a evolução das métricas ao longo do tempo.

## Próximo documento

→ [08 — Implantação](08-deploy.md).
