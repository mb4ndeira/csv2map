"""
Overpass API client for fetching administrative boundaries.

Two modes:
  fetch_by_bbox  — from a bounding box derived from geocoded data points
  fetch_by_place — from a named municipality (legacy mode)
"""

import json
import math
import urllib.request
import urllib.parse

from table2map.utils import spinner

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def fetch_by_bbox(
    south: float,
    west: float,
    north: float,
    east: float,
    admin_levels: tuple[int, ...] = (9, 10),
) -> dict:
    h_km = (north - south) * 111
    w_km = (east - west) * 111 * abs(math.cos(math.radians((north + south) / 2)))
    print(
        f"  bbox: ({south:.4f}, {west:.4f}) → ({north:.4f}, {east:.4f})"
        f"  [{h_km:.0f} km × {w_km:.0f} km]"
    )

    level_re = "|".join(str(l) for l in admin_levels)
    query = f"""
    [out:json][timeout:90];
    relation["boundary"="administrative"]["admin_level"~"^({level_re})$"]
        ({south:.6f},{west:.6f},{north:.6f},{east:.6f});
    out geom;
    """
    with spinner("Buscando bairros no Overpass"):
        return _query(query)


def fetch_by_place(place: str, admin_level: int) -> dict:
    query = f"""
    [out:json][timeout:60];
    area["name"="{place}"]["admin_level"="8"]->.city;
    relation["boundary"="administrative"]["admin_level"="{admin_level}"](area.city);
    out geom;
    """
    with spinner(f"Buscando bairros de '{place}'"):
        return _query(query)


def _query(query: str) -> dict:
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(OVERPASS_URL, data=data)
    req.add_header("User-Agent", "table2map/1.0")
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


# ── GeoJSON conversion (shared by renderer and download script) ───────────────

def to_geojson(overpass: dict) -> dict:
    features = []
    for element in overpass.get("elements", []):
        if element.get("type") != "relation":
            continue
        name = element.get("tags", {}).get("name", "")
        outer_ways = _extract_ways(element, "outer")
        inner_ways = _extract_ways(element, "inner")
        if not outer_ways:
            continue
        rings = [_assemble_ring(outer_ways)]
        if inner_ways:
            rings.append(_assemble_ring(inner_ways))
        features.append({
            "type": "Feature",
            "properties": {"name": name},
            "geometry": {"type": "Polygon", "coordinates": rings},
        })
    return {"type": "FeatureCollection", "features": features}


def _extract_ways(element: dict, role: str) -> list[list[tuple]]:
    return [
        [(m["geometry"][i]["lat"], m["geometry"][i]["lon"]) for i in range(len(m["geometry"]))]
        for m in element.get("members", [])
        if m.get("type") == "way" and m.get("role") == role and m.get("geometry")
    ]


def _assemble_ring(ways: list[list[tuple]]) -> list[list[float]]:
    if not ways:
        return []
    ring = list(ways[0])
    remaining = list(ways[1:])
    while remaining:
        last = ring[-1]
        for i, way in enumerate(remaining):
            if way[0] == last:
                ring.extend(way[1:])
                remaining.pop(i)
                break
            elif way[-1] == last:
                ring.extend(list(reversed(way))[1:])
                remaining.pop(i)
                break
        else:
            break
    if ring and ring[0] != ring[-1]:
        ring.append(ring[0])
    return [[lon, lat] for lat, lon in ring]
