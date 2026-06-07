import os
import json
import urllib.request
import urllib.parse

from table2map.domain.entities import GeocodedAddress


def geocode(search_text: str, country: str = None, proximity: str = "ip") -> GeocodedAddress:
    token = os.environ.get("MAPBOX_ACCESS_TOKEN", "")
    if not token:
        raise RuntimeError("MAPBOX_ACCESS_TOKEN não está definido")

    if not search_text.strip():
        return GeocodedAddress(gc_error="entrada vazia")

    params = {
        "q": search_text,
        "access_token": token,
        "limit": 1,
        "proximity": proximity,
    }
    if country:
        params["country"] = country

    url = "https://api.mapbox.com/search/geocode/v6/forward?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
    except Exception as exc:
        return GeocodedAddress(gc_error=str(exc))

    features = data.get("features", [])
    if not features:
        return GeocodedAddress(gc_error="sem resultados")

    feat = features[0]
    props = feat.get("properties", {})
    coords = feat.get("geometry", {}).get("coordinates", [None, None])
    context = props.get("context", {})
    match_code = props.get("match_code", {})
    confidence = match_code.get("confidence", "") if isinstance(match_code, dict) else ""

    def ctx(key: str) -> str:
        segment = context.get(key, {})
        return segment.get("name", "") if isinstance(segment, dict) else ""

    return GeocodedAddress(
        gc_name=props.get("name", ""),
        gc_full_address=props.get("full_address", ""),
        gc_street=ctx("street"),
        gc_neighborhood=ctx("neighborhood"),
        gc_postcode=ctx("postcode"),
        gc_city=ctx("place"),
        gc_state=ctx("region"),
        gc_country=ctx("country"),
        gc_latitude=coords[1],
        gc_longitude=coords[0],
        gc_type=props.get("feature_type", ""),
        gc_confidence=confidence,
    )
