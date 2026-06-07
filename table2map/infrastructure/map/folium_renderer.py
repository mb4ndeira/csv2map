import colorsys
import copy
import json
import os
import statistics
import webbrowser
from collections import defaultdict

try:
    import folium
    from folium.plugins import MarkerCluster
except ImportError:
    raise RuntimeError("Folium não está instalado. Execute: pip install folium")

# ── Colour helpers ────────────────────────────────────────────────────────────

_HUE = {
    "red":    0.00, "orange": 0.08, "green":  0.33,
    "teal":   0.50, "blue":   0.60, "indigo": 0.67,
    "purple": 0.75, "pink":   0.90,
}
_DEFAULT_HUE = "teal"


def _hls_hex(h: float, l: float, s: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def _mono_palette(n: int, hue: str = _DEFAULT_HUE) -> list[str]:
    """n distinct shades (dark→light) of a single hue."""
    h = _HUE.get(hue, _HUE[_DEFAULT_HUE])
    if n == 1:
        return [_hls_hex(h, 0.40, 0.70)]
    return [_hls_hex(h, 0.25 + i * 0.45 / (n - 1), 0.70) for i in range(n)]


def _score_color(score: float) -> str:
    """Sequential teal: very light (score=0) → dark saturated (score=1)."""
    lightness  = 0.88 - score * 0.58   # 0.88 → 0.30
    saturation = 0.25 + score * 0.45   # 0.25 → 0.70
    return _hls_hex(0.50, lightness, saturation)


# ── Categorical detection ─────────────────────────────────────────────────────

_CATEGORICAL_MAX_VALUES = 15


def detect_categorical_columns(
    rows: list[dict],
    exclude_col: str,
    exclude_prefixes: tuple = ("gc_",),
    hue: str = _DEFAULT_HUE,
    value_order: dict[str, list[str]] | None = None,
    value_colors: dict[str, dict[str, str]] | None = None,
) -> dict[str, dict[str, str]]:
    """
    Returns {column: {value: hex_color}} for auto-detected categorical columns.

    value_order  — {col: [val, ...]}  explicit sort order per column
    value_colors — {col: {val: hex}}  explicit colors, bypasses palette generation
    """
    counts: dict[str, set] = defaultdict(set)
    for row in rows:
        for k, v in row.items():
            if k == exclude_col or any(k.startswith(p) for p in exclude_prefixes):
                continue
            val = str(v).strip() if v is not None else ""
            if val:
                counts[k].add(val)

    result = {}
    for col, values in counts.items():
        if 2 <= len(values) <= _CATEGORICAL_MAX_VALUES:
            order = (value_order or {}).get(col, [])
            ordered = [v for v in order if v in values]
            ordered += sorted(v for v in values if v not in order)
            explicit = (value_colors or {}).get(col)
            if explicit:
                result[col] = {v: explicit.get(v, "#888888") for v in ordered}
            else:
                palette = _mono_palette(len(ordered), hue)
                result[col] = {val: palette[i] for i, val in enumerate(ordered)}
    return result


# ── Tiles ─────────────────────────────────────────────────────────────────────

_TILE_CONFIGS: dict[str, str | tuple[str, str]] = {
    "positron":  "CartoDB positron",
    "voyager":   (
        "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png",
        "© <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors "
        "© <a href='https://carto.com/attributions'>CARTO</a>",
    ),
    "dark":      "CartoDB dark_matter",
    "osm":       "OpenStreetMap",
    "satellite": "Esri WorldImagery",
    "esri":      "Esri WorldStreetMap",
}
TILES = {k: k for k in _TILE_CONFIGS}
DEFAULT_TILE = "voyager"


def _make_map(lat: float, lon: float, zoom: int, tile_key: str) -> "folium.Map":
    cfg = _TILE_CONFIGS.get(tile_key, tile_key)
    m = folium.Map(location=[lat, lon], zoom_start=zoom, tiles=None)
    if isinstance(cfg, tuple):
        url, attr = cfg
        folium.TileLayer(tiles=url, attr=attr, name="Mapa base").add_to(m)
    else:
        folium.TileLayer(tiles=cfg, name="Mapa base").add_to(m)
    return m


# ── Point-in-polygon (ray-casting, no external deps) ─────────────────────────

def _pip_ring(lon: float, lat: float, ring: list) -> bool:
    x, y = lon, lat
    inside = False
    j = len(ring) - 1
    for i, (xi, yi) in enumerate(ring):
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _pip_geometry(lon: float, lat: float, geometry: dict) -> bool:
    t, c = geometry["type"], geometry["coordinates"]
    if t == "Polygon":
        return _pip_ring(lon, lat, c[0])
    if t == "MultiPolygon":
        return any(_pip_ring(lon, lat, poly[0]) for poly in c)
    return False


# ── Neighbourhood choropleth ──────────────────────────────────────────────────

def _assign_points_to_neighbourhoods(
    points: list[tuple], geojson: dict
) -> dict[str, list[dict]]:
    """Map each point's row dict into the neighbourhood it falls in."""
    from table2map.utils import spinner
    names = [f["properties"].get("name", f"Bairro {i}") for i, f in enumerate(geojson["features"])]
    buckets: dict[str, list[dict]] = {n: [] for n in names}
    msg = f"Calculando pontos por bairro ({len(points)} pontos × {len(names)} bairros)"
    with spinner(msg):
        for lat, lon, row in points:
            for i, feat in enumerate(geojson["features"]):
                if _pip_geometry(lon, lat, feat["geometry"]):
                    buckets[names[i]].append(row)
                    break
    return buckets


def _add_choropleth_boundaries(
    m: "folium.Map",
    geojson_path: str,
    points: list[tuple],
    hue: str = _DEFAULT_HUE,
    score_col: str | None = None,
    score_map: dict[str, float] | None = None,
    score_k: float = 3.0,
) -> None:
    h = _HUE.get(hue, _HUE[_DEFAULT_HUE])

    with open(geojson_path) as f:
        geojson = copy.deepcopy(json.load(f))

    buckets = _assign_points_to_neighbourhoods(points, geojson)

    if score_col and score_map:
        _apply_score_choropleth(geojson, buckets, score_col, score_map, score_k)
        tooltip_fields   = ["name", "_total", "_score_label"] + [f"_v_{i}" for i in range(len(score_map))]
        tooltip_aliases  = ["Bairro:", "Total:", "Engajamento:"] + [f"{v}:" for v in score_map]
        short = score_col if len(score_col) <= 35 else score_col[:34] + "…"
        layer_name = f"Colorir por: {short}"
    else:
        _apply_count_choropleth(geojson, buckets, h)
        tooltip_fields  = ["name", "_total"]
        tooltip_aliases = ["Bairro:", "Pontos:"]
        layer_name = "Bairros"

    fg = folium.FeatureGroup(name=layer_name, show=True)
    folium.GeoJson(
        geojson,
        style_function=lambda f: {
            "fillColor":   f["properties"]["_fill"],
            "fillOpacity": f["properties"]["_opacity"],
            "color":       "#555",
            "weight":      1.2,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=tooltip_fields,
            aliases=tooltip_aliases,
            localize=True,
        ),
    ).add_to(fg)
    fg.add_to(m)


def _apply_count_choropleth(
    geojson: dict, buckets: dict[str, list], h: float
) -> None:
    max_n = max((len(v) for v in buckets.values()), default=1) or 1
    for feat in geojson["features"]:
        name = feat["properties"].get("name", "")
        n = len(buckets.get(name, []))
        feat["properties"]["_total"] = n
        if n == 0:
            feat["properties"]["_fill"]    = "#cccccc"
            feat["properties"]["_opacity"] = 0.20
        else:
            intensity = n / max_n
            feat["properties"]["_fill"]    = _hls_hex(h, 0.88 - intensity * 0.55, 0.60)
            feat["properties"]["_opacity"] = round(0.20 + intensity * 0.50, 2)


def _apply_score_choropleth(
    geojson: dict,
    buckets: dict[str, list],
    score_col: str,
    score_map: dict[str, float],
    score_k: float,
) -> None:
    """Bayesian-smoothed score choropleth. score_map: {value → 0..1}."""
    # Compute global mean across all scoreable points
    all_scores = []
    for rows in buckets.values():
        for row in rows:
            v = str(row.get(score_col, "")).strip()
            if v in score_map:
                all_scores.append(score_map[v])
    global_mean = (sum(all_scores) / len(all_scores)) if all_scores else 0.5

    scored = []
    for feat in geojson["features"]:
        name = feat["properties"].get("name", "")
        rows = buckets.get(name, [])
        n = len(rows)
        feat["properties"]["_total"] = n

        # Per-value breakdown for tooltip
        for i, val in enumerate(score_map):
            cnt = sum(1 for r in rows if str(r.get(score_col, "")).strip() == val)
            feat["properties"][f"_v_{i}"] = cnt

        if n == 0:
            feat["properties"]["_fill"]        = "#dddddd"
            feat["properties"]["_opacity"]     = 0.15
            feat["properties"]["_score_label"] = "—"
        else:
            local_scores = [
                score_map[str(r.get(score_col, "")).strip()]
                for r in rows
                if str(r.get(score_col, "")).strip() in score_map
            ]
            if not local_scores:
                feat["properties"]["_fill"]        = "#dddddd"
                feat["properties"]["_opacity"]     = 0.15
                feat["properties"]["_score_label"] = "—"
                continue
            local_mean = sum(local_scores) / len(local_scores)
            bayes = (score_k * global_mean + len(local_scores) * local_mean) / (score_k + len(local_scores))
            feat["properties"]["_fill"]        = _score_color(bayes)
            feat["properties"]["_opacity"]     = 0.55
            feat["properties"]["_score_label"] = f"{bayes * 100:.0f}%"
            scored.append((name, n, local_mean, bayes))

    scored.sort(key=lambda x: -x[3])
    print(f"\nScore de engajamento por bairro (coluna: '{score_col}'):")
    print(f"  média global: {global_mean * 100:.0f}%  |  k={score_k}")
    print(f"  {'Bairro':<30} {'N':>4}  {'Local':>7}  {'Bayesian':>9}")
    print(f"  {'-'*55}")
    for name, n, local, bayes in scored:
        print(f"  {name:<30} {n:>4}  {local*100:>6.0f}%  {bayes*100:>8.0f}%")
    print()


# ── Outlier filtering ─────────────────────────────────────────────────────────

def _cluster_latlons(lats: list[float], lons: list[float]) -> tuple[list, list]:
    """Return (lats, lons) with statistical outliers removed (3.5× MAD)."""
    def _filter(vals):
        med = statistics.median(vals)
        mad = statistics.median([abs(v - med) for v in vals]) or 0.01
        thr = 3.5 * mad * 1.4826
        return [v for v in vals if abs(v - med) <= thr]
    return _filter(lats), _filter(lons)


# ── Main render ───────────────────────────────────────────────────────────────

def render(
    points: list[tuple[float, float, dict]],
    output_path: str,
    address_col: str = "address",
    cluster: bool = True,
    open_browser: bool = True,
    tiles: str = DEFAULT_TILE,
    boundaries: str = None,
    hue: str = _DEFAULT_HUE,
    value_order: dict[str, list[str]] | None = None,
    value_colors: dict[str, dict[str, str]] | None = None,
    choropleth_col: str | None = None,
    choropleth_scores: dict[str, float] | None = None,
    choropleth_k: float = 3.0,
) -> None:
    rows = [row for _, _, row in points]
    categorical = detect_categorical_columns(
        rows, exclude_col=address_col, hue=hue,
        value_order=value_order, value_colors=value_colors,
    )

    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    center_lat = statistics.median(lats)
    center_lon = statistics.median(lons)
    m = _make_map(center_lat, center_lon, zoom=13, tile_key=tiles)
    core = _cluster_latlons(lats, lons)
    pad = 0.02
    m.fit_bounds([[min(core[0]) - pad, min(core[1]) - pad],
                  [max(core[0]) + pad, max(core[1]) + pad]])

    if boundaries:
        _add_choropleth_boundaries(
            m, boundaries, points, hue=hue,
            score_col=choropleth_col,
            score_map=choropleth_scores,
            score_k=choropleth_k,
        )

    if categorical:
        multi = len(categorical) > 1
        for col_idx, (col, color_map) in enumerate(categorical.items()):
            if multi:
                label = col if len(col) <= 30 else col[:29] + "…"
                fg_name = f"Marcadores — {label}"
            else:
                fg_name = "Marcadores"
            fg = folium.FeatureGroup(name=fg_name, show=(col_idx == 0))
            cluster = MarkerCluster(
                options={
                    "showCoverageOnHover": False,
                    "zoomToBoundsOnClick": True,
                    "maxClusterRadius": 40,
                    "spiderfyOnMaxZoom": True,
                }
            )
            for lat, lon, row in points:
                val = str(row.get(col, "")).strip()
                color = color_map.get(val, "#888888")
                popup_html = _build_popup(row, address_col, highlight_col=col)
                icon_html = (
                    f"<div style='width:14px;height:14px;border-radius:50%;"
                    f"background:{color};border:2.5px solid white;"
                    f"box-shadow:0 1px 4px rgba(0,0,0,0.35)'></div>"
                )
                folium.Marker(
                    location=[lat, lon],
                    icon=folium.DivIcon(html=icon_html, icon_size=(14, 14), icon_anchor=(7, 7)),
                    popup=folium.Popup(popup_html, max_width=300),
                    tooltip=f"{row.get(address_col, '')} — {col}: {val or '—'}",
                ).add_to(cluster)
            cluster.add_to(fg)
            fg.add_to(m)
    else:
        layer = MarkerCluster() if cluster else m
        for lat, lon, row in points:
            has_error = bool(row.get("gc_error", "").strip())
            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(_build_popup(row, address_col), max_width=300),
                tooltip=row.get(address_col, f"{lat:.4f}, {lon:.4f}"),
                icon=folium.Icon(color="red" if has_error else "blue", icon="map-marker", prefix="fa"),
            ).add_to(layer)
        if cluster:
            layer.add_to(m)

    if categorical:
        _add_legend(m, categorical)

    folium.LayerControl(collapsed=False).add_to(m)
    m.save(output_path)

    if open_browser:
        webbrowser.open(f"file://{os.path.abspath(output_path)}")


# ── Popup builder ─────────────────────────────────────────────────────────────

def _build_popup(row: dict, address_col: str, highlight_col: str = None) -> str:
    lines = []
    original = row.get(address_col, "")
    if original:
        lines.append(f"<b>Endereço:</b> {original}")
    for label, key in [
        ("CEP",    "gc_postcode"),
        ("Cidade", "gc_city"),
        ("Bairro", "gc_neighborhood"),
        ("Tipo",   "gc_type"),
    ]:
        value = str(row.get(key, "")).strip()
        if value:
            lines.append(f"<b>{label}:</b> {value}")
    for k, v in row.items():
        if k == address_col or k.startswith("gc_"):
            continue
        val = str(v).strip() if v else ""
        if val:
            style = " style='font-weight:bold;color:#333'" if k == highlight_col else ""
            lines.append(f"<span{style}><b>{k}:</b> {val}</span>")
    error = str(row.get("gc_error", "")).strip()
    if error:
        lines.append(f'<span style="color:red"><b>Erro:</b> {error}</span>')
    return "<br>".join(lines)


# ── Legend ────────────────────────────────────────────────────────────────────

def _add_legend(m: "folium.Map", categorical: dict[str, dict[str, str]]) -> None:
    sections = []
    for col, color_map in categorical.items():
        items = "".join(
            f"<div style='display:flex;align-items:center;gap:6px;margin:2px 0'>"
            f"<span style='width:12px;height:12px;border-radius:50%;"
            f"background:{color};border:1.5px solid rgba(0,0,0,.2);display:inline-block'></span>"
            f"<span>{val}</span></div>"
            for val, color in color_map.items()
        )
        sections.append(
            f"<div style='margin-bottom:10px'>"
            f"<div style='font-weight:bold;font-size:12px;margin-bottom:4px'>{col}</div>"
            f"{items}</div>"
        )

    legend_html = f"""
    <div style='position:fixed;bottom:30px;left:30px;z-index:1000;
                background:white;padding:12px 16px;border-radius:8px;
                box-shadow:0 2px 8px rgba(0,0,0,0.2);font-size:13px;
                font-family:sans-serif;max-width:220px'>
        <div style='font-weight:bold;margin-bottom:8px;font-size:14px'>Legenda</div>
        {''.join(sections)}
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
