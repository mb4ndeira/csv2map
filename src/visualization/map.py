import sys
import os
import csv
import webbrowser

from pydantic import BaseModel, Field, ValidationError
from typing import Annotated

try:
    import folium
    from folium.plugins import MarkerCluster
except ImportError:
    sys.exit("Folium não está instalado. Execute: pip install folium")


class GeocodedRow(BaseModel):
    model_config = {"extra": "allow"}

    gc_latitude: Annotated[float, Field(ge=-90, le=90)]
    gc_longitude: Annotated[float, Field(ge=-180, le=180)]
    gc_full_address: str = ""
    gc_street: str = ""
    gc_neighborhood: str = ""
    gc_postcode: str = ""
    gc_city: str = ""
    gc_state: str = ""
    gc_country: str = ""
    gc_type: str = ""
    gc_confidence: str = ""
    gc_error: str = ""


def _build_popup(row: dict, address_col: str) -> str:
    lines = []
    original = row.get(address_col, "")
    if original:
        lines.append(f"<b>Entrada:</b> {original}")
    for label, key in [
        ("Endereço",  "gc_full_address"),
        ("CEP",       "gc_postcode"),
        ("Cidade",    "gc_city"),
        ("Estado",    "gc_state"),
        ("Tipo",      "gc_type"),
        ("Confiança", "gc_confidence"),
    ]:
        value = row.get(key, "").strip()
        if value:
            lines.append(f"<b>{label}:</b> {value}")
    error = row.get("gc_error", "").strip()
    if error:
        lines.append(f'<span style="color:red"><b>Erro:</b> {error}</span>')
    return "<br>".join(lines)


def visualize(
    input_path: str,
    output_path: str,
    address_col: str = "address",
    cluster: bool = True,
    open_browser: bool = True,
):
    with open(input_path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        sys.exit("Erro: CSV está vazio.")

    points = []
    invalid = []
    for i, row in enumerate(rows, 1):
        try:
            validated = GeocodedRow(**row)
            points.append((validated.gc_latitude, validated.gc_longitude, row))
        except ValidationError as e:
            invalid.append(f"  Linha {i}: {e.errors()[0]['msg']} ({e.errors()[0]['loc']})")

    if invalid:
        print(f"Aviso: {len(invalid)} linha(s) com coordenadas inválidas serão ignoradas:")
        for msg in invalid:
            print(msg)

    if not points:
        sys.exit("Nenhuma coordenada válida encontrada no arquivo.")

    print(f"Plotando {len(points)} pontos ({len(invalid)} ignorados).")

    center_lat = sum(p[0] for p in points) / len(points)
    center_lon = sum(p[1] for p in points) / len(points)

    m = folium.Map(location=[center_lat, center_lon], zoom_start=13, tiles="CartoDB positron")
    layer = MarkerCluster() if cluster else m

    for lat, lon, row in points:
        popup_html = _build_popup(row, address_col)
        has_error = bool(row.get("gc_error", "").strip())
        icon = folium.Icon(color="red" if has_error else "blue", icon="map-marker", prefix="fa")
        folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=row.get(address_col, f"{lat:.4f}, {lon:.4f}"),
            icon=icon,
        ).add_to(layer)

    if cluster:
        layer.add_to(m)

    m.save(output_path)
    print(f"Mapa salvo em '{output_path}'.")

    if open_browser:
        webbrowser.open(f"file://{os.path.abspath(output_path)}")
