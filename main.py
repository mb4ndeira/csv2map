"""
csv2map — geocodifique endereços e visualize em mapas interativos.

Comandos:
    csv2map geocode "Rua X, 123, Florianópolis" --country br
    csv2map batch input.csv --country br
    csv2map batch input.xlsx --country br --output result.xlsx
    csv2map map output/file.csv
"""

import sys
import argparse

from table2map.utils import load_dotenv, make_output_path

load_dotenv()


def cmd_geocode(args):
    from table2map.use_cases.geocode_single import run

    query = " ".join(args.query)
    proximity = f"{args.lon},{args.lat}" if (args.lat and args.lon) else "ip"
    result = run(query, country=args.country, proximity=proximity)

    if result.gc_error:
        print(f"Erro: {result.gc_error}")
        sys.exit(1)

    print(f"Nome:        {result.gc_name}")
    print(f"Endereço:    {result.gc_full_address}")
    print(f"CEP:         {result.gc_postcode}")
    print(f"Cidade:      {result.gc_city}")
    print(f"Latitude:    {result.gc_latitude}")
    print(f"Longitude:   {result.gc_longitude}")
    print(f"Tipo:        {result.gc_type}")
    print(f"Confiança:   {result.gc_confidence}")


def cmd_batch(args):
    from table2map.use_cases.geocode_batch import run

    proximity = f"{args.lon},{args.lat}" if (args.lat and args.lon) else "ip"
    output = args.output or (
        "(gerado automaticamente)" if args.dry_run else make_output_path(args.input)
    )

    run(
        input_path=args.input,
        output_path=output,
        address_column=args.column,
        country=args.country,
        proximity=proximity,
        delay=args.delay,
        workers=args.workers,
        skip_empty=args.skip_empty,
        dry_run=args.dry_run,
    )


def cmd_map(args):
    from table2map.use_cases.render_map import run

    output = args.output or make_output_path(args.input, ext="html")

    run(
        input_path=args.input,
        output_path=output,
        address_col=args.address_col,
        cluster=not args.no_cluster,
        open_browser=not args.no_browser,
        tiles=args.tiles,
        boundaries=args.boundaries,
        hue=args.hue,
        bbox_padding=args.bbox_padding,
    )


def main():
    parser = argparse.ArgumentParser(
        prog="csv2map",
        description="Geocodifique endereços e visualize em mapas interativos.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --- geocode ---
    p_geocode = sub.add_parser("geocode", help="Geocodificar um único endereço")
    p_geocode.add_argument("query", nargs="+", help="Texto do endereço")
    p_geocode.add_argument("--country", "-c", help="País (ex: br, fr, us)")
    p_geocode.add_argument("--lat", type=float, help="Latitude de viés de proximidade")
    p_geocode.add_argument("--lon", type=float, help="Longitude de viés de proximidade")

    # --- batch ---
    p_batch = sub.add_parser("batch", help="Geocodificar um CSV ou XLSX de endereços")
    p_batch.add_argument("input", help="Arquivo de entrada (.csv ou .xlsx)")
    p_batch.add_argument("--column", "-col", default=None, help="Nome da coluna de endereços (padrão: primeira coluna)")
    p_batch.add_argument("--country", "-c", help="País (ex: br, fr, us)")
    p_batch.add_argument("--lat", type=float, help="Latitude de viés de proximidade")
    p_batch.add_argument("--lon", type=float, help="Longitude de viés de proximidade")
    p_batch.add_argument("--workers", "-w", type=int, default=None, help="Requisições paralelas (padrão: inferido pelo número de CPUs)")
    p_batch.add_argument("--skip-empty", action="store_true", help="Ignorar linhas com endereço vazio em vez de interromper")
    p_batch.add_argument("--delay", "-d", type=float, default=0.11, help="Segundos entre envios (padrão: 0.11 ≈ 540 req/min)")
    p_batch.add_argument("--output", "-o", help="Caminho de saída (.csv ou .xlsx)")
    p_batch.add_argument("--dry-run", action="store_true", help="Validar entrada, coluna e token sem geocodificar nem escrever saída")

    # --- map ---
    p_map = sub.add_parser("map", help="Visualizar CSV/XLSX geocodificado em mapa interativo")
    p_map.add_argument("input", help="Arquivo geocodificado (saída do comando batch)")
    p_map.add_argument("--address-col", default="address", help="Coluna do endereço original (padrão: address)")
    p_map.add_argument("--no-cluster", action="store_true", help="Desativar agrupamento de marcadores")
    p_map.add_argument("--no-browser", action="store_true", help="Não abrir o mapa no navegador")
    p_map.add_argument("--tiles", "-t", default="voyager", help="Mapa base: voyager (padrão), positron, dark, osm, satellite, esri")
    p_map.add_argument("--boundaries", "-b", default=None, help="Caminho para GeoJSON de bairros, ou 'auto' para baixar automaticamente")
    p_map.add_argument("--bbox-padding", type=float, default=0.05, help="Graus de margem ao redor dos pontos para baixar bairros (padrão: 0.05 ≈ 5 km)")
    p_map.add_argument("--hue", default="teal", help="Tom dos marcadores: teal (padrão), blue, indigo, green, purple, orange, red, pink")
    p_map.add_argument("--output", "-o", help="Caminho de saída do HTML")

    args = parser.parse_args()

    if args.command == "geocode":
        cmd_geocode(args)
    elif args.command == "batch":
        cmd_batch(args)
    elif args.command == "map":
        cmd_map(args)


if __name__ == "__main__":
    main()
