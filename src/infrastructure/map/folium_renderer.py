import os
import webbrowser

try:
    import folium
    from folium.plugins import MarkerCluster
except ImportError:
    raise RuntimeError("Folium não está instalado. Execute: pip install folium")


def render(
    points: list[tuple[float, float, dict]],
    output_path: str,
    address_col: str = "address",
    cluster: bool = True,
    open_browser: bool = True,
) -> None:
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

    if open_browser:
        webbrowser.open(f"file://{os.path.abspath(output_path)}")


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
        value = str(row.get(key, "")).strip()
        if value:
            lines.append(f"<b>{label}:</b> {value}")
    error = str(row.get("gc_error", "")).strip()
    if error:
        lines.append(f'<span style="color:red"><b>Erro:</b> {error}</span>')
    return "<br>".join(lines)
