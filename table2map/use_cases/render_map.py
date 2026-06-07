import json
import statistics
import sys
from pathlib import Path

from pydantic import ValidationError

from table2map.domain.entities import GeocodedAddress
from table2map.infrastructure.io.reader import read_table
from table2map.infrastructure.map.folium_renderer import render


def run(
    input_path: str,
    output_path: str,
    address_col: str = "address",
    cluster: bool = True,
    open_browser: bool = True,
    tiles: str = "voyager",
    boundaries: str | None = None,
    hue: str = "teal",
    bbox_padding: float = 0.05,
    value_order: dict[str, list[str]] | None = None,
    value_colors: dict[str, dict[str, str]] | None = None,
    choropleth_col: str | None = None,
    choropleth_scores: dict[str, float] | None = None,
    choropleth_k: float = 3.0,
) -> None:
    _, rows = read_table(input_path)

    if not rows:
        sys.exit("Erro: arquivo está vazio.")

    points = []
    invalid = []
    for i, row in enumerate(rows, 1):
        try:
            validated = GeocodedAddress(**row)
            if not validated.has_coordinates:
                invalid.append(f"  Linha {i}: coordenadas ausentes")
                continue
            points.append((validated.gc_latitude, validated.gc_longitude, row))
        except ValidationError as e:
            invalid.append(f"  Linha {i}: {e.errors()[0]['msg']}")

    if invalid:
        print(f"Aviso: {len(invalid)} linha(s) inválidas serão ignoradas:")
        for msg in invalid:
            print(msg)

    if not points:
        sys.exit("Nenhuma coordenada válida encontrada no arquivo.")

    print(f"Plotando {len(points)} pontos ({len(invalid)} ignorados).")

    if boundaries == "auto":
        boundaries = _resolve_boundaries(points, output_path, padding=bbox_padding)

    render(
        points,
        output_path,
        address_col=address_col,
        cluster=cluster,
        open_browser=open_browser,
        tiles=tiles,
        boundaries=boundaries,
        hue=hue,
        value_order=value_order,
        value_colors=value_colors,
        choropleth_col=choropleth_col,
        choropleth_scores=choropleth_scores,
        choropleth_k=choropleth_k,
    )


def _cluster_points(points: list[tuple]) -> list[tuple]:
    lats = [lat for lat, _, _ in points]
    lons = [lon for _, lon, _ in points]
    med_lat = statistics.median(lats)
    med_lon = statistics.median(lons)
    mad_lat = statistics.median([abs(v - med_lat) for v in lats]) or 0.01
    mad_lon = statistics.median([abs(v - med_lon) for v in lons]) or 0.01
    thr_lat = 3.5 * mad_lat * 1.4826
    thr_lon = 3.5 * mad_lon * 1.4826
    core = [p for p in points if abs(p[0] - med_lat) <= thr_lat and abs(p[1] - med_lon) <= thr_lon]
    dropped = len(points) - len(core)
    if dropped:
        print(f"Aviso: {dropped} ponto(s) fora do cluster principal excluídos do cálculo de área.")
    return core or points


def _resolve_boundaries(points: list[tuple], output_path: str, padding: float) -> str | None:
    core = _cluster_points(points)
    lats = [lat for lat, _, _ in core]
    lons = [lon for _, lon, _ in core]
    south = min(lats) - padding
    west  = min(lons) - padding
    north = max(lats) + padding
    east  = max(lons) + padding

    print(f"Calculando área a partir de {len(core)}/{len(points)} pontos (outliers excluídos):")

    bbox_key  = f"{south:.2f}_{west:.2f}_{north:.2f}_{east:.2f}"
    cache_dir = Path.home() / ".cache" / "table2map" / "boundaries"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"{bbox_key}.geojson"

    if cache_path.exists():
        print(f"Usando limites em cache: {cache_path}")
        return str(cache_path)

    from table2map.infrastructure.boundaries.overpass import fetch_by_bbox, to_geojson

    raw     = fetch_by_bbox(south, west, north, east)
    geojson = to_geojson(raw)

    if not geojson["features"]:
        print("Aviso: nenhum bairro encontrado na área. Mapa sem limites.")
        return None

    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False)

    print(f"{len(geojson['features'])} bairros baixados e salvos em cache.")
    return str(cache_path)
