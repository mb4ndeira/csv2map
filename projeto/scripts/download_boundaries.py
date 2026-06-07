"""
Download neighborhood boundaries from OpenStreetMap via Overpass API.

Usage:
    # By municipality name (original mode):
    python scripts/download_boundaries.py --place "Florianópolis"
    python scripts/download_boundaries.py --place "São José" --level 9

    # From a geocoded data file (auto-computes bbox from the coordinates):
    python scripts/download_boundaries.py --from-file data/output/dataset_geocodificado.csv

    # Explicit bounding box  south,west,north,east in decimal degrees:
    python scripts/download_boundaries.py --bbox "-27.85,-48.70,-27.45,-48.35"
"""

import json
import sys
import argparse
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

sys.path.insert(0, str(PROJECT_ROOT.parent))  # make table2map importable

from table2map.infrastructure.boundaries.overpass import (
    fetch_by_bbox,
    fetch_by_place,
    to_geojson,
)


def _bbox_from_file(path: str, padding: float) -> tuple[float, float, float, float]:
    from table2map.infrastructure.io.reader import read_table

    _, rows = read_table(path)
    lats, lons = [], []
    for row in rows:
        try:
            lat = float(row.get("gc_latitude") or "")
            lon = float(row.get("gc_longitude") or "")
            lats.append(lat)
            lons.append(lon)
        except (TypeError, ValueError):
            continue

    if not lats:
        print("Erro: nenhuma coordenada válida encontrada no arquivo.")
        sys.exit(1)

    return (
        min(lats) - padding,
        min(lons) - padding,
        max(lats) + padding,
        max(lons) + padding,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Baixar limites de bairros do OpenStreetMap.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--place", help="Nome do município (ex: Florianópolis)")
    src.add_argument("--from-file", metavar="FILE", help="Arquivo geocodificado; bbox calculado automaticamente")
    src.add_argument("--bbox", metavar="S,W,N,E", help="Bounding box explícita em graus decimais")
    parser.add_argument("--level", type=int, default=10, help="Nível admin OSM dos bairros (padrão: 10; tente 9 se vazio)")
    parser.add_argument("--padding", type=float, default=0.05, help="Margem em graus ao redor do bbox (padrão: 0.05 ≈ 5 km)")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "bairros.geojson"), help="Arquivo de saída")
    args = parser.parse_args()

    if args.bbox:
        parts = [float(x) for x in args.bbox.split(",")]
        if len(parts) != 4:
            print("Erro: --bbox deve ter 4 valores: sul,oeste,norte,leste")
            sys.exit(1)
        raw = fetch_by_bbox(*parts, admin_levels=(args.level,))
    elif args.from_file:
        bbox = _bbox_from_file(args.from_file, args.padding)
        raw = fetch_by_bbox(*bbox, admin_levels=(args.level,))
    else:
        place = args.place or "Florianópolis"
        raw = fetch_by_place(place, args.level)

    geojson = to_geojson(raw)

    if not geojson["features"]:
        print("Nenhum bairro encontrado. Tente ajustar --level (ex: 9 ou 11).")
        sys.exit(1)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)

    print(f"{len(geojson['features'])} bairros salvos em '{args.output}'.")


if __name__ == "__main__":
    main()
