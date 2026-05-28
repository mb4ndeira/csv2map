"""
csv2map — geocodifique endereços e visualize em mapas interativos.

Comandos:
    csv2map geocode "Rua X, 123, Florianópolis" --country br
    csv2map batch input.csv --country br
    csv2map batch input.csv --column address --country br
    csv2map map output/file.csv
"""

import sys
import argparse

from src.utils import load_dotenv, make_output_path

load_dotenv()


def cmd_geocode(args):
    from src.geocoding.api import geocode_one

    query = " ".join(args.query)
    proximity = f"{args.lon},{args.lat}" if (args.lat and args.lon) else "ip"
    result = geocode_one(query, country=args.country, proximity=proximity)

    if result["gc_error"]:
        print(f"Erro: {result['gc_error']}")
        sys.exit(1)

    print(f"Nome:        {result['gc_name']}")
    print(f"Endereço:    {result['gc_full_address']}")
    print(f"CEP:         {result['gc_postcode']}")
    print(f"Cidade:      {result['gc_city']}")
    print(f"Latitude:    {result['gc_latitude']}")
    print(f"Longitude:   {result['gc_longitude']}")
    print(f"Tipo:        {result['gc_type']}")
    print(f"Confiança:   {result['gc_confidence']}")


def cmd_batch(args):
    from src.geocoding.batch import batch_geocode

    proximity = f"{args.lon},{args.lat}" if (args.lat and args.lon) else "ip"
    output = args.output or make_output_path(args.input, "csv")

    batch_geocode(
        input_path=args.input,
        address_column=args.column,
        output_path=output,
        country=args.country,
        proximity=proximity,
        delay=args.delay,
    )



def cmd_map(args):
    from src.visualization.map import visualize

    output = args.output or make_output_path(args.input, "html")

    visualize(
        input_path=args.input,
        output_path=output,
        address_col=args.address_col,
        cluster=not args.no_cluster,
        open_browser=not args.no_browser,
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
    p_batch = sub.add_parser("batch", help="Geocodificar um CSV de endereços")
    p_batch.add_argument("input", help="Arquivo CSV de entrada")
    p_batch.add_argument("--column", "-col", default=None, help="Nome da coluna de endereços (padrão: primeira coluna)")
    p_batch.add_argument("--country", "-c", help="País (ex: br, fr, us)")
    p_batch.add_argument("--lat", type=float, help="Latitude de viés de proximidade")
    p_batch.add_argument("--lon", type=float, help="Longitude de viés de proximidade")
    p_batch.add_argument("--delay", "-d", type=float, default=0.11, help="Segundos entre requisições (padrão: 0.11)")
    p_batch.add_argument("--output", "-o", help="Caminho de saída personalizado")

    # --- map ---
    p_map = sub.add_parser("map", help="Visualizar CSV geocodificado em mapa interativo")
    p_map.add_argument("input", help="CSV geocodificado (saída do comando batch)")
    p_map.add_argument("--address-col", default="address", help="Coluna do endereço original (padrão: address)")
    p_map.add_argument("--no-cluster", action="store_true", help="Desativar agrupamento de marcadores")
    p_map.add_argument("--no-browser", action="store_true", help="Não abrir o mapa no navegador")
    p_map.add_argument("--output", "-o", help="Caminho de saída personalizado")

    args = parser.parse_args()

    if args.command == "geocode":
        cmd_geocode(args)
    elif args.command == "batch":
        cmd_batch(args)
    elif args.command == "map":
        cmd_map(args)


if __name__ == "__main__":
    main()
