import sys

from pydantic import ValidationError

from src.domain.entities import GeocodedAddress
from src.infrastructure.io.reader import read_table
from src.infrastructure.map.folium_renderer import render


def run(
    input_path: str,
    output_path: str,
    address_col: str = "address",
    cluster: bool = True,
    open_browser: bool = True,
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

    render(points, output_path, address_col=address_col, cluster=cluster, open_browser=open_browser)
