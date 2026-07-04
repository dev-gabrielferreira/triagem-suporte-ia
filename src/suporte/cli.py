"""Interface de linha de comando (RF17).

Uso:
    python -m suporte processar data/exemplos/tickets.csv --saida resultado.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .evaluate import avaliar, carregar_rotulos, formatar_relatorio
from .factory import construir_pipeline
from .ingest import ler_csv
from .pipeline import exportar_csv, exportar_json


def _comando_processar(args: argparse.Namespace) -> int:
    tickets = ler_csv(args.entrada)
    if not tickets:
        print(f"Nenhum ticket encontrado em {args.entrada}", file=sys.stderr)
        return 1

    pipeline = construir_pipeline()
    resultados, metricas = pipeline.triar_lote(tickets)

    saida = Path(args.saida)
    if saida.suffix.lower() == ".json":
        exportar_json(resultados, metricas, saida)
    else:
        exportar_csv(resultados, saida)

    print(f"Processados {metricas.total} tickets -> {saida}")
    print(
        f"  Respostas automáticas: {metricas.respostas_automaticas} "
        f"(deflexão {metricas.taxa_deflexao:.0%})"
    )
    print(
        f"  Requerem revisão: {metricas.requer_revisao} "
        f"({metricas.taxa_revisao:.0%})"
    )
    print(f"  Por área: {metricas.por_area}")
    print(f"  Por prioridade: {metricas.por_prioridade}")
    return 0


def _comando_avaliar(args: argparse.Namespace) -> int:
    rotulos = carregar_rotulos(args.rotulos)
    if not rotulos:
        print(f"Nenhum rótulo encontrado em {args.rotulos}", file=sys.stderr)
        return 1
    pipeline = construir_pipeline()
    relatorio = avaliar(rotulos, pipeline)
    print(formatar_relatorio(relatorio))
    return 0


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="suporte",
        description="Agente de triagem e atendimento automático de tickets.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    proc = sub.add_parser("processar", help="Processa um CSV de tickets em lote.")
    proc.add_argument("entrada", help="Caminho do CSV de tickets.")
    proc.add_argument(
        "--saida",
        default="resultado.csv",
        help="Arquivo de saída (.csv ou .json). Padrão: resultado.csv",
    )
    proc.set_defaults(func=_comando_processar)

    aval = sub.add_parser(
        "avaliar", help="Mede acurácia e deflexão contra um CSV rotulado."
    )
    aval.add_argument(
        "rotulos",
        nargs="?",
        default="data/avaliacao/rotulos.csv",
        help="CSV de rótulos. Padrão: data/avaliacao/rotulos.csv",
    )
    aval.set_defaults(func=_comando_avaliar)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
