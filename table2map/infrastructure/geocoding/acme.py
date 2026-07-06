import os
import json
import urllib.request
import urllib.parse

from table2map.domain.entities import GeocodedAddress

_BASE_URL = "https://api.acmegeocoder.com/v1/forward"


def geocode(search_text: str, country: str = None, proximity: str = "ip") -> GeocodedAddress:
    api_key = os.environ.get("ACME_GEOCODER_API_KEY", "")
    if not api_key:
        raise RuntimeError("ACME_GEOCODER_API_KEY não está definido")

    if not search_text.strip():
        return GeocodedAddress(gc_error="entrada vazia")

    params: dict = {
        "q": search_text,
        "key": api_key,
        "limit": 1,
    }
    if country:
        params["country"] = country
    if proximity and proximity != "ip":
        params["proximity"] = proximity

    url = _BASE_URL + "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
    except Exception as exc:
        return GeocodedAddress(gc_error=str(exc))

    results = data.get("results", [])
    if not results:
        return GeocodedAddress(gc_error="sem resultados")

    r = results[0]
    address = r.get("address", {})
    location = r.get("location", {})

    return GeocodedAddress(
        gc_name=r.get("name", ""),
        gc_full_address=r.get("formatted_address", ""),
        gc_street=address.get("road", ""),
        gc_neighborhood=address.get("suburb", ""),
        gc_postcode=address.get("postcode", ""),
        gc_city=address.get("city", ""),
        gc_state=address.get("state", ""),
        gc_country=address.get("country", ""),
        gc_latitude=location.get("lat"),
        gc_longitude=location.get("lng"),
        gc_type=r.get("type", ""),
        gc_confidence=str(r.get("confidence", "")),
    )
