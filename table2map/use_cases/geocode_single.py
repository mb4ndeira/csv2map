from table2map.domain.entities import GeocodedAddress
from table2map.infrastructure.geocoding.mapbox import geocode


def run(search_text: str, country: str = None, proximity: str = "ip") -> GeocodedAddress:
    return geocode(search_text, country=country, proximity=proximity)
