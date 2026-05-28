import os
import json
import urllib.request
import urllib.parse


GEOCODE_COLUMNS = [
    "gc_name",
    "gc_full_address",
    "gc_street",
    "gc_neighborhood",
    "gc_postcode",
    "gc_city",
    "gc_state",
    "gc_country",
    "gc_latitude",
    "gc_longitude",
    "gc_type",
    "gc_confidence",
    "gc_error",
]


def _extract_context(context: dict, key: str) -> str:
    segment = context.get(key, {})
    return segment.get("name", "") if isinstance(segment, dict) else ""


def geocode_one(search_text: str, country: str = None, proximity: str = "ip") -> dict:
    token = os.environ.get("MAPBOX_ACCESS_TOKEN", "")
    if not token:
        raise RuntimeError("MAPBOX_ACCESS_TOKEN is not set")

    empty = {col: "" for col in GEOCODE_COLUMNS}

    if not search_text.strip():
        empty["gc_error"] = "empty input"
        return empty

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
        empty["gc_error"] = str(exc)
        return empty

    features = data.get("features", [])
    if not features:
        empty["gc_error"] = "no results"
        return empty

    feat = features[0]
    props = feat.get("properties", {})
    coords = feat.get("geometry", {}).get("coordinates", [None, None])
    context = props.get("context", {})
    match_code = props.get("match_code", {})
    confidence = match_code.get("confidence", "") if isinstance(match_code, dict) else ""

    return {
        "gc_name":         props.get("name", ""),
        "gc_full_address": props.get("full_address", ""),
        "gc_street":       _extract_context(context, "street"),
        "gc_neighborhood": _extract_context(context, "neighborhood"),
        "gc_postcode":     _extract_context(context, "postcode"),
        "gc_city":         _extract_context(context, "place"),
        "gc_state":        _extract_context(context, "region"),
        "gc_country":      _extract_context(context, "country"),
        "gc_latitude":     coords[1] if coords[1] is not None else "",
        "gc_longitude":    coords[0] if coords[0] is not None else "",
        "gc_type":         props.get("feature_type", ""),
        "gc_confidence":   confidence,
        "gc_error":        "",
    }
